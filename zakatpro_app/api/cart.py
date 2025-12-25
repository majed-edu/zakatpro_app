# import frappe
# from frappe.utils import now

# from .utils import resp_error, resp_success, APIError
# from .auth_utils import require_api_key


# # -------------------------------------------------------------------
# # Helpers
# # -------------------------------------------------------------------

# def _get_current_user():
#     """Authenticated user set by require_api_key."""
#     return getattr(frappe.local, "request_user", None)


# def _has_field(doctype: str, fieldname: str) -> bool:
#     try:
#         return frappe.get_meta(doctype).has_field(fieldname)
#     except Exception:
#         return False


# def _ensure_currency(currency_code: str) -> str:
#     """
#     Cart.currency and Cart Item.currency are Link -> Currency.
#     Validate existence; fallback to YER (do not hard-fail).
#     """
#     code = str(currency_code or "").strip() or "YER"
#     if frappe.db.exists("Currency", code):
#         return code
#     return "YER"


# def _validate_amount(amount) -> float:
#     try:
#         amt = float(amount)
#     except Exception:
#         raise APIError("amount must be a valid number", 422)

#     if amt <= 0:
#         raise APIError("amount must be greater than 0", 422)

#     return amt


# def _validate_snapshot_id(snapshot_id: str | None) -> str | None:
#     """
#     Best practice:
#     - snapshot_id is optional
#     - if provided, must exist
#     - otherwise return a clear 422 message (no Frappe link exception)
#     """
#     if not snapshot_id:
#         return None

#     sid = str(snapshot_id).strip()
#     if not sid:
#         return None

#     if not frappe.db.exists("Calculation Snapshot", sid):
#         raise APIError(f"Invalid snapshot_id: Calculation Snapshot not found: {sid}", 422)

#     return sid


# def _get_open_cart_id(user: str):
#     return frappe.db.get_value("Cart", {"user": user, "status": "Open"}, "name")


# def _recalculate_cart_total(cart) -> float:
#     """
#     Recalculate total_amount from items.
#     """
#     total = 0.0
#     for it in (cart.items or []):
#         try:
#             total += float(it.amount or 0)
#         except Exception:
#             raise APIError("Invalid item amount", 422)

#     cart.total_amount = total
#     if _has_field("Cart", "updated_at"):
#         cart.updated_at = now()
#     return total


# # -------------------------------------------------------------------
# # Compatibility function required by payment.py
# # -------------------------------------------------------------------

# def _validate_cart(cart):
#     """
#     Required by payment.py (Import compatibility):
#       from .cart import _validate_cart

#     Validates cart before checkout/payment.
#     Returns total amount if valid.
#     """
#     if not cart:
#         raise APIError("Cart not found", 404)

#     if getattr(cart, "status", None) != "Open":
#         raise APIError("Cart not open", 422)

#     if not getattr(cart, "items", None):
#         raise APIError("Cart is empty", 422)

#     total = 0.0
#     for it in cart.items:
#         amt = float(getattr(it, "amount", 0) or 0)
#         if amt <= 0:
#             raise APIError("Invalid item amount", 422)
#         total += amt

#     return total


# # -------------------------------------------------------------------
# # API Methods
# # -------------------------------------------------------------------

# @frappe.whitelist()
# @require_api_key
# def cart_create(title=None, amount=None, snapshot_id=None, currency="YER", **kwargs):
#     """
#     Create (or reuse) an OPEN cart for the authenticated user, then add one item.

#     Best practice changes:
#     - Validate inputs (including snapshot_id existence) BEFORE creating a new cart.
#     - Reuse existing open cart if present.
#     - Append child row properly via cart.append("items", {...}).
#     - Recalculate totals server-side.
#     """

#     try:
#         user = _get_current_user()
#         if not user or user == "Guest":
#             return resp_error("Unauthorized: missing or invalid API credentials", 401)

#         if not title or not str(title).strip():
#             return resp_error("title is required", 422)

#         amt = _validate_amount(amount)
#         sid = _validate_snapshot_id(snapshot_id)  # raises APIError if invalid
#         curr = _ensure_currency(currency)

#         # Reuse existing open cart if exists
#         cart_id = _get_open_cart_id(user)
#         if cart_id:
#             cart = frappe.get_doc("Cart", cart_id)
#             if cart.status != "Open":
#                 return resp_error("Cart not open", 422)
#         else:
#             # Create cart only AFTER validation success (prevents empty carts)
#             cart_payload = {
#                 "doctype": "Cart",
#                 "user": user,
#                 "status": "Open",
#                 "currency": curr,
#             }
#             if _has_field("Cart", "created_at"):
#                 cart_payload["created_at"] = now()
#             if _has_field("Cart", "updated_at"):
#                 cart_payload["updated_at"] = now()

