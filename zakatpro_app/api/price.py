# import frappe
# from frappe.utils import now

# from .utils import resp_error, resp_success
# from .auth_utils import require_api_key


# # ------------------------------------------------------------------
# # 1️⃣ READ: Get Latest Price (للموبايل - قراءة السعر)
# # ------------------------------------------------------------------

# @frappe.whitelist()
# @require_api_key
# def price_source_latest(asset_type="gold", **kwargs):
#     """
#     Get the latest price for a specific asset (e.g., gold).
#     Using 'creation' for sorting to ensure precision.
#     """
#     try:
#         # ✅ التعديل هنا: الترتيب حسب وقت الإنشاء (creation) لضمان جلب الأحدث بدقة
#         record = frappe.get_all(
#             "Price Source",
#             filters={"asset_type": asset_type},
#             # أضفنا creation للقائمة
#             fields=["value", "currency", "provider", "effective_date", "creation"],
#             # غيرنا الترتيب ليعتمد على وقت السيرفر بدلاً من التاريخ فقط
#             order_by="creation desc",
#             limit_page_length=1
#         )

#         if not record:
#             return resp_error(f"No price source found for {asset_type}", 404)

#         r = record[0]

#         try:
#             price_value = float(r.get("value") or 0)
#         except (TypeError, ValueError):
#             price_value = 0.0

#         return resp_success({
#             "asset_type": asset_type,
#             "price": price_value,
#             "currency": r.get("currency"),
#             "provider": r.get("provider"),
#             "effective_date": r.get("effective_date"),
#             "created_at": r.get("creation") # لكي تتأكد من وقت السجل
#         }, "Price retrieved successfully")

#     except Exception:
#         frappe.log_error(frappe.get_traceback(), "Price Source Error")
#         return resp_error("Internal server error", 500)


# # ------------------------------------------------------------------
# # 2️⃣ WRITE: Update Price (للأدمن والاختبار - تحديث السعر)
# # ------------------------------------------------------------------

# @frappe.whitelist()
# @require_api_key
# def update_price(asset_type, value, currency="YER", provider="Manual Update", **kwargs):
#     """
#     API to update asset price.
#     """
#     try:
#         if not asset_type:
#             return resp_error("asset_type is required", 422)

#         try:
#             val = float(value)
#         except (TypeError, ValueError):
#             return resp_error("Value must be a valid number", 422)

#         if val <= 0:
#             return resp_error("Value must be greater than 0", 422)

#         new_price = frappe.get_doc({
#             "doctype": "Price Source",
#             "asset_type": asset_type,
#             "value": val,
#             "currency": currency,
#             "provider": provider,
#             "effective_date": now()
#         })
        
#         new_price.insert(ignore_permissions=True)
#         frappe.db.commit()

#         return resp_success({
#             "asset_type": asset_type,
#             "new_price": val,
#             "currency": currency,
#             "created_at": new_price.creation
#         }, "Price updated successfully")

#     except Exception:
#         frappe.log_error(frappe.get_traceback(), "Update Price Error")
#         return resp_error("Internal server error", 500)










# -------------------------- كود جديد حديث --------------------------

# import frappe
# from frappe.utils import now
# from .utils import resp_error, resp_success
# from .auth_utils import require_api_key

# # ------------------------------------------------------------------
# # 1️⃣ READ: Get Latest Price (للموبايل - قراءة السعر)
# # ------------------------------------------------------------------

# @frappe.whitelist()
# @require_api_key
# def price_source_latest(asset_type="gold", **kwargs):
#     """
#     Get the latest price for a specific asset.
#     هذه الدالة ديناميكية: تعمل مع (gold, silver, fitr, honey...)
#     """
#     try:
#         # تنظيف المدخلات
#         asset_type = (asset_type or "gold").strip()

#         # جلب أحدث سجل بناءً على وقت الإنشاء (Creation Time)
#         record = frappe.get_all(
#             "Price Source",
#             filters={"asset_type": asset_type},
#             fields=["value", "currency", "provider", "effective_date", "creation"],
#             order_by="creation desc", # الأحدث
#             limit_page_length=1
#         )

#         if not record:
#             return resp_error(f"No price source found for {asset_type}", 404)

#         r = record[0]

#         try:
#             price_value = float(r.get("value") or 0)
#         except (TypeError, ValueError):
#             price_value = 0.0

#         return resp_success({
#             "asset_type": asset_type,
#             "price": price_value,
#             "currency": r.get("currency"),
#             "provider": r.get("provider"),
#             "effective_date": r.get("effective_date"),
#             "last_updated": r.get("creation")
#         }, "Price retrieved successfully")

#     except Exception:
#         frappe.log_error(frappe.get_traceback(), "Price Source Error")
#         return resp_error("Internal server error", 500)


