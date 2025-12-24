# import frappe
# import json
# from frappe.utils import now, today

# from .utils import resp_error, resp_success
# from .auth_utils import require_api_key


# # ------------------------------------------------------------------
# # Helpers (SAFE – NO BUSINESS LOGIC)
# # ------------------------------------------------------------------
# def get_default_currency():
#     """
#     Resolve system default currency.
#     """
#     return frappe.db.get_default("currency") or "YER"

# def resolve_zakat_type(code: str):
#     """
#     Resolve Zakat Type by code only.
#     """
#     if not code:
#         return None

#     return frappe.db.get_value(
#         "Zakat Type",
#         {"code": code.strip().lower()},
#         "name"
#     )


# def get_latest_gold_price():
#     # 👇👇 هنا كان الخطأ وتم إصلاحه 👇👇
#     record = frappe.get_all(
#         "Price Source",
#         filters={"asset_type": "gold"},
#         fields=["value", "currency"],
#         order_by="creation desc",  # ✅ تم التعديل: الترتيب بوقت السيرفر (الأدق)
#         limit_page_length=1
#     )
#     # 👆👆 الآن سيجلب السعر 35,000 بدقة 👆👆

#     if not record:
#         return None, None

#     try:
#         price = float(record[0].get("value"))
#         currency = record[0].get("currency") or get_default_currency()
#         return (price if price > 0 else None), currency
#     except (TypeError, ValueError):
#         return None, None


# # ------------------------------------------------------------------
# # Zakat Calculator (SINGLE SOURCE OF TRUTH)
# # ------------------------------------------------------------------

# @frappe.whitelist()
# @require_api_key
# def calculate(type=None, payload=None, **kwargs):
#     """
#     Central Zakat Calculator.
#     - الحساب الشرعي الوحيد في النظام
#     - يمنع أي تلاعب لاحق
#     """

#     try:
#         # -------------------------------------------------
#         # Authenticated User (API Key)
#         # -------------------------------------------------
#         user = getattr(frappe.local, "request_user", None)
#         if not user:
#             return resp_error("Unauthorized", 401)

#         # -------------------------------------------------
#         # Parse payload safely
#         # -------------------------------------------------
#         if isinstance(payload, str):
#             try:
#                 payload = json.loads(payload)
#             except Exception:
#                 return resp_error("Invalid payload JSON", 422)

#         payload = payload or {}
#         ztype = (type or payload.get("type") or "").strip().lower()

#         if not ztype:
#             return resp_error("Zakat type is required", 422)

#         # -------------------------------------------------
#         # Resolve Zakat Type (MANDATORY)
#         # -------------------------------------------------
#         zakat_type_name = resolve_zakat_type(ztype)
#         if not zakat_type_name:
#             return resp_error(
#                 f"Zakat Type '{ztype}' is not configured in the system.",
#                 422
#             )

#         # -------------------------------------------------
#         # Resolve GOLD price (MANDATORY)
#         # -------------------------------------------------
#         gold_price, currency = get_latest_gold_price()
#         if gold_price is None:
#             return resp_error(
#                 "Gold price source is missing. Zakat calculation is blocked.",
#                 422
#             )

#         # -------------------------------------------------
#         # STRICT SHARIA CALCULATION
#         # -------------------------------------------------
#         inner = payload 

#         # ===== GOLD =====
#         if ztype == "gold":
#             try:
#                 weight = float(inner.get("weight", 0))
#             except (TypeError, ValueError):
#                 return resp_error("Invalid gold weight", 422)

#             if weight <= 0:
#                 return resp_error("Gold weight must be greater than zero", 422)

#             total_value = weight * gold_price
#             nisab = 85 * gold_price
#             zakat_amount = (
#                 0 if total_value < nisab
#                 else round(total_value * 0.025, 2)
#             )

#         # ===== CASH =====
#         elif ztype == "cash":
#             try:
#                 amount = float(inner.get("amount", 0))
#             except (TypeError, ValueError):
#                 return resp_error("Invalid cash amount", 422)

#             if amount <= 0:
#                 return resp_error("Cash amount must be greater than zero", 422)

#             nisab = 85 * gold_price 
#             zakat_amount = (
#                 0 if amount < nisab
#                 else round(amount * 0.025, 2)
#             )

#         else:
#             return resp_error(f"Unsupported zakat type: {ztype}", 422)

#         # -------------------------------------------------
#         # Create Calculation Snapshot (AUDIT – NO CHANGE)
#         # -------------------------------------------------
#         snapshot_payload = {
#             "type": ztype,
#             "payload": inner,
#             "gold_price_used": gold_price,
#             "nisab": nisab,
#             "zakat_amount": zakat_amount,
#             "currency": currency,
            
