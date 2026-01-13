
import frappe
import json  # ضروري لتحليل بيانات item_data
from frappe.utils.data import getdate

from .utils import resp_error, resp_success
from .auth_utils import require_api_key


def _has_field(doctype: str, fieldname: str) -> bool:
    try:
        return frappe.get_meta(doctype).has_field(fieldname)
    except Exception:
        return False


def _pick_date_field() -> str:
    # نختار أفضل حقل تاريخ متاح للفرز/التصفية في Zakat Record
    for f in ["paid_at", "payment_date", "modified", "creation", "valuation_date"]:
        if f in ("modified", "creation") or _has_field("Zakat Record", f):
            return f
    return "modified"


def _get_receipt_pdf_attach_fieldname():
    # أول حقل Attach في Receipt (مثل pdf_file)
    meta = frappe.get_meta("Receipt")
    for df in meta.fields:
        if df.fieldtype == "Attach":
            return df.fieldname
    return None


@frappe.whitelist(allow_guest=True)
@require_api_key
def payment_history(
    zakat_type=None,
    date_from=None,
    date_to=None,
    query=None,
    limit=20,
    offset=0,
    **kwargs
):
    """
    سجل المدفوعات:
    - عرض سجل جميع المدفوعات السابقة مع التفاصيل الدقيقة (Child Table Items)
    - تصنيف حسب النوع والتاريخ
    - البحث في السجل
    """

    try:
        # -----------------------------
        # Auth user
        # -----------------------------
        user = getattr(frappe.local, "request_user", None)
        if not user or user == "Guest":
            return resp_error("Unauthorized: missing or invalid API credentials", 401)

        # -----------------------------
        # pagination validation
        # -----------------------------
        try:
            limit = int(limit)
            offset = int(offset)
        except Exception:
            return resp_error("limit and offset must be integers", 422)

        if limit < 1 or limit > 200:
            return resp_error("limit must be between 1 and 200", 422)
        if offset < 0:
            return resp_error("offset must be >= 0", 422)

        # -----------------------------
        # base filters (ALL STATUSES by default)
        # -----------------------------
        filters = {"user": user}

        # Optional status filtering
        status = kwargs.get("status") or None
        statuses = kwargs.get("statuses") or None

        if status and _has_field("Zakat Record", "status"):
            filters["status"] = str(status).strip()

        elif statuses and _has_field("Zakat Record", "status"):
            raw = [s.strip() for s in str(statuses).split(",") if s.strip()]
            if not raw:
                return resp_error("statuses is empty", 422)
            filters["status"] = ["in", raw]

        if zakat_type and _has_field("Zakat Record", "zakat_type"):
            filters["zakat_type"] = zakat_type

        # -----------------------------
        # date filters
        # -----------------------------
        date_field = _pick_date_field()

        df = dt = None
        if date_from:
            try:
                df = getdate(date_from)
            except Exception:
                return resp_error("date_from must be YYYY-MM-DD", 422)

        if date_to:
            try:
                dt = getdate(date_to)
            except Exception:
                return resp_error("date_to must be YYYY-MM-DD", 422)

        if df and dt:
            filters[date_field] = ["between", [df, dt]]
        elif df:
            filters[date_field] = [">=", df]
        elif dt:
            filters[date_field] = ["<=", dt]

        # -----------------------------
        # search (or_filters)
        # -----------------------------
        or_filters = []
        if query and str(query).strip():
            q = str(query).strip()
            if len(q) > 120:
                return resp_error("query is too long", 422)

            for f in ["order_number", "name"]:
                if _has_field("Zakat Record", f):
                    or_filters.append(["Zakat Record", f, "like", f"%{q}%"])

        # -----------------------------
        # select fields
        # -----------------------------
        fields = ["name"]
        for f in ["order_number", "zakat_amount", "status", "zakat_type"]:
            if _has_field("Zakat Record", f):
                fields.append(f)
        fields.append(date_field)

        # -----------------------------
        # 1. Query Zakat Records (Parents)
        # -----------------------------
        records = frappe.get_all(
            "Zakat Record",
            filters=filters,
            or_filters=or_filters if or_filters else None,
            fields=list(dict.fromkeys(fields)),
            order_by=f"`{date_field}` desc",
            limit_start=offset,
            limit_page_length=limit,
        )

        # -----------------------------
        # 2. Prepare Child Table Data (Details)
        # -----------------------------
        # نجمع كل الـ IDs للعمليات التي جلبناها
        record_ids = [r["name"] for r in records]
        
        child_items_map = {}
        
        # نجلب العناصر فقط إذا كان هناك سجلات وإذا كان الـ Doctype موجوداً
        if record_ids and frappe.db.exists("DocType", "Zakat Record Item"):
            # نجلب كل العناصر المرتبطة بهذه السجلات دفعة واحدة (Optimization)
            all_items = frappe.get_all(
                "Zakat Record Item",
                filters={"parent": ["in", record_ids]},
                fields=["parent", "zakat_type", "amount", "description", "item_data"],
                order_by="idx asc"
            )

            # نقوم بتوزيع العناصر في قاموس (Dictionary) مفتاحه هو رقم السجل الأب
            for item in all_items:
                p_name = item["parent"]
                if p_name not in child_items_map:
                    child_items_map[p_name] = []
                
                # معالجة البيانات الخام (JSON)
                raw_data = None
                if item.get("item_data"):
                    try:
                        # إذا كان مخزناً كنص، نحوله لكائن
                        if isinstance(item["item_data"], str):
                            raw_data = json.loads(item["item_data"])
                        else:
                            raw_data = item["item_data"]
                    except:
                        raw_data = str(item.get("item_data"))

                child_items_map[p_name].append({
                    "item_type": item.get("zakat_type"),   # gold, silver, fitr...
                    "amount": item.get("amount"),
                    "description": item.get("description"), # 85g 24k
                    "raw_data": raw_data
                })

        # -----------------------------
        # 3. Build Final Response
        # -----------------------------
        pdf_field = _get_receipt_pdf_attach_fieldname()
        items = []

        for r in records:
            rec_id = r.get("name")

            # جلب معلومات الإيصال
            receipt_name = frappe.db.get_value("Receipt", {"zakat_record": rec_id}, "name")
            receipt_number = None
            pdf_url = None

            if receipt_name:
                if _has_field("Receipt", "receipt_number"):
                    receipt_number = frappe.db.get_value("Receipt", receipt_name, "receipt_number")
                if pdf_field:
                    pdf_url = frappe.db.get_value("Receipt", receipt_name, pdf_field)

            # دمج البيانات
            items.append({
                "zakat_record_id": rec_id,
                "order_number": r.get("order_number"),
                "amount": r.get("zakat_amount"),
                "status": r.get("status"),
                "zakat_type": r.get("zakat_type"), # النوع الرئيسي (القديم)
                "date": r.get(date_field),
                "receipt_id": receipt_name,
                "receipt_number": receipt_number,
                "pdf_url": pdf_url,
                "details": child_items_map.get(rec_id, []) # <-- القائمة الجديدة للتفاصيل
            })

        return resp_success(
            {
                "items": items,
                "count": len(items),
                "limit": limit,
                "offset": offset,
                "has_more": len(items) == limit,
                "date_field_used": date_field,
            },
            "Payments history loaded successfully",
        )

    except Exception:
        err = frappe.log_error(frappe.get_traceback(), "Payment History Error")
        ref = getattr(err, "name", None) or str(err)
        return resp_error(f"Internal server error. Error ID: {ref}", 500)