# # ------------------------------------------------------------------
# # 2️⃣ WRITE: Update Price (تحديث السعر - للأدمن أو التطبيق)
# # ------------------------------------------------------------------

# @frappe.whitelist()
# @require_api_key
# def update_price(asset_type, value, currency="YER", provider="Manual Update", **kwargs):
#     """
#     API to update asset price.
#     تقوم بإضافة سجل جديد (New Entry) بدلاً من تعديل القديم، للحفاظ على التاريخ.
#     """
#     try:
#         if not asset_type:
#             return resp_error("asset_type is required", 422)

#         try:
#             val = float(value)
#         except (TypeError, ValueError):
#             return resp_error("Value must be a valid number", 422)

#         if val <= 0:
#             return resp_error("Value must be greater than 0", 422)

#         # إنشاء سجل سعر جديد
#         new_price = frappe.get_doc({
#             "doctype": "Price Source",
#             "asset_type": asset_type,
#             "value": val,
#             "currency": currency,
#             "provider": provider,
#             "effective_date": now()
#         })
        
#         new_price.insert(ignore_permissions=True)
#         frappe.db.commit()

#         return resp_success({
#             "asset_type": asset_type,
#             "new_price": val,
#             "currency": currency,
#             "created_at": new_price.creation
#         }, "Price updated successfully")

#     except Exception:
#         frappe.log_error(frappe.get_traceback(), "Update Price Error")
#         return resp_error("Internal server error", 500)








#  ------------------------------كود جديد مره ثانيه - -----------------------


import frappe
from frappe.utils import now
from .utils import resp_error, resp_success
from .auth_utils import require_api_key

# ------------------------------------------------------------------
# 1️⃣ READ: Get Latest Price (للموبايل - قراءة السعر)
# ------------------------------------------------------------------
@frappe.whitelist()
@require_api_key
def price_source_latest(asset_type="gold", **kwargs):
    """
    Get the latest price for a specific asset (e.g., gold).
    Using 'creation' for sorting to ensure precision.
    """
    try:
        # تنظيف المدخلات
        asset_type = (asset_type or "gold").strip()

        # ✅ الترتيب حسب وقت الإنشاء (creation) لضمان جلب الأحدث بدقة
        record = frappe.get_all(
            "Price Source",
            filters={"asset_type": asset_type},
            # أضفنا creation للقائمة
            fields=["value", "currency", "provider", "effective_date", "creation"],
            # الترتيب يعتمد على وقت السيرفر (الأحدث أولاً)
            order_by="creation desc",
            limit_page_length=1
        )

        if not record:
            return resp_error(f"No price source found for {asset_type}", 404)

        r = record[0]

        try:
            price_value = float(r.get("value") or 0)
        except (TypeError, ValueError):
            price_value = 0.0

        return resp_success({
            "asset_type": asset_type,
            "price": price_value,
            "currency": r.get("currency"),
            "provider": r.get("provider"),
            "effective_date": r.get("effective_date"),
            "created_at": r.get("creation") # لكي تتأكد من وقت السجل
        }, "Price retrieved successfully")

    except Exception:
        frappe.log_error(frappe.get_traceback(), "Price Source Error")
        return resp_error("Internal server error", 500)


# ------------------------------------------------------------------
# 2️⃣ WRITE: Update Price (للأدمن والاختبار - تحديث السعر)
# ------------------------------------------------------------------
@frappe.whitelist()
@require_api_key
def update_price(asset_type, value, currency="YER", provider="Manual Update", **kwargs):
    """
    API to update asset price.
    Creates a new record for history tracking instead of overwriting.
    """
    try:
        if not asset_type:
            return resp_error("asset_type is required", 422)

        try:
            val = float(value)
        except (TypeError, ValueError):
            return resp_error("Value must be a valid number", 422)

        if val <= 0:
            return resp_error("Value must be greater than 0", 422)

        # إنشاء مستند جديد (New Doc) لحفظ تاريخ الأسعار
        new_price = frappe.get_doc({
            "doctype": "Price Source",
            "asset_type": asset_type,
            "value": val,
            "currency": currency,
            "provider": provider,
            "effective_date": now()
        })
        
        # تجاهل الصلاحيات لأن المستخدم (أو الـ API) قد لا يملك صلاحية إنشاء مباشرة
        new_price.insert(ignore_permissions=True)
        frappe.db.commit()

        return resp_success({
            "asset_type": asset_type,
            "new_price": val,
            "currency": currency,
            "created_at": new_price.creation
        }, "Price updated successfully")

    except Exception:
        frappe.log_error(frappe.get_traceback(), "Update Price Error")
        return resp_error("Internal server error", 500)