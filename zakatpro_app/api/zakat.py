import frappe
import json
from frappe.utils import now, today

from .utils import resp_error, resp_success
from .auth_utils import require_api_key


# ------------------------------------------------------------------
# Helpers (SAFE – NO BUSINESS LOGIC)
# ------------------------------------------------------------------
def get_default_currency():
    """
    Resolve system default currency.
    """
    return frappe.db.get_default("currency") or "YE"

def resolve_zakat_type(code: str):
    """
    Resolve Zakat Type by code only.
    شرعًا: لا اجتهاد، النوع يجب أن يكون معرفًا صراحة.
    """
    if not code:
        return None

    return frappe.db.get_value(
        "Zakat Type",
        {"code": code.strip().lower()},
        "name"
    )


def get_latest_gold_price():
    record = frappe.get_all(
        "Price Source",
        filters={"asset_type": "gold"},
        fields=["value", "currency"],
        order_by="effective_date desc",
        limit_page_length=1
    )

    if not record:
        return None, None

    try:
        price = float(record[0].get("value"))
        currency = record[0].get("currency") or get_default_currency()
        return (price if price > 0 else None), currency
    except (TypeError, ValueError):
        return None, None


# ------------------------------------------------------------------
# Zakat Calculator (SINGLE SOURCE OF TRUTH)
# ------------------------------------------------------------------

@frappe.whitelist()
@require_api_key
def calculate(type=None, payload=None, **kwargs):
    """
    Central Zakat Calculator.
    - الحساب الشرعي الوحيد في النظام
    - يمنع أي تلاعب لاحق
    """

    try:
        # -------------------------------------------------
        # Authenticated User (API Key)
        # -------------------------------------------------
        user = getattr(frappe.local, "request_user", None)
        if not user:
            return resp_error("Unauthorized", 401)

        # -------------------------------------------------
        # Parse payload safely
        # -------------------------------------------------
        if isinstance(payload, str):
            try:
                payload = json.loads(payload)
            except Exception:
                return resp_error("Invalid payload JSON", 422)

        payload = payload or {}
        ztype = (type or payload.get("type") or "").strip().lower()

        if not ztype:
            return resp_error("Zakat type is required", 422)

        # -------------------------------------------------
        # Resolve Zakat Type (MANDATORY)
        # -------------------------------------------------
        zakat_type_name = resolve_zakat_type(ztype)
        if not zakat_type_name:
            return resp_error(
                f"Zakat Type '{ztype}' is not configured in the system.",
                422
            )

        # -------------------------------------------------
        # Resolve GOLD price (MANDATORY)
        # -------------------------------------------------
        gold_price, currency = get_latest_gold_price()
        if gold_price is None:
            return resp_error(
                "Gold price source is missing. Zakat calculation is blocked.",
                422
            )

        # -------------------------------------------------
        # STRICT SHARIA CALCULATION
        # -------------------------------------------------
        inner = payload  # ✅ التصحيح النهائي (لا payload داخل payload)

        # ===== GOLD =====
        if ztype == "gold":
            try:
                weight = float(inner.get("weight", 0))
            except (TypeError, ValueError):
                return resp_error("Invalid gold weight", 422)

            if weight <= 0:
                return resp_error("Gold weight must be greater than zero", 422)

            total_value = weight * gold_price
            nisab = 85 * gold_price
            zakat_amount = (
                0 if total_value < nisab
                else round(total_value * 0.025, 2)
            )

        # ===== CASH =====
        elif ztype == "cash":
            try:
                amount = float(inner.get("amount", 0))
            except (TypeError, ValueError):
                return resp_error("Invalid cash amount", 422)

            if amount <= 0:
                return resp_error("Cash amount must be greater than zero", 422)

            nisab = 85 * gold_price  # ✔ فقط للمقارنة
            zakat_amount = (
                0 if amount < nisab
                else round(amount * 0.025, 2)
            )

        else:
            return resp_error(f"Unsupported zakat type: {ztype}", 422)

        # -------------------------------------------------
        # Create Calculation Snapshot (AUDIT – NO CHANGE)
        # -------------------------------------------------
        snapshot_payload = {
            "type": ztype,
            "payload": inner,
            "gold_price_used": gold_price,
            "nisab": nisab,
            "zakat_amount": zakat_amount,
            "currency": currency,
            
        }

        snapshot = frappe.get_doc({
            "doctype": "Calculation Snapshot",
            "user": user,
            "source": "api",
            "snapshot_data": json.dumps(snapshot_payload),
            "created_at": now(),
        })
        snapshot.insert(ignore_permissions=True)

        # -------------------------------------------------
        # Create Zakat Record (ACCOUNTING ONLY)
        # -------------------------------------------------
        zakat_record = frappe.get_doc({
            "doctype": "Zakat Record",
            "user": user,
            "calculation_snapshot": snapshot.name,
            "zakat_type": zakat_type_name,
            "nisab": nisab,
            "zakat_amount": zakat_amount,
            "currency": currency,
            "amount_paid": 0,
            "status": "Open",
            "notes": "Auto-generated via Zakat Calculator API",
            "valuation_date": today(),
            
            "order_number": f"ZAKAT-{frappe.generate_hash(length=10).upper()}",
        })
        zakat_record.insert(ignore_permissions=True)

        frappe.db.commit()

        # -------------------------------------------------
        # Response
        # -------------------------------------------------
        return resp_success({
            "snapshot_id": snapshot.name,
            "zakat_record_id": zakat_record.name,
            "order_number": zakat_record.order_number,
            "zakat_type": ztype,
            "nisab": nisab,
            "zakat_amount": zakat_amount,
            "currency": currency,
            "gold_price_used": gold_price,
            "status": zakat_record.status,
        })

    except Exception:
        # آخر خط دفاع — لا انهيار للنظام
        frappe.log_error(
            frappe.get_traceback(),
            "Zakat Calculator Fatal Error"
        )
        return resp_error("Internal server error", 500)
