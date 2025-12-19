import frappe
from frappe.utils import get_request_site_address


def prevent_manual_change(doc, method):
    """
    Block and log any direct modification attempt of nisab_value.
    All changes must go through official API.
    """

    # Allow creation
    if doc.is_new():
        return

    old = doc.get_doc_before_save()
    if not old:
        return

    # Detect tampering
    if old.nisab_value != doc.nisab_value:
        _log_tamper_attempt(
            zakat_type=doc.name,
            old_value=old.nisab_value,
            new_value=doc.nisab_value
        )

        raise frappe.PermissionError(
            "Direct modification of Nisab is not allowed. Use official API."
        )


def _log_tamper_attempt(zakat_type, old_value, new_value):
    """
    Log tampering attempt in Error Log for audit & security review.
    """

    user = frappe.session.user
    ip = frappe.local.request_ip or "unknown"

    message = (
        f"TAMPER ATTEMPT DETECTED\n"
        f"DocType: Zakat Type\n"
        f"Zakat Type: {zakat_type}\n"
        f"User: {user}\n"
        f"IP: {ip}\n"
        f"Old Value: {old_value}\n"
        f"New Value: {new_value}"
    )

    frappe.log_error(
        title="Zakat Nisab Tamper Attempt",
        message=message
    )