#             cart = frappe.get_doc(cart_payload)
#             cart.insert(ignore_permissions=True)

#         # Append item row (child table)
#         row_data = {
#             "item_title": str(title).strip(),
#             "amount": amt,
#             "amount_paid": 0,
#             "outstanding_amount": amt,
#             "currency": curr,
#             "saved_as_zakat": 0,
#             "zakat_record": None,
#             "input_details": None,
#             "base_amount": amt,
#             "calculated_amount": amt,
#         }

#         if sid:
#             row_data["calculation_snapshot"] = sid

#         if _has_field("Cart Item", "created_at"):
#             row_data["created_at"] = now()

#         row = cart.append("items", row_data)

#         # totals + save
#         total = _recalculate_cart_total(cart)
#         cart.save(ignore_permissions=True)
#         frappe.db.commit()

#         return resp_success(
#             {
#                 "cart_id": cart.name,
#                 "item_id": row.name,
#                 "total_amount": total,
#                 "currency": cart.currency,
#                 "status": cart.status,
#             },
#             "Cart updated successfully",
#         )

#     except APIError as e:
#         return resp_error(str(e), getattr(e, "status_code", 422))
#     except frappe.ValidationError as e:
#         # Any Frappe validation (should be rare due to our pre-validation)
#         return resp_error(str(e), 422)
#     except Exception:
#         err = frappe.log_error(frappe.get_traceback(), "Cart Create Error")
#         ref = getattr(err, "name", None) or str(err)
#         return resp_error(f"Internal server error. Error ID: {ref}", 500)


# @frappe.whitelist()
# @require_api_key
# def cart_current(**kwargs):
#     """Return the current OPEN cart for the authenticated user."""

#     try:
#         user = _get_current_user()
#         if not user or user == "Guest":
#             return resp_error("Unauthorized: missing or invalid API credentials", 401)

#         cart_id = _get_open_cart_id(user)
#         if not cart_id:
#             return resp_success({"cart": None}, "No open cart")

#         cart = frappe.get_doc("Cart", cart_id)

#         items = []
#         for it in (cart.items or []):
#             items.append({
#                 "id": it.name,
#                 "title": it.item_title,
#                 "amount": float(it.amount or 0),
#                 "amount_paid": float(it.amount_paid or 0),
#                 "outstanding_amount": float(it.outstanding_amount or 0),
#                 "snapshot_id": it.calculation_snapshot,
#                 "currency": it.currency,
#                 "zakat_record": getattr(it, "zakat_record", None),
#                 "saved_as_zakat": int(getattr(it, "saved_as_zakat", 0) or 0),
#                 "created_at": getattr(it, "created_at", None),
#             })

#         return resp_success(
#             {
#                 "cart": {
#                     "id": cart.name,
#                     "status": cart.status,
#                     "total_amount": float(cart.total_amount or 0),
#                     "currency": cart.currency,
#                     "created_at": getattr(cart, "created_at", None),
#                     "updated_at": getattr(cart, "updated_at", None),
#                     "items": items,
#                 }
#             },
#             "Cart loaded successfully",
#         )

#     except Exception:
#         err = frappe.log_error(frappe.get_traceback(), "Cart Current Error")
#         ref = getattr(err, "name", None) or str(err)
#         return resp_error(f"Internal server error. Error ID: {ref}", 500)
    
# @frappe.whitelist()
# @require_api_key
# def remove_cart_item(**kwargs):
#     """Remove an item from the cart for the authenticated user."""

#     try:
#         # Getting the current authenticated user
#         user = _get_current_user()
#         if not user or user == "Guest":
#             return resp_error("Unauthorized: missing or invalid API credentials", 401)

#         # Fetch the item_id from the query string (URL parameter)
#         item_id = frappe.form_dict.get("item_id")

#         if not item_id:
#             return resp_error("item_id is required", 422)

#         # Fetch the cart item based on the item_id
#         cart_item = frappe.get_doc("Cart Item", item_id)

#         if not cart_item:
#             return resp_error(f"Cart item {item_id} not found", 404)

#         # Fetch the cart the item belongs to
#         cart = frappe.get_doc("Cart", cart_item.parent)

#         # Ensure the cart is open before proceeding
#         if cart.status != "Open":
#             return resp_error("Cannot modify a closed cart", 422)

#         # Remove the item from the cart
#         cart.items = [item for item in cart.items if item.name != item_id]

#         # Recalculate the total amount after removing the item
#         total_amount = _recalculate_cart_total(cart)