#         }

#         snapshot = frappe.get_doc({
#             "doctype": "Calculation Snapshot",
#             "user": user,
#             "source": "api",
#             "snapshot_data": json.dumps(snapshot_payload),
#             "created_at": now(),
#         })
#         snapshot.insert(ignore_permissions=True)

#         # -------------------------------------------------
#         # Create Zakat Record (ACCOUNTING ONLY)
#         # -------------------------------------------------
#         zakat_record = frappe.get_doc({
#             "doctype": "Zakat Record",
#             "user": user,
#             "calculation_snapshot": snapshot.name,
#             "zakat_type": zakat_type_name,
#             "nisab": nisab,
#             "zakat_amount": zakat_amount,
#             "currency": currency,
#             "amount_paid": 0,
#             "status": "Open",
#             "notes": "Auto-generated via Zakat Calculator API",
#             "valuation_date": today(),
            
#             "order_number": f"ZAKAT-{frappe.generate_hash(length=10).upper()}",
#         })
#         zakat_record.insert(ignore_permissions=True)

#         frappe.db.commit()

#         # -------------------------------------------------
#         # Response
#         # -------------------------------------------------
#         return resp_success({
#             "snapshot_id": snapshot.name,
#             "zakat_record_id": zakat_record.name,
#             "order_number": zakat_record.order_number,
#             "zakat_type": ztype,
#             "nisab": nisab,
#             "zakat_amount": zakat_amount,
#             "currency": currency,
#             "gold_price_used": gold_price,
#             "status": zakat_record.status,
#         })

#     except Exception:
#         frappe.log_error(
#             frappe.get_traceback(),
#             "Zakat Calculator Fatal Error"
#         )
#         return resp_error("Internal server error", 500)
    






# ------------------------------ الكود الجديد --------------------------
# -------------------------------------------------------------------



import frappe
import json
from frappe.utils import now, today
from .utils import resp_error, resp_success
from .auth_utils import require_api_key

# ------------------------------------------------------------------
# 1. Helpers (أدوات مساعدة)
# ------------------------------------------------------------------

def get_default_currency():
    return frappe.db.get_default("currency") or "YER"

def get_latest_price(asset_type):
    """
    دالة ذكية تجلب السعر لأي نوع (ذهب، فضة، فطر، عسل...)
    """
    # النقد والأسهم والتجارة لا يحتاجون لسعر تحويل (العملة هي الأساس)
    if not asset_type or asset_type in ['cash', 'trade', 'stock', 'minerals']:
        return 1.0, get_default_currency()

    # البحث عن آخر سعر في قاعدة البيانات
    record = frappe.get_all(
        "Price Source",
        filters={"asset_type": asset_type},
        fields=["value", "currency"],
        order_by="creation desc", # الأحدث
        limit_page_length=1
    )
    
    if not record:
        return None, None
        
    price = float(record[0].get("value") or 0)
    currency = record[0].get("currency") or get_default_currency()
    return price, currency

# ------------------------------------------------------------------
# 2. Zakat Calculator Engine (المحرك الذكي)
# ------------------------------------------------------------------

