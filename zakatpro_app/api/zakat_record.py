import frappe
from .utils import resp_error, resp_success
from .auth_utils import require_api_key


@frappe.whitelist()
@require_api_key
def create_zakat_record(
    calculation_snapshot=None,
    zakat_type=None,
    price_source=None,
    nisab=None,
    zakat_amount=None,
    currency=None,
    notes=None,
    **kwargs
):
    """
    Create a Zakat Record based on an existing Calculation Snapshot
    - Secure
    - Accounting-safe
    - Currency-aware
    """

    try:
        # -------------------------------------------------
        # Authenticated user
        # -------------------------------------------------
        user = getattr(frappe.local, "request_user", None)
        if not user:
            return resp_error("Unauthorized", 401)

        # -------------------------------------------------
        # Validation
        # -------------------------------------------------
        if not calculation_snapshot:
            return resp_error("calculation_snapshot is required", 422)

        if zakat_amount is None:
            return resp_error("zakat_amount is required", 422)

        if not frappe.db.exists("Calculation Snapshot", calculation_snapshot):
            return resp_error("Invalid calculation_snapshot", 404)

        # -------------------------------------------------
        # Safe optional links
        # -------------------------------------------------
        if zakat_type and not frappe.db.exists("Zakat Type", zakat_type):
            zakat_type = None

        if price_source and not frappe.db.exists("Price Source", price_source):
            price_source = None

        # -------------------------------------------------
        # Currency handling (IMPORTANT)
        # -------------------------------------------------
        if currency:
            if not frappe.db.exists("Currency", currency):
                return resp_error("Invalid currency", 422)
        else:
            # عملة افتراضية من النظام
            currency = frappe.db.get_single_value(
                "Global Defaults", "default_currency"
            )

        # -------------------------------------------------
        # Normalize values
        # -------------------------------------------------
        nisab = float(nisab or 0)
        zakat_amount = float(zakat_amount)

        order_number = f"ZAKAT-{frappe.generate_hash(length=10).upper()}"

        # -------------------------------------------------
        # Create Zakat Record
        # -------------------------------------------------
        record = frappe.get_doc({
            "doctype": "Zakat Record",
            "user": user,
            "calculation_snapshot": calculation_snapshot,
            "zakat_type": zakat_type,
            "price_source": price_source,
            "currency": currency,
            "nisab": nisab,
            "zakat_amount": zakat_amount,
            "amount_paid": 0,
            # ❌ لا outstanding_amount هنا
            "calculation_method": "api",
            "notes": notes,
            "status": "Open",
            "order_number": order_number,
        })

        record.insert(ignore_permissions=True)
        frappe.db.commit()

        # -------------------------------------------------
        # Response
        # -------------------------------------------------
        return resp_success(
            {
                "zakat_record_id": record.name,
                "order_number": order_number,
                "status": record.status,
                "currency": record.currency,
                "zakat_amount": record.zakat_amount,
                "outstanding_amount": record.outstanding_amount,
            },
            "Zakat record created successfully",
        )

    except Exception:
        frappe.log_error(frappe.get_traceback(), "Create Zakat Record Error")
        return resp_error("Internal server error", 500)