#         # Save the updated cart document
#         cart.save(ignore_permissions=True)
#         frappe.db.commit()

#         return resp_success({
#             "cart_id": cart.name,
#             "total_amount": total_amount,
#             "currency": cart.currency,
#             "status": cart.status
#         }, "Cart item removed successfully")

#     except APIError as e:
#         return resp_error(str(e), getattr(e, "status_code", 422))
#     except frappe.ValidationError as e:
#         return resp_error(str(e), 422)
#     except Exception:
#         err = frappe.log_error(frappe.get_traceback(), "Cart Item Removal Error")
#         ref = getattr(err, "name", None) or str(err)
#         return resp_error(f"Internal server error. Error ID: {ref}", 500)




# كود محمد 



import frappe
from frappe.utils import now

from .utils import resp_error, resp_success, APIError
from .auth_utils import require_api_key


# -------------------------------------------------------------------
# Helpers
# -------------------------------------------------------------------

def _get_current_user():
    """Authenticated user set by require_api_key."""
    return getattr(frappe.local, "request_user", None)


def _has_field(doctype: str, fieldname: str) -> bool:
    try:
        return frappe.get_meta(doctype).has_field(fieldname)
    except Exception:
        return False


def _ensure_currency(currency_code: str) -> str:
    """
    Cart.currency and Cart Item.currency are Link -> Currency.
    Validate existence; fallback to YER (do not hard-fail).
    """
    code = str(currency_code or "").strip() or "YER"
    if frappe.db.exists("Currency", code):
        return code
    return "YER"


def _validate_amount(amount) -> float:
    try:
        amt = float(amount)
    except Exception:
        raise APIError("amount must be a valid number", 422)

    if amt <= 0:
        raise APIError("amount must be greater than 0", 422)

    return amt


def _validate_snapshot_id(snapshot_id: str | None) -> str | None:
    """
    Best practice:
    - snapshot_id is optional
    - if provided, must exist
    - otherwise return a clear 422 message (no Frappe link exception)
    """
    if not snapshot_id:
        return None

    sid = str(snapshot_id).strip()
    if not sid:
        return None

    if not frappe.db.exists("Calculation Snapshot", sid):
        raise APIError(f"Invalid snapshot_id: Calculation Snapshot not found: {sid}", 422)

    return sid


def _get_open_cart_id(user: str):
    return frappe.db.get_value("Cart", {"user": user, "status": "Open"}, "name")


def _recalculate_cart_total(cart) -> float:
    """
    Recalculate total_amount from items.
    """
    total = 0.0
    for it in (cart.items or []):
        try:
            total += float(it.amount or 0)
        except Exception:
            raise APIError("Invalid item amount", 422)

    cart.total_amount = total
    if _has_field("Cart", "updated_at"):
        cart.updated_at = now()
    return total


# -------------------------------------------------------------------
# Compatibility function required by payment.py
# -------------------------------------------------------------------

def _validate_cart(cart):
    """
    Required by payment.py (Import compatibility):
      from .cart import _validate_cart

    Validates cart before checkout/payment.
    Returns total amount if valid.
    """
    if not cart:
        raise APIError("Cart not found", 404)

    if getattr(cart, "status", None) != "Open":
        raise APIError("Cart not open", 422)

    if not getattr(cart, "items", None):
        raise APIError("Cart is empty", 422)

    total = 0.0
    for it in cart.items:
        amt = float(getattr(it, "amount", 0) or 0)
        if amt <= 0:
            raise APIError("Invalid item amount", 422)
        total += amt

    return total