@frappe.whitelist()
@require_api_key
def calculate(type=None, payload=None, **kwargs):
    """
    Central Zakat Calculator.
    يحسب الزكاة بناءً على القواعد المخزنة في قاعدة البيانات (Zakat Type)
    """
    try:
        # -------------------------------------------------
        # A. Authentication & Input Parsing
        # -------------------------------------------------
        user = getattr(frappe.local, "request_user", None)
        if not user:
            return resp_error("Unauthorized", 401)

        if isinstance(payload, str):
            try:
                payload = json.loads(payload)
            except:
                return resp_error("Invalid JSON payload", 422)
        
        payload = payload or {}
        # استقبال كود النوع (مثلاً: GOLD, FITR, CASH, HONEY)
        code = (type or payload.get("type") or "").strip()

        if not code:
            return resp_error("Zakat type code is required", 422)

        # -------------------------------------------------
        # B. Get Rules form DB (جلب القوانين من القاعدة)
        # -------------------------------------------------
        zakat_type_doc = frappe.db.get_value("Zakat Type", 
            {"code": code}, 
            ["name", "title", "asset_type", "calculation_mode", "threshold", "zakat_rate"], 
            as_dict=True
        )

        if not zakat_type_doc:
            return resp_error(f"Zakat Type '{code}' not found", 404)

        # -------------------------------------------------
        # C. Get Market Price (جلب السعر الحالي)
        # -------------------------------------------------
        price, currency = get_latest_price(zakat_type_doc.asset_type)
        
        if price is None:
             return resp_error(f"Price source missing for asset: {zakat_type_doc.asset_type}", 422)

        # -------------------------------------------------
        # D. The Calculation Logic (المعادلات)
        # -------------------------------------------------
        mode = zakat_type_doc.calculation_mode
        threshold = float(zakat_type_doc.threshold or 0)   # النصاب من القاعدة
        rate = float(zakat_type_doc.zakat_rate or 0)       # النسبة من القاعدة
        
        zakat_amount = 0.0
        nisab_value = 0.0
        total_value = 0.0
        
        # === 1. محرك الوزن (Weight Based) ===
        # يستخدم لـ: الذهب، الفضة، العسل، الزروع
        if mode == 'weight_based':
            weight = float(payload.get("weight", 0))
            if weight < 0: return resp_error("Weight cannot be negative", 422)

            total_value = weight * price  # الوزن * سعر الجرام/الكيلو
            nisab_value = threshold * price # النصاب * سعر الجرام
            
            if weight >= threshold:
                zakat_amount = total_value * rate

        # === 2. محرك النسبة الثابتة (Fixed Rate) ===
        # يستخدم لـ: المال، التجارة، الأسهم، المعادن
        elif mode == 'fixed_rate':
            amount = float(payload.get("amount", 0))
            if amount < 0: return resp_error("Amount cannot be negative", 422)
            
            total_value = amount
            
            # 🔥 تعديل مهم: ربط نصاب المال والتجارة والأسهم بسعر الذهب 🔥
            if zakat_type_doc.asset_type in ['cash', 'trade', 'stock']:
                gold_price, _ = get_latest_price('gold')
                # نصاب المال = قيمة 85 جرام ذهب
                nisab_value = 85.0 * (gold_price or 0)
            else:
                # للمعادن وغيرها، النصاب هو القيمة المحددة في القاعدة (غالباً 0)
                nisab_value = threshold * price 

            if total_value >= nisab_value:
                zakat_amount = total_value * rate

        # === 3. محرك العدد (Count Based) ===
        # يستخدم لـ: زكاة الفطر
        elif mode == 'count_based':
            count = float(payload.get("count", 0)) 
            if count < 0: return resp_error("Count cannot be negative", 422)

            total_value = count * price 
            nisab_value = 0 
            
            zakat_amount = total_value

        # === 4. محرك الجداول (Livestock) ===
        # يستخدم لـ: الأنعام (حالياً يرجع صفر)
        elif mode == 'livestock_table':
            # مستقبلاً يمكن إضافة منطق الشرائح هنا
            zakat_amount = 0 
            total_value = float(payload.get("count", 0))
            
        else:
            return resp_error(f"Calculation mode '{mode}' is not implemented yet", 501)


        # -------------------------------------------------
        # E. Create Records (الحفظ والأرشفة)
        # -------------------------------------------------
        
        snapshot_payload = {
            "type": code,
            "inputs": payload,
            "price_used": price,
            "threshold_used": threshold,
            "rate_used": rate,
            "nisab_value": nisab_value,
            "total_value": total_value,
            "mode": mode
        }

        snapshot = frappe.get_doc({
            "doctype": "Calculation Snapshot",
            "user": user,
            "source": "api",
            "snapshot_data": json.dumps(snapshot_payload),
            "created_at": now(),
        })
        snapshot.insert(ignore_permissions=True)

        final_amount = round(zakat_amount, 2)
        
        zakat_record = frappe.get_doc({
            "doctype": "Zakat Record",
            "user": user,
            "calculation_snapshot": snapshot.name,
            "zakat_type": zakat_type_doc.name,
            "nisab": nisab_value,
            "zakat_amount": final_amount,
            "currency": currency,
            "amount_paid": 0,
            "status": "Open",
            "notes": f"Auto-calc: {mode}",
            "valuation_date": today(),
            "order_number": f"ZAKAT-{frappe.generate_hash(length=10).upper()}",
        })
        zakat_record.insert(ignore_permissions=True)

        frappe.db.commit()

        # -------------------------------------------------
        # F. Response
        # -------------------------------------------------
        return resp_success({
            "snapshot_id": snapshot.name,
            "zakat_record_id": zakat_record.name,
            "order_number": zakat_record.order_number,
            "zakat_type": code,
            "nisab": nisab_value,
            "zakat_amount": final_amount,
            "currency": currency,
            "price_used": price,
            "status": zakat_record.status,
            "is_nisab_met": (total_value >= nisab_value)
        })

    except Exception:
        frappe.log_error(frappe.get_traceback(), "Zakat Calculator Error")
        return resp_error("Internal server error", 500)
# ------------------------------------------------------------------