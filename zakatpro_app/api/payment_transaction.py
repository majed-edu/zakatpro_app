



# zakatpro_app/api/payment_transaction.py

# import frappe
# from frappe.utils import flt

# from .utils import resp_error, resp_success
# from .auth_utils import require_api_key

# # unified flow
# from .payment import payment_create, payment_confirm


# def _safe_float(v, default=0.0) -> float:
#     try:
#         return float(v or 0)
#     except Exception:
#         return float(default)


# @frappe.whitelist()
# @require_api_key
# def pay_zakat_record(
#     zakat_record_id=None,
#     payment_method="stripe",
#     reference=None,
#     **kwargs
# ):
#     """
#     ✅ Legacy endpoint (kept to avoid breaking imports)
#     يدفع Zakat Record موجود (لا ينشئ Zakat Record جديد)
#     ويستخدم نفس flow: payment_create -> payment_confirm

#     Parameters:
#       - zakat_record_id: required
#       - payment_method: "manual" / "stripe" ... (حسب نظامك)
#       - reference: optional transaction ref
#     """

#     try:
#         user = getattr(frappe.local, "request_user", None)
#         if not user:
#             return resp_error("Unauthorized", 401)

#         if not zakat_record_id:
#             return resp_error("zakat_record_id is required", 422)

#         if not frappe.db.exists("Zakat Record", zakat_record_id):
#             return resp_error("Zakat Record not found", 404)

#         zakat = frappe.get_doc("Zakat Record", zakat_record_id)

#         if getattr(zakat, "user", None) != user:
#             return resp_error("You are not allowed to pay this Zakat Record", 403)

#         if (getattr(zakat, "status", "") or "").lower() == "paid":
#             return resp_success(
#                 {"zakat_record_id": zakat.name, "status": "Paid"},
#                 "Already paid"
#             )

#         # amount to pay
#         amount = _safe_float(getattr(zakat, "outstanding_amount", None), None)
#         if amount is None:
#             amount = _safe_float(getattr(zakat, "zakat_amount", 0), 0.0)

#         if amount <= 0:
#             return resp_error("No outstanding amount to pay", 422)

#         currency = getattr(zakat, "currency", None) or "YER"
#         snapshot_id = getattr(zakat, "calculation_snapshot", None)
#         title = f"Zakat Payment ({zakat.name})"

#         # Create Payment (unified)
#         create_res = payment_create(
#             cart_id=None,
#             method=payment_method,
#             amount=flt(amount),
#             currency=currency,
#             item_title=title,
#             zakat_type=getattr(zakat, "zakat_type", None),
#             calculation_snapshot=snapshot_id,
#             idempotency_key=f"{user}:zakat_record:{zakat.name}",
#             metadata={"zakat_record_id": zakat.name, "reference": reference},
#         )

#         data = (create_res or {}).get("data") if isinstance(create_res, dict) else None
#         if not data:
#             return create_res

#         payment_id = data.get("payment_id")
#         cart_id = data.get("cart_id")

#         txn_id = (
#             reference
#             or data.get("transaction_id")
#             or f"MANUAL-{frappe.generate_hash(length=10).upper()}"
#         )

#         # Confirm Payment success
#         return payment_confirm(
#             payment_id=payment_id,
#             status="Success",
#             transaction_id=txn_id,
#             cart_id=cart_id
#         )

#     except Exception:
#         frappe.db.rollback()
#         frappe.log_error(frappe.get_traceback(), "pay_zakat_record error")
#         return resp_error("Internal server error", 500)


# zakatpro_app/api/payment_transaction.py
# -----------------------------------------------------------------------------
# Legacy endpoint: pay an existing Zakat Record (without breaking old imports)
#
# Goals (hardened + consistent with your unified flow):
# - POST only
# - API-key required (user from frappe.local.request_user)
# - Strict input validation + ownership checks
# - Rate limiting (user + IP)
# - No “unknown parameter” acceptance (reduces attack surface)
# - FIX: do NOT pass unsupported params to payment_create
#        (your hardened payment_create only accepts: cart_id, method, idempotency_key, metadata)
#
# Implementation approach:
# - Create a temporary Cart + Cart Item representing the outstanding amount of the Zakat Record
# - Use unified payment_create(cart_id=..., method=..., idempotency_key=..., metadata=...)
# - If method is:
#     - "manual" or "simulated": immediately confirm Success (legacy behavior)
#     - "stripe": initiate Stripe Checkout via stripe_integration.initiate_stripe_payment
#                (and DO NOT auto-confirm; Stripe callback will finalize)
# -----------------------------------------------------------------------------

import frappe
from frappe.utils import flt, now_datetime

from .utils import resp_error, resp_success, APIError
from .auth_utils import require_api_key

# Unified flow helpers + endpoints
from .payment import (
    payment_create,
    payment_confirm,
    _enforce_http_method,
    _get_client_ip,
    _rate_limit,
    _validate_docname,
    _clean_str,
    _reject_unknown_params,
    _doctype_exists,
    _has_field,
    _db_set,
    _as_validation_error,
)

