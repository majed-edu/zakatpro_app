# import frappe
# import re
# import secrets
# from functools import wraps
# from frappe.auth import LoginManager
# from frappe.utils.password import (
#     get_decrypted_password,
#     set_encrypted_password
# )

# # ------------------------------------------------------------------
# # API ERROR
# # ------------------------------------------------------------------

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

# def generate_user_api_credentials(user: str):
#     """
#     Creates and stores API Key + API Secret for a given User.
#     Returns (api_key, api_secret)
#     """

#     api_key = secrets.token_hex(8)
#     api_secret = secrets.token_hex(16)

#     frappe.db.set_value("User", user, "api_key", api_key)
#     set_encrypted_password("User", user, api_secret, fieldname="api_secret")

#     frappe.db.commit()

#     return api_key, api_secret


# # ------------------------------------------------------------------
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


# # ------------------------------------------------------------------
# # HELPERS
# # ------------------------------------------------------------------

# def _slugify(text: str) -> str:
#     text = text.strip().lower()
#     text = re.sub(r"[^\w\s-]", "", text)
#     text = re.sub(r"[\s_-]+", ".", text)
#     return text


# def _generate_unique_username(full_name: str) -> str:
#     base = _slugify(full_name) or "user"
#     username = base
#     counter = 1

#     while frappe.db.exists("User", {"username": username}):
#         username = f"{base}.{counter}"
#         counter += 1

#     return username


# # ------------------------------------------------------------------
# # AUTH REGISTER
# # ------------------------------------------------------------------

# @frappe.whitelist(allow_guest=True)
# def auth_register(full_name, email, phone=None, password=None):

#     if not full_name or not email or not password:
#         return resp_error("Full name, email and password are required", 422)

#     if frappe.db.exists("User", {"email": email}):
#         return resp_error("Email already registered", 400)

#     if phone and frappe.db.exists("User", {"mobile_no": phone}):
#         return resp_error("Mobile number already registered", 400)

#     try:
#         # Split full name safely
#         parts = full_name.strip().split()
#         first_name = parts[0]
#         last_name = " ".join(parts[1:]) if len(parts) > 1 else ""

#         # Generate internal username (not login)
#         username = frappe.generate_hash(length=10)

#         # Decide default role
#         default_role = "Customer"
#         if frappe.db.exists("Role", "Zakat Admin"):
#             default_role = "Zakat Admin"

#         # Create user document (Frappe 15 compliant)
#         user = frappe.get_doc({
#             "doctype": "User",
#             "email": email,
#             "username": username,
#             "first_name": first_name,
#             "last_name": last_name,
#             "mobile_no": phone,
#             "enabled": 1,
#             "send_welcome_email": 0,
#             "user_type": "Website User",
#             "new_password": password,   # ✅ الطريقة الصحيحة
#         })

#         user.insert(ignore_permissions=True)

#         # Assign role AFTER insert
#         if default_role:
#             user.add_roles(default_role)

#         # Generate API credentials
#         api_key, api_secret = generate_user_api_credentials(user.name)

#         frappe.db.commit()

#         return resp_success(
#             {
#                 "user": {
#                     "id": user.name,
#                     "username": user.username,
#                     "email": user.email,
#                     "first_name": user.first_name,
#                     "last_name": user.last_name,
#                     "phone": user.mobile_no,
#                     "roles": [r.role for r in user.roles],
#                 },
#                 "api_key": api_key,
#                 "api_secret": api_secret,
#             },
#             "Account created successfully",
#         )

#     except Exception:
#         frappe.log_error(frappe.get_traceback(), "Auth Register Error")
#         return resp_error("Internal server error", 500)


# # ------------------------------------------------------------------
# # AUTH LOGIN
# # ------------------------------------------------------------------

# # ------------------------------------------------------------------
# # AUTH LOGIN (SAFE – NO API KEY REGENERATION)
# # ------------------------------------------------------------------

# @frappe.whitelist(allow_guest=True)
# def auth_login(email=None, password=None):

#     if not email or not password:
#         return resp_error("Email and password required", 422)

#     try:
#         # Get user by email
#         user_id = frappe.db.get_value("User", {"email": email}, "name")
#         if not user_id:
#             return resp_error("Invalid email or password", 401)

