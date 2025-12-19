import frappe
from frappe.utils import now

from .utils import resp_error, resp_success
from .auth_utils import require_api_key


@frappe.whitelist()
@require_api_key
def update_zakat_nisab(zakat_type: str = None, new_value: float = None, **kwargs):
    """
    Official API to update Zakat Nisab value
    with full audit trail in ZakatNisabHistory.
    """

    try:
        # ---------------------------------------------------------
        # Validation
        # ---------------------------------------------------------
        if not zakat_type or new_value is None:
            return resp_error("Zakat type and new value are required", 422)

        try:
            new_value = float(new_value)
        except (TypeError, ValueError):
            return resp_error("Invalid new value", 422)

        if new_value <= 0:
            return resp_error("New value must be greater than zero", 422)

        # ---------------------------------------------------------
        # Permission check (API-level)
        # ---------------------------------------------------------
        if not frappe.has_permission("Zakat Type", "write"):
            return resp_error("Not permitted", 403)

        # ---------------------------------------------------------
        # Load Zakat Type
        # ---------------------------------------------------------
        zakat_doc = frappe.get_doc("Zakat Type", zakat_type)

        old_value = zakat_doc.nisab_value

        if old_value == new_value:
            return resp_error("New value must be different from old value", 400)

        # ---------------------------------------------------------
        # Create audit history (FIRST)
        # ---------------------------------------------------------
        history = frappe.get_doc({
            "doctype": "ZakatNisabHistory",
            "zakat_type": zakat_type,
            "old_value": old_value,
            "new_value": new_value,
            "changed_by": frappe.session.user,
            "changed_at": now()
        })
        history.insert(ignore_permissions=True)

        # ---------------------------------------------------------
        # Update actual Nisab value
        # ---------------------------------------------------------
        zakat_doc.nisab_value = new_value
        zakat_doc.save(ignore_permissions=True)

        frappe.db.commit()

        return resp_success({
            "zakat_type": zakat_type,
            "old_value": old_value,
            "new_value": new_value,
            "changed_at": history.changed_at
        })

    except frappe.DoesNotExistError:
        return resp_error("Zakat type not found", 404)

    except Exception:
        frappe.log_error(frappe.get_traceback(), "Update Zakat Nisab Error")
        return resp_error("Internal server error", 500)
