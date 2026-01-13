

# import frappe
# from .utils import resp_error, resp_success
# from .auth_utils import require_api_key


# def _has_field(doctype: str, fieldname: str) -> bool:
#     try:
#         return frappe.get_meta(doctype).has_field(fieldname)
#     except Exception:
#         return False


# def _safe_float(v, default=0.0) -> float:
#     try:
#         return float(v or 0)
#     except Exception:
#         return float(default)


# @frappe.whitelist(allow_guest=True)
# @require_api_key
# def create_zakat_record(
#     calculation_snapshot=None,
#     zakat_type=None,
#     price_source=None,
#     nisab=None,
#     zakat_amount=None,
#     currency=None,
#     notes=None,
#     **kwargs
# ):
#     """
#     Create a Zakat Record based on an existing Calculation Snapshot
#     - Secure
#     - Accounting-safe
#     - Currency-aware
#     """

#     try:
#         # -------------------------------------------------
#         # Authenticated user
#         # -------------------------------------------------
#         user = getattr(frappe.local, "request_user", None)
#         if not user:
#             return resp_error("Unauthorized", 401)

#         # -------------------------------------------------
#         # Validation
#         # -------------------------------------------------
#         if not calculation_snapshot:
#             return resp_error("calculation_snapshot is required", 422)

#         if zakat_amount is None:
#             return resp_error("zakat_amount is required", 422)

#         if not frappe.db.exists("Calculation Snapshot", calculation_snapshot):
#             return resp_error("Invalid calculation_snapshot", 404)

#         # -------------------------------------------------
#         # Safe optional links
#         # -------------------------------------------------
#         if zakat_type and not frappe.db.exists("Zakat Type", zakat_type):
#             zakat_type = None

#         if price_source and not frappe.db.exists("Price Source", price_source):
#             price_source = None

#         # -------------------------------------------------
#         # Currency handling (IMPORTANT)
#         # -------------------------------------------------
#         if currency:
#             if not frappe.db.exists("Currency", currency):
#                 return resp_error("Invalid currency", 422)
#         else:
#             currency = frappe.db.get_single_value("Global Defaults", "default_currency") or "YER"

#         # -------------------------------------------------
#         # Normalize values
#         # -------------------------------------------------
#         nisab = _safe_float(nisab, 0.0)
#         zakat_amount = _safe_float(zakat_amount, 0.0)

#         if zakat_amount < 0:
#             return resp_error("zakat_amount cannot be negative", 422)

#         order_number = f"ZAKAT-{frappe.generate_hash(length=10).upper()}"

#         # -------------------------------------------------
#         # Create Zakat Record
#         # -------------------------------------------------
#         payload = {
#             "doctype": "Zakat Record",
#             "user": user,
#             "calculation_snapshot": calculation_snapshot,
#             "zakat_type": zakat_type,
#             "price_source": price_source,
#             "currency": currency,
#             "nisab": nisab,
#             "zakat_amount": zakat_amount,
#             "amount_paid": 0,
#             "calculation_method": "api",
#             "notes": notes,
#             "status": "Open",
#             "order_number": order_number,
#         }

#         # لو عندك valuation_date كحقل
#         if _has_field("Zakat Record", "valuation_date"):
#             payload["valuation_date"] = frappe.utils.today()

#         record = frappe.get_doc(payload)
#         record.insert(ignore_permissions=True)
#         frappe.db.commit()

#         # -------------------------------------------------
#         # outstanding_amount (Flutter-safe)
#         # -------------------------------------------------
#         amount_paid = _safe_float(getattr(record, "amount_paid", 0), 0.0)
#         outstanding = max(_safe_float(getattr(record, "zakat_amount", 0), 0.0) - amount_paid, 0.0)

#         # إذا عندك حقل outstanding_amount فعلاً، رجّعه من الدوك (أدق)
#         if _has_field("Zakat Record", "outstanding_amount"):
#             try:
#                 outstanding = _safe_float(getattr(record, "outstanding_amount", outstanding), outstanding)
#             except Exception:
#                 pass

