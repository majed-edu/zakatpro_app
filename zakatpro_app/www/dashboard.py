#  zakatpro_app/www/dashboard.py

import frappe

def get_context(context):
    user = frappe.session.user

    # التحقق من الرول بالطريقة الصحيحة
    if "Zakat Admin" not in frappe.get_roles(user):
        frappe.throw("غير مصرح", frappe.PermissionError)

    context.title = "لوحة التحكم"