# import frappe
# from frappe.utils.data import getdate

# from .utils import resp_error, resp_success
# from .auth_utils import require_api_key


# def _has_field(doctype: str, fieldname: str) -> bool:
#     try:
#         return frappe.get_meta(doctype).has_field(fieldname)
#     except Exception:
#         return False


# def _pick_date_field() -> str:
#     # نختار أفضل حقل تاريخ متاح للفرز/التصفية في Zakat Record
#     for f in ["paid_at", "payment_date", "modified", "creation", "valuation_date"]:
#         if f in ("modified", "creation") or _has_field("Zakat Record", f):
#             return f
#     return "modified"


# def _get_receipt_pdf_attach_fieldname():
#     # أول حقل Attach في Receipt (مثل pdf_file)
#     meta = frappe.get_meta("Receipt")
#     for df in meta.fields:
#         if df.fieldtype == "Attach":
#             return df.fieldname
#     return None


# @frappe.whitelist()
# @require_api_key
# def payment_history(
#     zakat_type=None,
#     date_from=None,
#     date_to=None,
#     query=None,
#     limit=20,
#     offset=0,
#     **kwargs
# ):
#     """
#     سجل المدفوعات:
#     - عرض سجل جميع المدفوعات السابقة
#     - تصنيف حسب النوع والتاريخ
#     - البحث في السجل
#     """

#     try:
#         # -----------------------------
#         # Auth user
#         # -----------------------------
#         user = getattr(frappe.local, "request_user", None)
#         if not user or user == "Guest":
#             return resp_error("Unauthorized: missing or invalid API credentials", 401)