#         # -------------------------------------------------
#         # Response
#         # -------------------------------------------------
#         return resp_success(
#             {
#                 "zakat_record_id": record.name,
#                 "order_number": order_number,
#                 "status": record.status,
#                 "currency": record.currency,
#                 "zakat_amount": _safe_float(record.zakat_amount, 0.0),
#                 "outstanding_amount": outstanding,
#             },
#             "Zakat record created successfully",
#         )

#     except Exception:
#         frappe.log_error(frappe.get_traceback(), "Create Zakat Record Error")
#         return resp_error("Internal server error", 500)




# # zakatpro_app/api/zakat_record.py

# import json
# import frappe
# from frappe.utils import flt, nowdate


# @frappe.whitelist()
# def create_zakat_record(
#     zakat_amount=None,
#     currency="YER",
#     zakat_type=None,
#     calculation_snapshot=None,
#     price_source=None,
#     nisab=None,
#     valuation_date=None,
#     notes=None,
#     order_number=None,
#     status="Open"
# ):
#     """
#     API: Create Zakat Record (Open by default)

#     الهدف:
#     - هذه الدالة مطلوبة لأن api/__init__.py يستوردها
#     - وتُستخدم (اختياريًا) عند إنشاء سجل زكاة من خارج Stripe

#     المدخلات:
#     - zakat_amount: مبلغ الزكاة
#     - currency: العملة (افتراضي YER)
#     - zakat_type: نوع الزكاة (Link)
#     - calculation_snapshot: Calculation Snapshot (Link)
#     - price_source: Price Source (Link)
#     - nisab: قيمة النصاب
#     - valuation_date: تاريخ التقييم (Date)
#     - notes: ملاحظات
#     - order_number: رقم الطلب (إن لم يُرسل سيتم توليده)
#     - status: Open/Paid... (افتراضي Open)

#     ملاحظة:
#     - إذا status = "Paid" لازم تمرّر amount_paid وتخلي outstanding_amount = 0 (هذه الدالة لا تدفع)
#     """

#     try:
#         user = frappe.session.user

#         amount = flt(zakat_amount)
#         if amount <= 0:
#             return {
#                 "status": "error",
#                 "message": "zakat_amount must be > 0",
#                 "code": 400
#             }

#         # توليد order_number إذا لم يُرسل
#         if not order_number:
#             order_number = frappe.generate_hash(length=12)

#         zr = frappe.new_doc("Zakat Record")
#         zr.user = user
#         zr.zakat_amount = amount
#         zr.currency = currency
#         zr.order_number = order_number

#         if zakat_type:
#             zr.zakat_type = zakat_type
#         if calculation_snapshot:
#             zr.calculation_snapshot = calculation_snapshot
#         if price_source:
#             zr.price_source = price_source
#         if nisab is not None:
#             zr.nisab = flt(nisab)
#         zr.valuation_date = valuation_date or nowdate()
#         if notes:
#             zr.notes = notes

#         # الحالة
#         zr.status = status or "Open"

#         # في حال أحد أرسل Paid بالخطأ، لا نسمح بدفع من هنا
#         if (zr.status or "").lower() == "paid":
#             # اجبره Open (الدفع يتم من Stripe/Payment Transaction)
#             zr.status = "Open"

#         zr.insert(ignore_permissions=True)
#         frappe.db.commit()

#         return {
#             "status": "success",
#             "message": "Zakat Record created",
#             "data": {
#                 "zakat_record_id": zr.name,
#                 "order_number": zr.order_number,
#                 "currency": zr.currency,
#                 "zakat_amount": zr.zakat_amount,
#                 "status": zr.status
#             },
#             "code": 200
#         }

#     except Exception as e:
#         frappe.log_error(str(e), "create_zakat_record error")
#         return {
#             "status": "error",
#             "message": str(e),
#             "code": 500
#         }




# zakatpro_app/api/zakat_record.py

import frappe
from frappe.utils import flt, nowdate
from frappe.utils.data import now

from .auth_utils import require_api_key
from .utils import resp_error, resp_success, APIError


_MAX_STR = 2000


def _get_current_user():
    # موحّد مع بقية ملفاتك
    return getattr(frappe.local, "request_user", None) or frappe.session.user


