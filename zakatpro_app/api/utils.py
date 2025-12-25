# import frappe
# import time
# import secrets

# from frappe.exceptions import AuthenticationError
# from frappe.exceptions import PermissionError as FrappePermissionError
# from frappe.utils.password import set_encrypted_password

# DEBUG = True


# def _log(tag, data=None):
#     if DEBUG:
#         frappe.logger().info(f"[{tag}] {data}")


# def _error(tag, data=None):
#     frappe.logger().error(f"[ERROR:{tag}] {data}")


# class APIError(Exception):
#     def __init__(self, message, code=400):
#         self.message = message
#         self.code = code
#         super().__init__(message)


# def resp_error(msg, code=400):
#     try:
#         frappe.local.response["http_status_code"] = int(code)
#     except Exception:
#         pass

#     return {
#         "status": "error",
#         "message": str(msg),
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


# def handle_api_error(e):
#     if isinstance(e, APIError):
#         return resp_error(e.message, e.code)

#     if isinstance(e, AuthenticationError):
#         return resp_error("Unauthorized", 401)

#     if isinstance(e, FrappePermissionError):
#         return resp_error("Forbidden", 403)

#     _error("Unhandled Exception", frappe.get_traceback())
#     return resp_error("Internal server error", 500)


# def normalize(data):
#     if not isinstance(data, dict):
#         return {
#             "status": "error",
#             "message": "Invalid response format",
#             "data": None,
#             "code": 500,
#         }

#     if "message" in data and isinstance(data["message"], dict):
#         inner = data["message"]
#         return {
#             "status": inner.get("status", "success"),
#             "message": inner.get("message", ""),
#             "data": inner.get("data", None),
#             "code": inner.get("code", 200),
#         }

#     return {
#         "status": data.get("status", "success"),
#         "message": data.get("message", ""),
#         "data": data.get("data", None),
#         "code": data.get("code", 200),
#     }


# def api_response(data):
#     try:
#         return normalize(data)
#     except Exception as e:
#         frappe.log_error(f"Normalize Error: {e}", "Normalize Error")
#         return {
#             "status": "error",
#             "message": "Normalize failed",
#             "data": None,
#             "code": 500,
#         }


# # =============================================================================
# # RATE LIMIT
# # =============================================================================

# _RATE_LIMIT = {}
# MAX_REQUESTS = 20
# WINDOW_SECONDS = 3


# def rate_limit(user):
#     now_ts = time.time()
#     window = _RATE_LIMIT.get(user, [])
#     window = [ts for ts in window if now_ts - ts < WINDOW_SECONDS]

#     if len(window) >= MAX_REQUESTS:
#         raise APIError("Too many requests. Slow down.", 429)

#     window.append(now_ts)
#     _RATE_LIMIT[user] = window


# # =============================================================================
# # API KEYS GENERATOR
# # =============================================================================

# def generate_user_api_credentials(user):
#     """
#     Creates and stores API Key + API Secret for a given User.
#     Secret is encrypted before saving.
#     """
#     api_key = secrets.token_hex(8)
#     api_secret = secrets.token_hex(16)

#     # Store encrypted secret (Frappe standard)
#     set_encrypted_password("User", user, api_secret, fieldname="api_secret")

#     frappe.db.set_value("User", user, "api_key", api_key)
#     frappe.db.commit()

#     return api_key, api_secret



import frappe
import time
import secrets

from frappe.exceptions import AuthenticationError
from frappe.exceptions import PermissionError as FrappePermissionError
from frappe.utils.password import set_encrypted_password

DEBUG = True


def _log(tag, data=None):
    if DEBUG:
        frappe.logger().info(f"[{tag}] {data}")


def _error(tag, data=None):
    frappe.logger().error(f"[ERROR:{tag}] {data}")


class APIError(Exception):
    def __init__(self, message, code=400):
        self.message = message
        self.code = code
        super().__init__(message)


def resp_error(msg, code=400):
    try:
        frappe.local.response["http_status_code"] = int(code)
    except Exception:
        pass

    return {
        "status": "error",
        "message": str(msg),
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


def handle_api_error(e):
    if isinstance(e, APIError):
        return resp_error(e.message, e.code)

    if isinstance(e, AuthenticationError):
        return resp_error("Unauthorized", 401)

    if isinstance(e, FrappePermissionError):
        return resp_error("Forbidden", 403)

    _error("Unhandled Exception", frappe.get_traceback())
    return resp_error("Internal server error", 500)


def normalize(data):
    if not isinstance(data, dict):
        return {
            "status": "error",
            "message": "Invalid response format",
            "data": None,
            "code": 500,
        }

    if "message" in data and isinstance(data["message"], dict):
        inner = data["message"]
        return {
            "status": inner.get("status", "success"),
            "message": inner.get("message", ""),
            "data": inner.get("data", None),
            "code": inner.get("code", 200),
        }

    return {
        "status": data.get("status", "success"),
        "message": data.get("message", ""),
        "data": data.get("data", None),
        "code": data.get("code", 200),
    }


def api_response(data):
    try:
        return normalize(data)
    except Exception as e:
        frappe.log_error(f"Normalize Error: {e}", "Normalize Error")
        return {
            "status": "error",
            "message": "Normalize failed",
            "data": None,
            "code": 500,
        }


# =============================================================================
# RATE LIMIT
# =============================================================================

_RATE_LIMIT = {}
MAX_REQUESTS = 20
WINDOW_SECONDS = 3


def rate_limit(user):
    now_ts = time.time()
    window = _RATE_LIMIT.get(user, [])
    window = [ts for ts in window if now_ts - ts < WINDOW_SECONDS]

    if len(window) >= MAX_REQUESTS:
        raise APIError("Too many requests. Slow down.", 429)

    window.append(now_ts)
    _RATE_LIMIT[user] = window


# =============================================================================
# API KEYS GENERATOR
# =============================================================================

