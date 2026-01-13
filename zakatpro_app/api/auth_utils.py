# # zakatpro_app/api/auth_utils.py

# import frappe

# from functools import wraps
# from frappe import _
# from frappe.utils.password import check_password, set_encrypted_password, get_decrypted_password
# import secrets


# # ------------------------------------------------------------------
# # API KEY / API SECRET (PLAIN TEXT – DEV ONLY)
# # ------------------------------------------------------------------

# # ------------------------------------------------------------------
# # API KEY / SECRET GENERATOR (بدون تشفير)
# class APIError(Exception):
#     def __init__(self, message, code=400):
#         self.message = message
#         self.code = code
#         super().__init__(message)


# # ------------------------------------------------------------------
# # RESPONSE HELPERS
# # ------------------------------------------------------------------

# def resp_error(message, code=400):
#     try:
#         frappe.local.response["http_status_code"] = int(code)
#     except Exception:
#         pass

#     return {
#         "status": "error",
#         "message": str(message),
#         "data": None,
#         "code": code,
#     }


# def resp_success(data=None, message=""):
#     return {
#         "status": "success",
#         "message": message,
#         "data": data or {},
#         "code": 200,
#     }


# # ------------------------------------------------------------------
# # API KEY / SECRET GENERATOR (v15 SAFE)
# # ------------------------------------------------------------------

# # zakatpro_app/api/auth_utils.py


# def generate_user_api_credentials(user: str):
#     api_key = secrets.token_hex(8)      # 16 chars
#     api_secret = secrets.token_hex(16)  # 32 chars

#     # تحديث مباشر بدون فتح/حفظ Doc لتجنب version conflicts
#     frappe.db.set_value("User", user, "api_key", api_key, update_modified=True)
#     set_encrypted_password("User", user, api_secret, fieldname="api_secret")

#     return api_key, api_secret

# # API KEY AUTH DECORATOR
# # ------------------------------------------------------------------

# def require_api_key(fn):
#     @wraps(fn)
#     def wrapper(*args, **kwargs):
#         auth = frappe.get_request_header("Authorization")

#         if not auth or not auth.lower().startswith("token "):
#             raise APIError("Missing API token", 401)

#         try:
#             token = auth.split(" ", 1)[1]
#             api_key, api_secret = token.split(":", 1)
#         except Exception:
#             raise APIError("Invalid token format", 401)

#         user = frappe.db.get_value("User", {"api_key": api_key}, "name")
#         if not user:
#             raise APIError("Invalid API key", 401)

#         saved_secret = get_decrypted_password(
#             "User",
#             user,
#             "api_secret"
#         )

#         if saved_secret != api_secret:
#             raise APIError("Invalid API secret", 401)

#         frappe.local.request_user = user
#         return fn(*args, **kwargs)

#     return wrapper

# zakatpro_app/api/auth_utils.py

import frappe
from functools import wraps
from frappe.utils.password import set_encrypted_password, get_decrypted_password
#imports  # optional; if you still use it below

# IMPORTANT: use the SAME APIError/resp_* used everywhere else
from .utils import APIError


def generate_user_api_credentials(user: str):
    """
    Generates api_key + api_secret and stores them on the User.
    api_secret stored encrypted using set_encrypted_password.
    """
    import secrets
    api_key = secrets.token_hex(8)      # 16 bytes hex => 16 chars? actually 16 bytes => 32 hex chars
    api_secret = secrets.token_hex(16)  # 32 bytes hex => 64 hex chars

    frappe.db.set_value("User", user, "api_key", api_key, update_modified=True)
    set_encrypted_password("User", user, api_secret, fieldname="api_secret")

    return api_key, api_secret


def require_api_key(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        auth = frappe.get_request_header("Authorization")

        if not auth or not auth.lower().startswith("token "):
            raise APIError("Missing API token", 401)

        try:
            token = auth.split(" ", 1)[1]
            api_key, api_secret = token.split(":", 1)
        except Exception:
            raise APIError("Invalid token format", 401)

        user = frappe.db.get_value("User", {"api_key": api_key}, "name")
        if not user:
            raise APIError("Invalid API key", 401)

        saved_secret = get_decrypted_password("User", user, "api_secret")
        if saved_secret != api_secret:
            raise APIError("Invalid API secret", 401)

        frappe.local.request_user = user
        return fn(*args, **kwargs)

    return wrapper