def _clean_str(v, *, max_len=2000, allow_empty=False) -> str:
    if v is None:
        return "" if allow_empty else ""
    s = str(v).strip()
    if not s and not allow_empty:
        return ""
    if len(s) > max_len:
        s = s[:max_len]
    return s


def _doctype_exists(doctype: str) -> bool:
    try:
        frappe.get_meta(doctype)
        return True
    except Exception:
        return False


def _filter_payload_by_meta(doctype: str, payload: dict) -> dict:
    meta = frappe.get_meta(doctype)
    allowed = {df.fieldname for df in meta.fields} | {"doctype", "name"}
    clean = {"doctype": doctype}
    for k, v in (payload or {}).items():
        if k in allowed:
            clean[k] = v
    return clean


@frappe.whitelist(methods=["POST"])
@require_api_key
def create_zakat_record(
    zakat_amount=None,
    currency="YER",
    zakat_type=None,
    calculation_snapshot=None,
    price_source=None,
    nisab=None,
    valuation_date=None,
    notes=None,
    order_number=None,
    status="Open",
    **kwargs
):
    """
    API: Create Zakat Record (Open by default)

    - POST only
    - API key required
    - Does NOT allow creating Paid records from here
    - Uses meta-filtering to avoid invalid fields/payload injection
    - Returns unified resp_success/resp_error
    """
    try:
        # Reject unexpected parameters to keep surface tight
        if kwargs:
            unknown = sorted(list(kwargs.keys()))[:10]
            return resp_error(f"Unknown parameters: {', '.join(unknown)}", 422)

        user = _get_current_user()
        if not user or user == "Guest":
            return resp_error("Unauthorized: missing or invalid API credentials", 401)

        if not _doctype_exists("Zakat Record"):
            return resp_error("Zakat Record DocType is not installed/configured", 500)

        amount = flt(zakat_amount)
        if amount <= 0:
            return resp_error("zakat_amount must be > 0", 422)

        cur = _clean_str(currency, max_len=10) or "YER"
        st = _clean_str(status, max_len=20) or "Open"

        # لا نسمح بإنشاء Paid من هنا
        if st.lower() == "paid":
            st = "Open"

        # order_number
        on = _clean_str(order_number, max_len=140, allow_empty=True) or None
        if not on:
            on = f"ZK-{frappe.generate_hash(12)}"

        payload = {
            "user": user,
            "zakat_amount": amount,
            "currency": cur,
            "order_number": on,
            "status": st,
            "valuation_date": valuation_date or nowdate(),
            "notes": _clean_str(notes, max_len=_MAX_STR, allow_empty=True),
        }

        # Optional links/fields (only if provided)
        if zakat_type:
            payload["zakat_type"] = _clean_str(zakat_type, max_len=140)
        if calculation_snapshot:
            payload["calculation_snapshot"] = _clean_str(calculation_snapshot, max_len=140)
        if price_source:
            payload["price_source"] = _clean_str(price_source, max_len=140)
        if nisab is not None:
            payload["nisab"] = flt(nisab)

        # Timestamps (best-effort if fields exist)
        # لا نُجبر حقول غير مؤكدة؛ meta-filtering سيحذف غير الموجود تلقائيًا
        payload["created_at"] = now()

        zr = frappe.get_doc(_filter_payload_by_meta("Zakat Record", payload))
        zr.insert(ignore_permissions=True)
        frappe.db.commit()

        return resp_success(
            {
                "zakat_record_id": zr.name,
                "order_number": getattr(zr, "order_number", None),
                "currency": getattr(zr, "currency", None),
                "zakat_amount": getattr(zr, "zakat_amount", None),
                "status": getattr(zr, "status", None),
            },
            "Zakat Record created",
        )

    except APIError as e:
        frappe.db.rollback()
        return resp_error(str(e), getattr(e, "status_code", 422))
    except Exception as e:
        frappe.db.rollback()
        frappe.log_error(frappe.get_traceback(), "create_zakat_record error")
        # لا نُظهر تفاصيل حساسة للعميل
        return resp_error("Internal server error", 500)