#         # Authenticate using Frappe login manager
#         login_manager = LoginManager()
#         login_manager.authenticate(user=user_id, pwd=password)
#         login_manager.post_login()

#         user = frappe.get_doc("User", user_id)

#         # 🔒 IMPORTANT: DO NOT GENERATE NEW API KEYS HERE
#         if not user.api_key:
#             return resp_error(
#                 "API key not found for this user. Please contact support.",
#                 500,
#             )

#         api_key = user.api_key

#         try:
#             api_secret = get_decrypted_password(
#                 "User",
#                 user_id,
#                 "api_secret"
#             )
#         except Exception:
#             return resp_error(
#                 "API secret not found or corrupted. Please contact support.",
#                 500,
#             )

#         return resp_success(
#             {
#                 "user": {
#                     "id": user.name,
#                     "email": user.email,
#                     "first_name": user.first_name,
#                     "last_name": user.last_name,
#                     "phone": user.mobile_no,
#                     "roles": [r.role for r in user.roles],
#                 },
#                 "api_key": api_key,
#                 "api_secret": api_secret,
#             },
#             "Login successful",
#         )

#     except frappe.AuthenticationError:
#         return resp_error("Invalid email or password", 401)

#     except Exception:
#         frappe.log_error(frappe.get_traceback(), "Auth Login Error")
#         return resp_error("Internal server error", 500)




import frappe
import re
import secrets
from functools import wraps
from frappe.auth import LoginManager
from frappe.utils.password import (
    get_decrypted_password,
    set_encrypted_password
)
from .auth_utils import generate_user_api_credentials, require_api_key
import frappe
import json
from typing import Dict, Any
from frappe.utils.password import check_password

from frappe.utils import now

from .utils import resp_error, resp_success



# ------------------------------------------------------------------
# API ERROR
# ------------------------------------------------------------------

class APIError(Exception):
    def __init__(self, message, code=400):
        self.message = message
        self.code = code
        super().__init__(message)


# ------------------------------------------------------------------
# RESPONSE HELPERS
# ------------------------------------------------------------------

def resp_error(message, code=400):
    try:
        frappe.local.response["http_status_code"] = int(code)
    except Exception:
        pass

    return {
        "status": "error",
        "message": str(message),
        "data": None,
        "code": code,
    }


def resp_success(data=None, message=""):
    return {
        "status": "success",
        "message": message,
        "data": data or {},
        "code": 200,
    }


# ------------------------------------------------------------------
# API KEY / SECRET GENERATOR (v15 SAFE)
# ------------------------------------------------------------------



# ------------------------------------------------------------------
# HELPERS
# ------------------------------------------------------------------

def _slugify(text: str) -> str:
    text = text.strip().lower()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_-]+", ".", text)
    return text


def _generate_unique_username(full_name: str) -> str:
    base = _slugify(full_name) or "user"
    username = base
    counter = 1

    while frappe.db.exists("User", {"username": username}):
        username = f"{base}.{counter}"
        counter += 1

    return username


