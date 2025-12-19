import frappe
from frappe.utils import nowdate, now

from .utils import resp_error, resp_success
from .auth_utils import require_api_key


# ------------------------------------------------------------------
# Internal helpers (SAFE)
# ------------------------------------------------------------------

def _set_if_field(doc, fieldname: str, value):
    """Set value only if the DocType has this field (prevents crashes)."""
    try:
        if doc.meta and doc.meta.has_field(fieldname):
            doc.set(fieldname, value)
            return True
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), f"Error setting field {fieldname}")
    return False


def _get_required_amount(zr) -> float:
    """Return zakat amount as float (safe)."""
    try:
        return float(zr.zakat_amount or 0)
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Error parsing zakat_amount")
        return 0.0


# ------------------------------------------------------------------
# Pay Zakat Record (FULL PAYMENT ONLY)
# ------------------------------------------------------------------

@frappe.whitelist()
@require_api_key
def pay_zakat_record(
    zakat_record_id=None,
    payment_method="manual",
    reference=None,
    **kwargs
):
    """
    Pay Zakat Record in FULL only.
    Partial payments are NOT allowed (Sharia-compliant).
    """

    try:
        # ---------------------------------------------
        # Authenticated user
        # ---------------------------------------------
        user = getattr(frappe.local, "request_user", None)
        if not user:
            return resp_error("Unauthorized", 401)

        # ---------------------------------------------
        # Validate input
        # ---------------------------------------------
        if not zakat_record_id:
            return resp_error("zakat_record_id is required", 422)

        # ---------------------------------------------
        # Load Zakat Record
        # ---------------------------------------------
        try:
            zakat = frappe.get_doc("Zakat Record", zakat_record_id)
        except frappe.DoesNotExistError:
            return resp_error("Zakat Record not found", 404)

        # ---------------------------------------------
        # Ownership check
        # ---------------------------------------------
        if zakat.user != user:
            return resp_error("You are not allowed to pay this Zakat Record", 403)

        # ---------------------------------------------
        # Status & amount checks
        # ---------------------------------------------
        if zakat.status == "Paid":
            return resp_error("Zakat already paid", 422)

        if zakat.zakat_amount <= 0:
            return resp_error(
                "No Zakat due for this record (zakat_amount is 0). Payment is not allowed.",
                422
            )

        # ---------------------------------------------
        # Generate Transaction ID (MANDATORY)
        # ---------------------------------------------
        transaction_id = f"TXN-{frappe.generate_hash(length=12).upper()}"

        # ---------------------------------------------
        # Create Payment Transaction (FULL AMOUNT)
        # ---------------------------------------------
        payment = frappe.get_doc({
            "doctype": "Payment Transaction",
            "transaction_id": transaction_id,   # ✅ هذا هو المفتاح
            "user": user,
            "zakat_record": zakat.name,
            "amount": zakat.zakat_amount,
            "payment_method": payment_method,
            "reference": reference,
            "payment_date": now(),
            "status": "Success",
            "created_at": now(),
            
        })
        payment.insert(ignore_permissions=True)

        # ---------------------------------------------
        # Update Zakat Record (FINAL)
        # ---------------------------------------------
        zakat.amount_paid = zakat.zakat_amount
        zakat.outstanding_amount = 0
        zakat.status = "Paid"
        zakat.save(ignore_permissions=True)

        frappe.db.commit()

        # ---------------------------------------------
        # Response
        # ---------------------------------------------
        return resp_success({
            "zakat_record_id": zakat.name,
            "payment_transaction_id": payment.name,
            "transaction_id": transaction_id,
            "paid_amount": zakat.zakat_amount,
            "status": "Paid",
        }, "Zakat paid successfully")

    except Exception:
        frappe.log_error(
            frappe.get_traceback(),
            "Zakat Full Payment Error"
        )
        return resp_error("Internal server error", 500)