# Stripe initiation (optional path)
from .stripe_integration import initiate_stripe_payment


# -----------------------------------------------------------------------------
# Local constants (keep consistent with your unified module)
# -----------------------------------------------------------------------------
_ALLOWED_PAYMENT_METHODS_LEGACY = {"manual", "simulated", "stripe"}  # expand explicitly if needed

# Rate limit (simple, adjustable)
_RATE_LIMIT_WINDOW_SEC = 30
_RATE_LIMIT_MAX_CALLS_PAY_ZR = 20


# -----------------------------------------------------------------------------
# Helpers
# -----------------------------------------------------------------------------
def _safe_float(v, default=None) -> float | None:
    """
    Convert to float safely.
    - If conversion fails, returns default.
    - If default is None and conversion fails, returns None.
    """
    try:
        return float(v)
    except Exception:
        return None if default is None else float(default)


def _create_temp_cart_for_zakat_record(*, user: str, zakat_doc, amount: float) -> str:
    """
    Creates an Open Cart + one Cart Item representing this Zakat Record payment.
    Returns cart_id.

    Why?
    - Your hardened payment_create expects a cart_id and uses _validate_cart(cart)
    - Your unified finalize path (_finalize_success_payment) expects a cart with items
    """

    if not _doctype_exists("Cart"):
        raise APIError("Cart DocType is not installed/configured", 500)

    # Cart Item can be a child table doctype; we still create tabCart Item row via frappe.new_doc("Cart Item")
    if not _doctype_exists("Cart Item"):
        raise APIError("Cart Item DocType is not installed/configured", 500)

    # Create Cart
    cart = frappe.new_doc("Cart")
    if _has_field("Cart", "user"):
        cart.user = user
    if _has_field("Cart", "status"):
        cart.status = "Open"
    if _has_field("Cart", "currency"):
        cart.currency = getattr(zakat_doc, "currency", None) or "YER"
    if _has_field("Cart", "created_at"):
        cart.created_at = now_datetime()
    if _has_field("Cart", "updated_at"):
        cart.updated_at = now_datetime()

    cart.insert(ignore_permissions=True)

    # Create Cart Item (as child row)
    item = frappe.new_doc("Cart Item")

    # Parent linkage (standard child table linkage in Frappe)
    if _has_field("Cart Item", "parent"):
        item.parent = cart.name
    if _has_field("Cart Item", "parenttype"):
        item.parenttype = "Cart"
    if _has_field("Cart Item", "parentfield"):
        # common childtable fieldname; adjust if your Cart uses different parentfield name
        item.parentfield = "items"

    # Core amount fields
    if _has_field("Cart Item", "amount"):
        item.amount = flt(amount)
    if _has_field("Cart Item", "outstanding_amount"):
        item.outstanding_amount = flt(amount)
    if _has_field("Cart Item", "amount_paid"):
        item.amount_paid = 0

    # Descriptive fields (best-effort)
    title = f"Zakat Payment ({zakat_doc.name})"
    if _has_field("Cart Item", "item_title"):
        item.item_title = title
    if _has_field("Cart Item", "description"):
        item.description = title

    # Zakat-specific linkage for downstream finalize/audit (best-effort)
    if _has_field("Cart Item", "zakat_type"):
        item.zakat_type = getattr(zakat_doc, "zakat_type", None)
    if _has_field("Cart Item", "calculation_snapshot"):
        item.calculation_snapshot = getattr(zakat_doc, "calculation_snapshot", None)
    if _has_field("Cart Item", "currency"):
        item.currency = getattr(zakat_doc, "currency", None) or "YER"

    # Direct link to zakat record if your schema supports it
    if _has_field("Cart Item", "zakat_record"):
        item.zakat_record = zakat_doc.name

    if _has_field("Cart Item", "created_at"):
        item.created_at = now_datetime()

    item.insert(ignore_permissions=True)

    return cart.name


