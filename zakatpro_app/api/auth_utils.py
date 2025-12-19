import frappe
# avoid direct import from frappe.auth to satisfy static analyzers; use attribute access at runtime


def require_api_key(fn):
    """
    Custom decorator for validating API Key + API Secret.
    Expected header:
        Authorization: token api_key:api_secret
    """
    def wrapper(*args, **kwargs):

        auth_header = frappe.get_request_header("Authorization")

        if not auth_header:
            frappe.throw("Missing Authorization header", frappe.AuthenticationError)

        # Expected: "token key:secret"
        try:
            scheme, token_string = auth_header.split(" ", 1)
        except ValueError:
            frappe.throw("Invalid Authorization header format", frappe.AuthenticationError)

        if scheme.lower() != "token":
            frappe.throw("Authorization must use: token <api_key>:<api_secret>", frappe.AuthenticationError)

        # Extract KEY + SECRET
        try:
            api_key, api_secret = token_string.split(":", 1)
        except ValueError:
            frappe.throw("Authorization must include key:secret", frappe.AuthenticationError)

        # Validate using Frappe native validator
        frappe.auth.validate_api_key_secret(api_key, api_secret)

        # Set request user for business logic
        frappe.local.request_user = frappe.db.get_value("User", {"api_key": api_key})

        return fn(*args, **kwargs)

    return wrapper
