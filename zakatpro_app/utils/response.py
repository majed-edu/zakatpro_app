import frappe


def resp_success(data=None, message="OK"):
    """
    Unified success response
    """
    return {
        "success": True,
        "message": message,
        "data": data or {}
    }


def resp_error(message, status_code=400):
    """
    Unified error response with HTTP status code
    """
    frappe.local.response["http_status_code"] = status_code
    return {
        "success": False,
        "message": message
    }
