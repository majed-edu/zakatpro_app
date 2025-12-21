import frappe

def on_login(login_manager):
    # التحقق: هل المستخدم هو Zakat Admin؟
    if "Zakat Admin" in frappe.get_roles(login_manager.user):
        # هل هو System Manager؟ (إذا نعم لا تحوله عشان ما يقفل عليك)
        if "System Manager" not in frappe.get_roles(login_manager.user):

            # توجيه إجباري (Redirect)
            frappe.local.response["type"] = "redirect"
            frappe.local.response["location"] = "/dashboard"

            # منع إكمال عملية الدخول التقليدية
            # (هذا يمنع تحميل الـ Desk والـ Workspace)
            return