@frappe.whitelist()
@require_api_key
def cart_create(title=None, amount=None, snapshot_id=None, currency="YER", zakat_type=None, **kwargs):
    """
    Create (or reuse) an OPEN cart for the authenticated user, then add one item.
    Supports saving zakat_type from input or fetching it from snapshot.
    """
    try:
        user = _get_current_user()
        if not user or user == "Guest":
            return resp_error("Unauthorized: missing or invalid API credentials", 401)

        if not title or not str(title).strip():
            return resp_error("title is required", 422)

        amt = _validate_amount(amount)
        sid = _validate_snapshot_id(snapshot_id)
        curr = _ensure_currency(currency)

        # ---------------------------------------------------------
        # 1. تحديد نوع الزكاة (Logic Update)
        # ---------------------------------------------------------
        # إذا لم يتم تمرير النوع، وكان لدينا Snapshot، نحاول جلبه من المصدر
        if not zakat_type and sid:
            zakat_type = frappe.db.get_value("Calculation Snapshot", sid, "zakat_type")
        # ---------------------------------------------------------

        # Reuse existing open cart if exists
        cart_id = _get_open_cart_id(user)
        if cart_id:
            cart = frappe.get_doc("Cart", cart_id)
            if cart.status != "Open":
                # إذا كانت السلة تم الدفع منها أو تم إغلاقها، نقوم بإعادة تعيين حالتها إلى Open
                cart.status = "Open"
                cart.save(ignore_permissions=True)
        else:
            # Create cart only AFTER validation success
            cart_payload = {
                "doctype": "Cart",
                "user": user,
                "status": "Open",
                "currency": curr,
            }
            if _has_field("Cart", "created_at"):
                cart_payload["created_at"] = now()
            if _has_field("Cart", "updated_at"):
                cart_payload["updated_at"] = now()

            cart = frappe.get_doc(cart_payload)
            cart.insert(ignore_permissions=True)

        # ---------------------------------------------------------
        # 2. تحضير بيانات السطر (بما في ذلك zakat_type)
        # ---------------------------------------------------------
        row_data = {
            "item_title": str(title).strip(),
            "amount": amt,
            "amount_paid": 0,
            "outstanding_amount": amt,
            "currency": curr,
            "saved_as_zakat": 0,
            "zakat_record": None,
            "input_details": None,
            "base_amount": amt,
            "calculated_amount": amt,
            
            # ✅ حفظ نوع الزكاة هنا ليتم استخدامه لاحقاً عند الدفع
            "zakat_type": zakat_type 
        }

        if sid:
            row_data["calculation_snapshot"] = sid

        if _has_field("Cart Item", "created_at"):
            row_data["created_at"] = now()

        row = cart.append("items", row_data)

        # totals + save
        total = _recalculate_cart_total(cart)
        cart.save(ignore_permissions=True)
        frappe.db.commit()

        return resp_success(
            {
                "cart_id": cart.name,
                "item_id": row.name,
                "total_amount": total,
                "currency": cart.currency,
                "status": cart.status,
                "added_zakat_type": zakat_type, # معلومة إضافية للتحقق
            },
            "Cart updated successfully",
        )

    except APIError as e:
        return resp_error(str(e), getattr(e, "status_code", 422))
    except frappe.ValidationError as e:
        return resp_error(str(e), 422)
    except Exception:
        err = frappe.log_error(frappe.get_traceback(), "Cart Create Error")
        ref = getattr(err, "name", None) or str(err)
        return resp_error(f"Internal server error. Error ID: {ref}", 500)

# -------------------------------------------------------------------
# API Methods
# -------------------------------------------------------------------
# @frappe.whitelist()
# @require_api_key
# def cart_create(title=None, amount=None, snapshot_id=None, currency="YER", **kwargs):
#     """
#     Create (or reuse) an OPEN cart for the authenticated user, then add one item.
#     """
#     try:
#         user = _get_current_user()
#         if not user or user == "Guest":
#             return resp_error("Unauthorized: missing or invalid API credentials", 401)

#         if not title or not str(title).strip():
#             return resp_error("title is required", 422)

#         amt = _validate_amount(amount)
#         sid = _validate_snapshot_id(snapshot_id)
#         curr = _ensure_currency(currency)

#         # Reuse existing open cart if exists
#         cart_id = _get_open_cart_id(user)
#         if cart_id:
#             cart = frappe.get_doc("Cart", cart_id)
#             if cart.status != "Open":
#                 # إذا كانت السلة تم الدفع منها أو تم إغلاقها، نقوم بإعادة تعيين حالتها إلى Open
#                 cart.status = "Open"  # إعادة فتح السلة
#                 cart.save(ignore_permissions=True)  # حفظ السلة بعد تغيير الحالة
#         else:
#             # Create cart only AFTER validation success
#             cart_payload = {
#                 "doctype": "Cart",
#                 "user": user,
#                 "status": "Open",  # تأكد من أن السلة مفتوحة
#                 "currency": curr,
#             }
#             if _has_field("Cart", "created_at"):
#                 cart_payload["created_at"] = now()
#             if _has_field("Cart", "updated_at"):
#                 cart_payload["updated_at"] = now()

#             cart = frappe.get_doc(cart_payload)
#             cart.insert(ignore_permissions=True)

#         # Append item row (child table)
#         row_data = {
#             "item_title": str(title).strip(),
#             "amount": amt,
#             "amount_paid": 0,
#             "outstanding_amount": amt,
#             "currency": curr,
#             "saved_as_zakat": 0,
#             "zakat_record": None,
#             "input_details": None,
#             "base_amount": amt,
#             "calculated_amount": amt,
#         }

