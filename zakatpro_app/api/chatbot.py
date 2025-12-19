import frappe
from frappe.utils.data import now

from .utils import resp_error, resp_success


def _get_current_user():
    """
    Returns authenticated user set by require_api_key
    """
    return getattr(frappe.local, "request_user", None)


@frappe.whitelist()
def chatbot_log_save(user_message=None, bot_response=None):
    try:
        user = _get_current_user()
        if not user:
            return resp_error("Unauthorized", 401)

        if not user_message and not bot_response:
            return resp_error("user_message or bot_response required", 422)

        if frappe.db.exists("ChatbotLog", user):
            log = frappe.get_doc("ChatbotLog", user)
            if user_message:
                log.user_message = user_message
            if bot_response:
                log.bot_response = bot_response
            log.created_at = now()
            log.save(ignore_permissions=True)
        else:
            log = frappe.get_doc({
                "doctype": "ChatbotLog",
                "user": user,
                "user_message": user_message or "",
                "bot_response": bot_response or "",
                "created_at": now(),
            })
            log.insert(ignore_permissions=True)

        return resp_success({"log_id": log.name})

    except Exception:
        frappe.log_error(frappe.get_traceback(), "Chatbot Log Error")
        return resp_error("Internal server error", 500)


@frappe.whitelist()
def chatbot_log_get():
    try:
        user = _get_current_user()
        if not user:
            return resp_error("Unauthorized", 401)

        if not frappe.db.exists("ChatbotLog", user):
            return resp_success({"log": None})

        doc = frappe.get_doc("ChatbotLog", user)

        return resp_success({
            "log": {
                "user": doc.user,
                "user_message": doc.user_message,
                "bot_response": doc.bot_response,
                "created_at": doc.created_at,
            }
        })

    except Exception:
        frappe.log_error(frappe.get_traceback(), "Chatbot Log Fetch Error")
        return resp_error("Internal server error", 500)
