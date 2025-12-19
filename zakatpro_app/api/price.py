import frappe
from .utils import resp_error, resp_success
from .auth_utils import require_api_key


@frappe.whitelist()
@require_api_key
def price_source_latest(asset_type="gold", **kwargs):
    try:
        record = frappe.get_all(
            "Price Source",
            filters={"asset_type": asset_type},
            fields=["value", "currency", "provider", "effective_date"],
            order_by="effective_date desc",
            limit_page_length=1
        )

        if not record:
            return resp_error("No price source found", 404)

        r = record[0]

        try:
            price_value = float(r.get("value") or 0)
        except (TypeError, ValueError):
            price_value = 0.0

        return resp_success({
            "asset_type": asset_type,
            "price": price_value,
            "currency": r.get("currency"),
            "provider": r.get("provider"),
            "effective_date": r.get("effective_date"),
        })

    except Exception:
        frappe.log_error(frappe.get_traceback(), "Price Source Error")
        return resp_error("Internal server error", 500)
