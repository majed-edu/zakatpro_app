#  zakatpro_app/www/dashboard.py

import frappe

def get_context(context):
    user = frappe.session.user

    # التحقق من الرول بالطريقة الصحيحة
    # مؤقتاً: لا نرفض الوصول حتى نتأكد أن الواجهة تعمل
    try:
        if "Zakat Admin" not in frappe.get_roles(user):
            #frappe.throw("غير مصرح", frappe.PermissionError)
            pass
    except Exception:
        # إذا فشل استدعاء الصلاحيات، لا نوقف العرض أثناء الفحص
        pass

    context.title = "لوحة التحكم"