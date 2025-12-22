

import frappe

def redirect_after_login():
    user = frappe.session.user
    roles = frappe.get_roles(user)

    if "Zakat Admin" in roles:
        return "/dashboard"

    # لو لم يكن أدمن، اتركه على Desk الافتراضي
    return None