# -----------------------------------------------------------------------------
# API endpoint
# -----------------------------------------------------------------------------
@frappe.whitelist(methods=["POST"])
@require_api_key
def pay_zakat_record(
    zakat_record_id=None,
    payment_method="stripe",
    reference=None,
    idempotency_key=None,
    **kwargs
):
    """
    ✅ Legacy endpoint (kept to avoid breaking imports)
    يدفع Zakat Record موجود (لا ينشئ Zakat Record جديد مباشرة)
    لكنه ينشئ Cart مؤقتة + Cart Item واحدة، ثم يستخدم نفس التدفق الموحد.

    Supported methods:
      - manual / simulated:
          creates Payment Pending then confirms Success immediately (legacy behavior).
      - stripe:
          initiates Stripe Checkout and returns payment_url (do NOT auto-confirm).
          Stripe callback will finalize and generate Receipt PDF strictly.

    Security:
      - POST only
      - rate limit by user+ip
      - strict input validation
      - reject unknown params
    """
    try:
        # Defense-in-depth: enforce runtime method too
        _enforce_http_method({"POST"})

        # API user set by require_api_key
        user = getattr(frappe.local, "request_user", None)
        if not user or user == "Guest":
            return resp_error("Unauthorized", 401)

        # Rate limit (public-ish API endpoint)
        ip = _get_client_ip()
        _rate_limit(f"pay_zr:{user}:{ip}", _RATE_LIMIT_MAX_CALLS_PAY_ZR, _RATE_LIMIT_WINDOW_SEC)

        # Reject unknown parameters (reduce attack surface)
        allowed_params = {"zakat_record_id", "payment_method", "reference", "idempotency_key"}
        if kwargs:
            _reject_unknown_params(allowed_params, {**kwargs})

        # Validate zakat_record_id (docname-safe)
        zr_id = _validate_docname(zakat_record_id, "zakat_record_id")

        if not frappe.db.exists("Zakat Record", zr_id):
            return resp_error("Zakat Record not found", 404)

        zakat = frappe.get_doc("Zakat Record", zr_id)

        # Ownership check
        if getattr(zakat, "user", None) != user:
            return resp_error("You are not allowed to pay this Zakat Record", 403)

        # Already paid?
        if (getattr(zakat, "status", "") or "").strip().lower() == "paid":
            return resp_success({"zakat_record_id": zakat.name, "status": "Paid"}, "Already paid")

        # Determine amount to pay: prefer outstanding_amount, fallback to zakat_amount
        amount = _safe_float(getattr(zakat, "outstanding_amount", None), default=None)
        if amount is None:
            amount = _safe_float(getattr(zakat, "zakat_amount", 0), default=0.0)

        if amount is None or float(amount) <= 0:
            return resp_error("No outstanding amount to pay", 422)

        amount = float(amount)

        # Validate payment_method
        pm = _clean_str(payment_method, max_len=32)
        if not pm:
            pm = "stripe"
        if pm not in _ALLOWED_PAYMENT_METHODS_LEGACY:
            return resp_error("Invalid payment method", 422)

        # Create a temporary cart representing this Zakat Record payment
        cart_id = _create_temp_cart_for_zakat_record(user=user, zakat_doc=zakat, amount=amount)

        # Build metadata for unified flow + auditing
        meta = {
            "zakat_record_id": zakat.name,
            "reference": (str(reference).strip()[:200] if reference else None),
            "cart_id": cart_id,
            "legacy_pay_zakat_record": True,
        }

        # Idempotency:
        # - prefer explicit idempotency_key
        # - else derive stable key from user+zakat_record
        idem = (str(idempotency_key or "").strip()[:200]) or f"{user}:zakat_record:{zakat.name}"

        # ---------------------------------------------------------------------
        # STRIPE PATH: create internal Payment + Stripe Checkout session URL
        # ---------------------------------------------------------------------
        if pm == "stripe":
            # Initiate Stripe session using the hardened stripe_integration module.
            # That module will:
            # - create Payment Pending
            # - create Stripe Checkout session
            # - store session_id and session_url in Payment metadata
            #
            # We pass cart_id explicitly and embed meta in order_metadata.
            stripe_res = initiate_stripe_payment(
                cart_id=cart_id,
                order_metadata=meta,
                idempotency_key=idem,
            )
            # stripe_res is already shaped as resp_success in hardened version;
            # but in case it's a raw dict, return it as-is.
            return stripe_res

        # ---------------------------------------------------------------------
        # MANUAL / SIMULATED PATH: unified payment_create then immediate confirm
        # ---------------------------------------------------------------------

        # Create Payment (Pending) using unified endpoint with supported params only
        create_res = payment_create(
            cart_id=cart_id,
            method=pm,
            idempotency_key=idem,
            metadata=meta,
        )

        data = (create_res or {}).get("data") if isinstance(create_res, dict) else None
        if not data:
            # propagate error/response as-is
            return create_res

        payment_id = data.get("payment_id")

        # Choose txn id for legacy/manual flow
        txn_id = (
            (str(reference).strip()[:200] if reference else None)
            or data.get("transaction_id")
            or f"MANUAL-{frappe.generate_hash(length=10).upper()}"
        )

        # Confirm Payment success immediately (legacy semantics)
        return payment_confirm(
            payment_id=payment_id,
            status="Success",
            transaction_id=txn_id,
            cart_id=cart_id,
        )

    except frappe.ThrottledError:
        frappe.db.rollback()
        return resp_error("Too many requests. Please retry later.", 429)

    except APIError as e:
        frappe.db.rollback()
        return resp_error(str(e), getattr(e, "status_code", 422))

    except Exception as e:
        frappe.db.rollback()
        if _as_validation_error(e):
            return resp_error(str(e), 422)
        frappe.log_error(frappe.get_traceback(), "pay_zakat_record error")
        return resp_error("Internal server error", 500)
