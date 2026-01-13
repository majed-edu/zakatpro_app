import frappe
import json
from frappe import _

# دالة مساعدة للرد (تأكد من وجودها أو انسخها)
def resp_success(data):
    return {"status": "success", "data": data}

def resp_error(msg, code):
    frappe.response['http_status_code'] = code
    return {"status": "error", "message": msg}

# ------------------------------------------------------------------
# 1. قائمة أنواع الزكاة (Zakat Types List)
# ------------------------------------------------------------------
@frappe.whitelist(allow_guest=True)
def zakat_types_list(active_only=True, **kwargs):
    try:
        # معالجة المدخلات
        if isinstance(active_only, str):
            active_only = active_only.lower() in ("1", "true", "yes")

        filters = {}
        if active_only:
            filters["is_active"] = 1 

        # === الحل الجذري لمشكلة الزوار ===
        # استخدام ignore_permissions=True ليتمكن Guest من القراءة
        types = frappe.get_all(
            "Zakat Type",
            filters=filters,
            fields=["code", "title", "description", "is_active", "input_schema"],
            order_by="idx asc, title asc",
            ignore_permissions=True 
        )

        # تحويل schema من نص إلى JSON
        for t in types:
            try:
                t["input_schema"] = json.loads(t["input_schema"] or "[]")
            except Exception:
                t["input_schema"] = []

        return resp_success({"types": types})

    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Zakat Type List Error")
        return resp_error("Internal server error", 500)


# ------------------------------------------------------------------
# 2. تفاصيل نوع زكاة محدد (Single Type Details)
# ------------------------------------------------------------------
@frappe.whitelist(allow_guest=True)
def zakat_type_get(code=None, **kwargs):
    try:
        code = (code or "").strip()
        if not code:
            return resp_error("code required", 422)

        # استخدام ignore_permissions=True هنا أيضاً
        records = frappe.get_all(
            "Zakat Type",
            filters={"code": code},
            fields=["code", "title", "description", "is_active", "input_schema"],
            limit_page_length=1,
            ignore_permissions=True
        )

        if not records:
            return resp_error(f"Zakat Type '{code}' not found", 404)

        doc = records[0]

        try:
            schema = json.loads(doc.input_schema or "[]")
        except Exception:
            schema = []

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
# import frappe
# import json
# from .utils import resp_error, resp_success
# from .auth_utils import require_api_key

# # ------------------------------------------------------------------
# # 1. List All Types (للقائمة الرئيسية)
# # ------------------------------------------------------------------
# @frappe.whitelist(allow_guest=True)
# ##@require_api_key
# def zakat_types_list(active_only=True, **kwargs):
#     try:
#         # تطبيع المدخلات
#         if isinstance(active_only, str):
#             active_only = active_only.lower() in ("1", "true", "yes")

#         filters = {}
#         if active_only:
#             # تأكد من اسم الحقل في قاعدة بياناتك (هل هو is_active أم disabled؟)
#             # الكود هنا يفترض أنه is_active بناءً على ما أرسلته
#             filters["is_active"] = 1 

#         # === التعديل الجوهري هنا ===
#         # إضافة ignore_permissions=True للسماح للزوار بجلب البيانات
#         types = frappe.get_all(
#             "Zakat Type",
#             filters=filters,
#             fields=["code", "title", "description", "is_active", "input_schema"],
#             ignore_permissions=True 
#         )

#         # تحويل schema من نص إلى JSON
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
# # 2. Get Single Type Details (للتفاصيل)
# # ------------------------------------------------------------------
# @frappe.whitelist(allow_guest=True)
# ##@require_api_key
# def zakat_type_get(code=None, **kwargs):
#     try:
#         code = (code or "").strip() # إزالة lower() لضمان تطابق الكود بدقة إذا كان حساساً
#         if not code:
#             return resp_error("code required", 422)

#         # === التعديل الجوهري هنا ===
#         # استبدلنا frappe.get_doc بـ frappe.get_all مع ignore_permissions
#         # لأن get_doc تفحص الصلاحيات وتمنع الزوار
#         records = frappe.get_all(
#             "Zakat Type",
#             filters={"code": code},
#             fields=["code", "title", "description", "is_active", "input_schema"],
#             limit_page_length=1,
#             ignore_permissions=True
#         )

#         if not records:
#             return resp_error(f"Zakat Type '{code}' not found", 404)

#         doc = records[0]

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

# # ------------------------------------------------------------------
# # 1. List All Types (للقائمة الرئيسية) - الهيكلية القديمة
# # ------------------------------------------------------------------
# @frappe.whitelist(allow_guest=True)
# ##@require_api_key
# def zakat_types_list(active_only=True, **kwargs):
#     try:
#         # تطبيع المدخلات (تحويل النص إلى قيمة منطقية)
#         if isinstance(active_only, str):
#             active_only = active_only.lower() in ("1", "true", "yes")

#         filters = {}
#         if active_only:
#             filters["is_active"] = 1

#         # جلب الحقول الأساسية فقط (بدون حقول الحساب الجديدة)
#         types = frappe.get_all(
#             "Zakat Type",
#             filters=filters,
#             fields=["code", "title", "description", "is_active", "input_schema"]
#         )

#         # تحويل schema من نص إلى JSON
#         for t in types:
#             try:
#                 t["input_schema"] = json.loads(t["input_schema"] or "[]")
#             except Exception:
#                 t["input_schema"] = []

#         # إرجاع القائمة داخل مفتاح "types"
#         return resp_success({"types": types})

#     except Exception:
#         frappe.log_error(frappe.get_traceback(), "Zakat Type List Error")
#         return resp_error("Internal server error", 500)


# # ------------------------------------------------------------------
# # 2. Get Single Type Details (للتفاصيل) - الهيكلية القديمة
# # ------------------------------------------------------------------
# @frappe.whitelist(allow_guest=True)
# ##@require_api_key
# def zakat_type_get(code=None, **kwargs):
#     try:
#         code = (code or "").strip().lower()
#         if not code:
#             return resp_error("code required", 422)

#         # البحث عن الاسم بناءً على الكود
#         name = frappe.db.get_value("Zakat Type", {"code": code}, "name")
#         if not name:
#             return resp_error(f"Zakat Type '{code}' not found", 404)

#         doc = frappe.get_doc("Zakat Type", name)

#         try:
#             schema = json.loads(doc.input_schema or "[]")
#         except Exception:
#             schema = []

#         # إرجاع البيانات بنفس الهيكلية القديمة تماماً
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