#         # -----------------------------
#         # pagination validation
#         # -----------------------------
#         try:
#             limit = int(limit)
#             offset = int(offset)
#         except Exception:
#             return resp_error("limit and offset must be integers", 422)

#         if limit < 1 or limit > 200:
#             return resp_error("limit must be between 1 and 200", 422)
#         if offset < 0:
#             return resp_error("offset must be >= 0", 422)

#         # -----------------------------
#         # base filters (ALL STATUSES by default)
#         # -----------------------------
#         filters = {"user": user}

#         # Optional status filtering
#         status = kwargs.get("status") or None
#         statuses = kwargs.get("statuses") or None

#         if status and _has_field("Zakat Record", "status"):
#             filters["status"] = str(status).strip()

#         elif statuses and _has_field("Zakat Record", "status"):
#             raw = [s.strip() for s in str(statuses).split(",") if s.strip()]
#             if not raw:
#                 return resp_error("statuses is empty", 422)
#             filters["status"] = ["in", raw]

#         if zakat_type and _has_field("Zakat Record", "zakat_type"):
#             filters["zakat_type"] = zakat_type

#         # -----------------------------
#         # date filters
#         # -----------------------------
#         date_field = _pick_date_field()

#         df = dt = None
#         if date_from:
#             try:
#                 df = getdate(date_from)
#             except Exception:
#                 return resp_error("date_from must be YYYY-MM-DD", 422)

#         if date_to:
#             try:
#                 dt = getdate(date_to)
#             except Exception:
#                 return resp_error("date_to must be YYYY-MM-DD", 422)

#         if df and dt:
#             filters[date_field] = ["between", [df, dt]]
#         elif df:
#             filters[date_field] = [">=", df]
#         elif dt:
#             filters[date_field] = ["<=", dt]

#         # -----------------------------
#         # search (or_filters)
#         # -----------------------------
#         or_filters = []
#         if query and str(query).strip():
#             q = str(query).strip()
#             if len(q) > 120:
#                 return resp_error("query is too long", 422)

#             for f in ["order_number", "name"]:
#                 if _has_field("Zakat Record", f):
#                     or_filters.append(["Zakat Record", f, "like", f"%{q}%"])

#         # -----------------------------
#         # select fields
#         # -----------------------------
#         fields = ["name"]
#         for f in ["order_number", "zakat_amount", "status", "zakat_type"]:
#             if _has_field("Zakat Record", f):
#                 fields.append(f)
#         fields.append(date_field)  # modified/creation أو أي حقل تاريخ تم اختياره

#         # -----------------------------
#         # query zakat records
#         # -----------------------------
#         records = frappe.get_all(
#             "Zakat Record",
#             filters=filters,
#             or_filters=or_filters if or_filters else None,
#             fields=list(dict.fromkeys(fields)),
#             order_by=f"`{date_field}` desc",
#             limit_start=offset,
#             limit_page_length=limit,
#         )

#         pdf_field = _get_receipt_pdf_attach_fieldname()
#         items = []

#         for r in records:
#             rec_id = r.get("name")

#             receipt_name = frappe.db.get_value("Receipt", {"zakat_record": rec_id}, "name")
#             receipt_number = None
#             pdf_url = None

#             if receipt_name:
#                 if _has_field("Receipt", "receipt_number"):
#                     receipt_number = frappe.db.get_value("Receipt", receipt_name, "receipt_number")
#                 if pdf_field:
#                     pdf_url = frappe.db.get_value("Receipt", receipt_name, pdf_field)

#             items.append({
#                 "zakat_record_id": rec_id,
#                 "order_number": r.get("order_number"),
#                 "amount": r.get("zakat_amount"),
#                 "status": r.get("status"),
#                 "zakat_type": r.get("zakat_type"),
#                 "date": r.get(date_field),
#                 "receipt_id": receipt_name,
#                 "receipt_number": receipt_number,
#                 "pdf_url": pdf_url,
#             })

#         return resp_success(
#             {
#                 "items": items,
#                 "count": len(items),
#                 "limit": limit,
#                 "offset": offset,
#                 "has_more": len(items) == limit,
#                 "date_field_used": date_field,
#             },
#             "Payments history loaded successfully",
#         )

#     except Exception:
#         err = frappe.log_error(frappe.get_traceback(), "Payment History Error")
#         ref = getattr(err, "name", None) or str(err)
#         return resp_error(f"Internal server error. Error ID: {ref}", 500)
