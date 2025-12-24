# import frappe
# import json
# from .utils import resp_error, resp_success
# from .auth_utils import require_api_key


# @frappe.whitelist()
# @require_api_key
# def zakat_types_list(active_only=True, **kwargs):
#     try:
#         # Normalize boolean input
#         if isinstance(active_only, str):
#             active_only = active_only.lower() in ("1", "true", "yes")

#         filters = {}
#         if active_only:
#             filters["is_active"] = 1

#         types = frappe.get_all(
#             "Zakat Type",
#             filters=filters,
#             fields=["code", "title", "description", "is_active", "input_schema"]
#         )

#         for t in types:
#             try:
#                 t["input_schema"] = json.loads(t["input_schema"] or "[]")
#             except Exception:
#                 t["input_schema"] = []

#         return resp_success({"types": types})

#     except Exception:
#         frappe.log_error(frappe.get_traceback(), "Zakat Type List Error")
#         return resp_error("Internal server error", 500)


# @frappe.whitelist()
# @require_api_key
# def zakat_type_get(code=None, **kwargs):
#     try:
#         code = (code or "").strip().lower()
#         if not code:
#             return resp_error("code required", 422)

#         # ✅ Avoid DoesNotExistError
#         name = frappe.db.get_value("Zakat Type", {"code": code}, "name")
#         if not name:
#             return resp_error(f"Zakat Type '{code}' not found", 404)

#         doc = frappe.get_doc("Zakat Type", name)

#         try:
#             schema = json.loads(doc.input_schema or "[]")
#         except Exception:
#             schema = []

#         return resp_success({
#             "code": doc.code,
#             "title": doc.title,
#             "description": doc.description,
#             "is_active": doc.is_active,
#             "input_schema": schema,
#         })

#     except Exception:
#         frappe.log_error(frappe.get_traceback(), "Zakat Type Get Error")
#         return resp_error("Internal server error", 500)




# import frappe
# import json
# from .utils import resp_error, resp_success
# from .auth_utils import require_api_key

# ------------------------------------------------------------------
# 1. List All Types (للقائمة الرئيسية في التطبيق)
# ------------------------------------------------------------------

# @frappe.whitelist()
# @require_api_key
# def zakat_types_list(active_only=True, **kwargs):
#     try:
#         # Normalize boolean input
#         if isinstance(active_only, str):
#             active_only = active_only.lower() in ("1", "true", "yes")

#         filters = {}
#         if active_only:
#             filters["is_active"] = 1

#         # ✅ جلب الحقول الجديدة التي أضفناها في قاعدة البيانات
#         # هذا يسمح للتطبيق بعرض (الوحدة، النصاب، النسبة) للمستخدم
#         fields_to_fetch = [
#             "code", 
#             "title", 
#             "description", 
#             "is_active", 
#             "input_schema",
#             # 👇 الحقول الجديدة 👇
#             "asset_type", 
#             "calculation_mode", 
#             "unit", 
#             "threshold", 
#             "zakat_rate"
#         ]

#         types = frappe.get_all(
#             "Zakat Type",
#             filters=filters,
#             fields=fields_to_fetch,
#             order_by="idx asc, name asc" # ترتيب منطقي
#         )

#         # تحويل schema من نص إلى JSON حقيقي
#         for t in types:
#             try:
#                 t["input_schema"] = json.loads(t["input_schema"] or "[]")
#             except Exception:
#                 t["input_schema"] = []

#         return resp_success({"types": types})

#     except Exception:
#         frappe.log_error(frappe.get_traceback(), "Zakat Type List Error")
#         return resp_error("Internal server error", 500)


# # ------------------------------------------------------------------
# # 2. Get Single Type Details (لتفاصيل النوع)
# # ------------------------------------------------------------------

# @frappe.whitelist()
# @require_api_key
# def zakat_type_get(code=None, **kwargs):
#     try:
#         code = (code or "").strip()
#         if not code:
#             return resp_error("code required", 422)

#         # البحث عن الاسم بناءً على الكود
#         name = frappe.db.get_value("Zakat Type", {"code": code}, "name")
        
#         if not name:
#             # محاولة بحث مرنة (Case Insensitive) إذا لم يجد تطابق تام
#             name = frappe.db.get_value("Zakat Type", {"code": code}, "name") 
#             if not name:
#                 return resp_error(f"Zakat Type '{code}' not found", 404)

#         # جلب المستند كاملاً
#         doc = frappe.get_doc("Zakat Type", name)

#         try:
#             schema = json.loads(doc.input_schema or "[]")
#         except Exception:
#             schema = []

#         # ✅ إرجاع البيانات شاملة الحقول الجديدة
#         return resp_success({
#             "code": doc.code,
#             "title": doc.title,
#             "description": doc.description,
#             "is_active": doc.is_active,
#             "input_schema": schema,
            
#             # 👇 الحقول الجديدة المهمة للحساب والعرض 👇
#             "asset_type": doc.asset_type,
#             "calculation_mode": doc.calculation_mode,
#             "unit": doc.unit,
#             "threshold": doc.threshold,
#             "zakat_rate": doc.zakat_rate
#         })

#     except Exception:
#         frappe.log_error(frappe.get_traceback(), "Zakat Type Get Error")
#         return resp_error("Internal server error", 500)









import frappe
import json
from .utils import resp_error, resp_success
from .auth_utils import require_api_key

# ------------------------------------------------------------------
# 1. List All Types (للقائمة الرئيسية) - الهيكلية القديمة
# ------------------------------------------------------------------
@frappe.whitelist()
@require_api_key
def zakat_types_list(active_only=True, **kwargs):
    try:
        # تطبيع المدخلات (تحويل النص إلى قيمة منطقية)
        if isinstance(active_only, str):
            active_only = active_only.lower() in ("1", "true", "yes")

        filters = {}
        if active_only:
            filters["is_active"] = 1

        # جلب الحقول الأساسية فقط (بدون حقول الحساب الجديدة)
        types = frappe.get_all(
            "Zakat Type",
            filters=filters,
            fields=["code", "title", "description", "is_active", "input_schema"]
        )

        # تحويل schema من نص إلى JSON
        for t in types:
            try:
                t["input_schema"] = json.loads(t["input_schema"] or "[]")
            except Exception:
                t["input_schema"] = []

        # إرجاع القائمة داخل مفتاح "types"
        return resp_success({"types": types})

    except Exception:
        frappe.log_error(frappe.get_traceback(), "Zakat Type List Error")
        return resp_error("Internal server error", 500)


# ------------------------------------------------------------------
# 2. Get Single Type Details (للتفاصيل) - الهيكلية القديمة
# ------------------------------------------------------------------
@frappe.whitelist()
@require_api_key
def zakat_type_get(code=None, **kwargs):
    try:
        code = (code or "").strip().lower()
        if not code:
            return resp_error("code required", 422)

        # البحث عن الاسم بناءً على الكود
        name = frappe.db.get_value("Zakat Type", {"code": code}, "name")
        if not name:
            return resp_error(f"Zakat Type '{code}' not found", 404)

        doc = frappe.get_doc("Zakat Type", name)

        try:
            schema = json.loads(doc.input_schema or "[]")
        except Exception:
            schema = []

        # إرجاع البيانات بنفس الهيكلية القديمة تماماً
        return resp_success({
            "code": doc.code,
            "title": doc.title,
            "description": doc.description,
            "is_active": doc.is_active,
            "input_schema": schema,
        })

    except Exception:
        frappe.log_error(frappe.get_traceback(), "Zakat Type Get Error")
        return resp_error("Internal server error", 500)