#         if sid:
#             row_data["calculation_snapshot"] = sid

#         if _has_field("Cart Item", "created_at"):
#             row_data["created_at"] = now()

#         row = cart.append("items", row_data)

#         # totals + save
#         total = _recalculate_cart_total(cart)
#         cart.save(ignore_permissions=True)
#         frappe.db.commit()

#         return resp_success(
#             {
#                 "cart_id": cart.name,
#                 "item_id": row.name,
#                 "total_amount": total,
#                 "currency": cart.currency,
#                 "status": cart.status,
#             },
#             "Cart updated successfully",
#         )

#     except APIError as e:
#         return resp_error(str(e), getattr(e, "status_code", 422))
#     except frappe.ValidationError as e:
#         return resp_error(str(e), 422)
#     except Exception:
#         err = frappe.log_error(frappe.get_traceback(), "Cart Create Error")
#         ref = getattr(err, "name", None) or str(err)
#         return resp_error(f"Internal server error. Error ID: {ref}", 500)


@frappe.whitelist()
@require_api_key
def cart_current(**kwargs):
    """Return the current OPEN cart for the authenticated user."""
    try:
        user = _get_current_user()
        if not user or user == "Guest":
            return resp_error("Unauthorized: missing or invalid API credentials", 401)

        cart_id = _get_open_cart_id(user)
        if not cart_id:
            return resp_success({"cart": None}, "No open cart")

        cart = frappe.get_doc("Cart", cart_id)

        # إذا كانت السلة تم الدفع منها، إنشاء سلة جديدة
        if cart.status == "Checked Out":
            return resp_success({"cart": None}, "No open cart")

        items = []
        for it in (cart.items or []):
            items.append({
                "id": it.name,
                "title": it.item_title,
                "amount": float(it.amount or 0),
                "amount_paid": float(it.amount_paid or 0),
                "outstanding_amount": float(it.outstanding_amount or 0),
                "snapshot_id": it.calculation_snapshot,
                "currency": it.currency,
                "zakat_type": it.zakat_type,
                "zakat_record": getattr(it, "zakat_record", None),
                "saved_as_zakat": int(getattr(it, "saved_as_zakat", 0) or 0),
                "created_at": getattr(it, "created_at", None),
            })

        return resp_success(
            {
                "cart": {
                    "id": cart.name,
                    "status": cart.status,
                    "total_amount": float(cart.total_amount or 0),
                    "currency": cart.currency,
                    "created_at": getattr(cart, "created_at", None),
                    "updated_at": getattr(cart, "updated_at", None),
                    "items": items,
                }
            },
            "Cart loaded successfully",
        )

    except Exception:
        err = frappe.log_error(frappe.get_traceback(), "Cart Current Error")
        ref = getattr(err, "name", None) or str(err)
        return resp_error(f"Internal server error. Error ID: {ref}", 500)
 
@frappe.whitelist()
@require_api_key
def remove_cart_item(**kwargs):
    """Remove an item from the cart for the authenticated user."""

    try:
        # Getting the current authenticated user
        user = _get_current_user()
        if not user or user == "Guest":
            return resp_error("Unauthorized: missing or invalid API credentials", 401)

        # Fetch the item_id from the query string (URL parameter)
        item_id = frappe.form_dict.get("item_id")

        if not item_id:
            return resp_error("item_id is required", 422)

        # Fetch the cart item based on the item_id
        cart_item = frappe.get_doc("Cart Item", item_id)

        if not cart_item:
            return resp_error(f"Cart item {item_id} not found", 404)

        # Fetch the cart the item belongs to
        cart = frappe.get_doc("Cart", cart_item.parent)

        # Ensure the cart is open before proceeding
        if cart.status != "Open":
            return resp_error("Cannot modify a closed cart", 422)

        # Remove the item from the cart
        cart.items = [item for item in cart.items if item.name != item_id]

        # Recalculate the total amount after removing the item
        total_amount = _recalculate_cart_total(cart)

        # Save the updated cart document
        cart.save(ignore_permissions=True)
        frappe.db.commit()

        return resp_success({
            "cart_id": cart.name,
            "total_amount": total_amount,
            "currency": cart.currency,
            "status": cart.status
        }, "Cart item removed successfully")

    except APIError as e:
        return resp_error(str(e), getattr(e, "status_code", 422))
    except frappe.ValidationError as e:
        return resp_error(str(e), 422)
    except Exception:
        err = frappe.log_error(frappe.get_traceback(), "Cart Item Removal Error")
        ref = getattr(err, "name", None) or str(err)
        return resp_error(f"Internal server error. Error ID: {ref}", 500)