# ------------------------------------------------------------------
# AUTH REGISTER
# ------------------------------------------------------------------
@frappe.whitelist(allow_guest=True)
def auth_register(full_name, email, phone=None, password=None):

    if not full_name or not email or not password:
        return resp_error("Full name, email and password are required", 422)

    if frappe.db.exists("User", {"email": email}):
        return resp_error("Email already registered", 400)

    if phone and frappe.db.exists("User", {"mobile_no": phone}):
        return resp_error("Mobile number already registered", 400)

    try:
        # Split full name safely
        parts = full_name.strip().split()
        first_name = parts[0]
        last_name = " ".join(parts[1:]) if len(parts) > 1 else ""

        # Generate internal username (not login)
        username = frappe.generate_hash(length=10)

        # Decide default role
        default_role = "Customer"
        if frappe.db.exists("Role", "Zakat Admin"):
            default_role = "Zakat Admin"

        # Create user document
        user = frappe.get_doc({
            "doctype": "User",
            "email": email,
            "username": username,
            "first_name": first_name,
            "last_name": last_name,
            "mobile_no": phone,
            "enabled": 1,
            "send_welcome_email": 0,
            "user_type": "Website User",
            "new_password": password,
        })

        user.insert(ignore_permissions=True)

        if default_role:
            user.add_roles(default_role)

        # ----------------------------------------------------------------
        # ✅ التصحيح: إنشاء البريد بدون تفعيل، ثم تفعيله بالقوة عبر DB
        # ----------------------------------------------------------------
        if not frappe.db.exists("Email Account", {"email_id": email}):
            # 1. إنشاء الحساب مع إيقاف الإرسال لتجنب فحص الاتصال البطيء
            email_doc = frappe.get_doc({
                "doctype": "Email Account",
                "email_account_name": full_name,
                "email_id": email,
                "password": "dummy_password_123",
                "enable_outgoing": 0,           # ⛔ مغلق مؤقتاً لتسريع الحفظ
                "default_outgoing": 0,
                "enable_incoming": 0,
                "smtp_server": "localhost"      # لا تستخدم البورت 8000
            })
            email_doc.insert(ignore_permissions=True)

            # 2. تفعيل الخيارات مباشرة في قاعدة البيانات (تجاوز الفحص)
            frappe.db.set_value("Email Account", email_doc.name, "enable_outgoing", 1)
            frappe.db.set_value("Email Account", email_doc.name, "default_outgoing", 1)
        # ----------------------------------------------------------------

        # Generate API credentials
        api_key, api_secret = generate_user_api_credentials(user.name)

        frappe.db.commit()

        return resp_success(
            {
                "user": {
                    "id": user.name,
                    "username": user.username,
                    "email": user.email,
                    "first_name": user.first_name,
                    "last_name": user.last_name,
                    "phone": user.mobile_no,
                    "roles": [r.role for r in user.roles],
                },
                "api_key": api_key,
                "api_secret": api_secret,
            },
            "Account created successfully",
        )

    except Exception:
        frappe.log_error(frappe.get_traceback(), "Auth Register Error")
        return resp_error("Internal server error", 500)
# ------------------------------------------------------------------
# AUTH LOGIN
# ------------------------------------------------------------------

# ------------------------------------------------------------------
# AUTH LOGIN (SAFE – NO API KEY REGENERATION)
# ------------------------------------------------------------------
@frappe.whitelist(allow_guest=True)
def auth_login(email=None, password=None):
    if not email or not password:
        return resp_error("Email and password required", 422)

    try:
        # الحصول على المستخدم باستخدام البريد الإلكتروني
        user_id = frappe.db.get_value("User", {"email": email}, "name")
        if not user_id:
            return resp_error("Invalid email or password", 401)

        # التحقق من كلمة المرور باستخدام Frappe login manager
        login_manager = LoginManager()
        login_manager.authenticate(user=user_id, pwd=password)
        login_manager.post_login()

        user = frappe.get_doc("User", user_id)

        # التحقق من الـ API key و الـ API secret
        if not user.api_key:
            return resp_error("API key not found for this user. Please contact support.", 500)

        api_key = user.api_key
        try:
            api_secret = get_decrypted_password("User", user_id, "api_secret")
        except Exception:
            return resp_error("API secret not found or corrupted. Please contact support.", 500)

        # Return the response with the API key and secret
        return resp_success(
            {
                "user": {
                    "id": user.name,
                    "email": user.email,
                    "first_name": user.first_name,
                    "last_name": user.last_name,
                    "phone": user.mobile_no,
                    "roles": [r.role for r in user.roles],
                },
                "api_key": api_key,
                "api_secret": api_secret,
            },
            "Login successful",
        )

    except frappe.AuthenticationError:
        return resp_error("Invalid email or password", 401)

    except Exception as e:
        # Log the error for further investigation
        frappe.log_error(frappe.get_traceback(), "Auth Login Error")
        
        # Ensure any open operations are closed gracefully
        # Here, ensure the process is clean and no open transactions are left
        if hasattr(frappe.local, "transaction"):
            frappe.local.transaction.rollback()

        return resp_error(f"Internal server error: {str(e)}", 500)

    finally:
        # Ensure any open resources or transactions are properly closed.
        # Frappe automatically handles closing database connections, but you can manually ensure this
        if hasattr(frappe.local, "transaction"):
            frappe.local.transaction.commit()
