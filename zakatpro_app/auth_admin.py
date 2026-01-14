

# import frappe

# def redirect_after_login():
#     user = frappe.session.user
#     roles = frappe.get_roles(user)

#     if "Zakat Admin" in roles:
#         # return "/dashboard"
#         return "/_layout"

#     # لو لم يكن أدمن، اتركه على Desk الافتراضي
#     return None




# auth_admin.py 
# في مسار zakatpro_app/auth_admin.py



import frappe

def redirect_after_login():
    user = frappe.session.user
    roles = frappe.get_roles(user)

    if "Zakat Admin" in roles:
        return "/dashboard"
        # return "/_layout"

    # لو لم يكن أدمن، اتركه على Desk الافتراضي
    return None

# وفي ملف ال hook.py:
# redirect_after_login = "zakatpro_app.auth_admin.redirect_after_login"