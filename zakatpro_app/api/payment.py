# import json
# import frappe
# from frappe.utils.data import now, nowdate

# from .auth_utils import require_api_key
# from .cart import _validate_cart
# from .utils import resp_error, resp_success, APIError

# # ✅ توحيد توليد PDF باستخدام نفس ملف القالب/المنطق
# from .zakat_receipt import (
#     _ensure_receipt_pdf as _ensure_receipt_pdf_unified,
#     _get_receipt_pdf_attach_fieldname as _get_receipt_pdf_attach_fieldname_unified,
# )


# # ----------------------------
# # Meta-safe helpers
# # ----------------------------

# def _get_current_user():
#     return getattr(frappe.local, "request_user", None)


# def _doctype_exists(doctype: str) -> bool:
#     try:
#         frappe.get_meta(doctype)
#         return True
#     except Exception:
#         return False


# def _has_field(doctype: str, fieldname: str) -> bool:
#     try:
#         return frappe.get_meta(doctype).has_field(fieldname)
#     except Exception:
#         return False


# def _filter_payload_by_meta(doctype: str, payload: dict) -> dict:
#     meta = frappe.get_meta(doctype)
#     allowed = {df.fieldname for df in meta.fields} | {"doctype", "name"}
#     clean = {"doctype": doctype}
#     for k, v in (payload or {}).items():
#         if k in allowed:
#             clean[k] = v
#     return clean


# def _normalize_status(status: str) -> str:
#     s = (status or "").strip()
#     if not s:
#         return ""
#     low = s.lower()
#     if low in ("success", "succeeded", "successful", "completed", "paid", "ok"):
#         return "Success"
#     if low in ("failed", "failure", "cancelled", "canceled", "error"):
#         return "Failed"
#     if low in ("pending", "processing"):
#         return "Pending"
#     return s


# def _safe_json(value, fallback="{}") -> str:
#     if value is None:
#         return fallback
#     if isinstance(value, str):
#         v = value.strip()
#         if not v:
#             return fallback
#         try:
#             json.loads(v)
#             return v
#         except Exception:
#             return fallback
#     try:
#         return json.dumps(value, ensure_ascii=False)
#     except Exception:
#         return fallback


# def _as_validation_error(e: Exception) -> bool:
#     name = e.__class__.__name__
#     return ("ValidationError" in name) or ("MandatoryError" in name) or ("LinkValidationError" in name)


# def _db_set(doctype: str, name: str, values: dict):
#     """Update specific fields without doc.save(), only if field exists."""
#     clean = {}
#     for k, v in (values or {}).items():
#         if _has_field(doctype, k):
#             clean[k] = v
#     if not clean:
#         return
#     frappe.db.set_value(doctype, name, clean, update_modified=True)


# def _get_receipt_pdf_url(receipt_doc) -> str | None:
#     try:
#         pdf_field = _get_receipt_pdf_attach_fieldname_unified()
#         if pdf_field:
#             url = receipt_doc.get(pdf_field)
#             if url:
#                 return url
#     except Exception:
#         pass
#     return None


# def _ensure_receipt_pdf_or_fail(receipt_doc, zakat_doc, user: str) -> str:
#     """
#     ✅ STRICT: must generate and attach pdf or raise ValidationError for user-facing 422.
#     Returns pdf_url.
#     """
#     info = _ensure_receipt_pdf_unified(receipt_doc, zakat_doc, user)
#     pdf_url = (info or {}).get("pdf_url")
#     if not pdf_url:
#         # محاولة قراءة من الحقل بعد التحديث
#         receipt_doc.reload()
#         pdf_url = _get_receipt_pdf_url(receipt_doc)

#     if not pdf_url:
#         raise frappe.ValidationError("Receipt PDF was not generated/attached (pdf_file is empty).")

#     return pdf_url


# # ----------------------------
# # Business helpers
# # ----------------------------

# def _create_zakat_record_open(user, amount, snapshot_id=None):
#     """Create Zakat Record as Open first to avoid post-payment constraints during insert."""
#     if not _doctype_exists("Zakat Record"):
#         raise APIError("Zakat Record DocType is not installed/configured", 500)

#     payload = {
#         "user": user,
#         "calculation_snapshot": snapshot_id,
#         "zakat_type": None,
#         "nisab": 0,
#         "zakat_amount": amount,
#         "amount_paid": 0,
#         "outstanding_amount": amount,
#         "calculation_method": "auto",
#         "notes": "",
#         "status": "Open",
#         "valuation_date": nowdate(),
#         "order_number": f"ZK-{frappe.generate_hash(8)}",
#     }

#     zr = frappe.get_doc(_filter_payload_by_meta("Zakat Record", payload))
#     zr.insert(ignore_permissions=True)
#     return zr


# def _mark_zakat_record_paid(zr_name: str, paid_amount: float):
#     """Mark Paid without touching zakat_amount."""
#     values = {
#         "amount_paid": paid_amount,
#         "outstanding_amount": 0,
#         "status": "Paid",
#     }
#     for f in ("paid_at", "payment_date", "applied_at"):
#         if _has_field("Zakat Record", f):
#             values[f] = now()
#             break
#     _db_set("Zakat Record", zr_name, values)


# def _create_zakat_payment_transaction(user, zakat_record_id, amount, payment_method="paypal", reference=None):
#     """
#     Create zakat Payment Transaction safely:
#     - insert Pending (amount written once)
#     - then db_set -> Success without changing amount
#     """
#     if not _doctype_exists("Payment Transaction"):
#         raise APIError("Payment Transaction DocType is not installed/configured", 500)

#     txn_id = f"ZKTXN-{frappe.generate_hash(12)}"

#     payload = {
#         "transaction_id": txn_id,
#         "user": user,
#         "zakat_record": zakat_record_id,
#         "amount": amount,
#         "payment_method": payment_method,
#         "reference": reference,
#         "payment_date": now(),
#         "status": "Pending",
#         "created_at": now(),
#     }

#     txn = frappe.get_doc(_filter_payload_by_meta("Payment Transaction", payload))
#     txn.insert(ignore_permissions=True)

#     _db_set("Payment Transaction", txn.name, {
#         "status": "Success",
#         "payment_date": now(),
#         "reference": reference,
#     })

#     return txn


# def _create_receipt(user, amount, zakat_record_id, order_ref=None):
#     """Create Receipt record (PDF will be generated strictly in payment_confirm)."""
#     if not _doctype_exists("Receipt"):
#         raise APIError("Receipt DocType is not installed/configured", 500)

#     payload = {
#         "receipt_number": f"RC-{frappe.generate_hash(10)}",
#         "user": user,
#         "zakat_record": zakat_record_id,
#         "amount": amount,
#         "breakdown": "[]",
#         "created_at": now(),
#         "issued_at": now(),
#         "status": "Issued",
#         "reference": order_ref or zakat_record_id,
#     }
#     r = frappe.get_doc(_filter_payload_by_meta("Receipt", payload))
#     r.insert(ignore_permissions=True)
#     return r


# def _allocate_payment(payment_id, zakat_record_id, cart_items):
#     """
#     Payment Allocation constraint:
#       Must reference EXACTLY ONE target: cart_item XOR zakat_record
#     We'll prefer cart_item if available, else zakat_record only.
#     """
#     if not _doctype_exists("Payment Allocation"):
#         return

#     has_cart_item_field = _has_field("Payment Allocation", "cart_item")
#     has_zakat_record_field = _has_field("Payment Allocation", "zakat_record")

#     for item in list(cart_items or []):
#         amt = float(getattr(item, "amount", 0) or 0)

#         payload = {
#             "payment": payment_id,
#             "amount_applied": amt,
#             "created_at": now(),
#         }

#         if has_cart_item_field and getattr(item, "name", None):
#             payload["cart_item"] = item.name
#         elif has_zakat_record_field and zakat_record_id:
#             payload["zakat_record"] = zakat_record_id
#         else:
#             continue

#         alloc = frappe.get_doc(_filter_payload_by_meta("Payment Allocation", payload))
#         alloc.insert(ignore_permissions=True)


# def _send_admin_notification(user, amount, zakat_record_id):
#     if not _doctype_exists("AdminNotification"):
#         return
#     payload = {
#         "title": "New Zakat Payment",
#         "message": f"User {user} paid {amount} YER",
#         "notification_type": "payment",
#         "zakat_record": zakat_record_id,
#         "created_at": now(),
#     }
#     notif = frappe.get_doc(_filter_payload_by_meta("AdminNotification", payload))
#     notif.insert(ignore_permissions=True)


# def _resume_or_fail_pdf(payment_doc, user: str):
#     """
#     If Payment already has receipt, ensure receipt pdf exists strictly.
#     """
#     receipt_id = getattr(payment_doc, "receipt", None)
#     if not receipt_id:
#         return None

#     try:
#         rdoc = frappe.get_doc("Receipt", receipt_id)
#     except frappe.DoesNotExistError:
#         return resp_error("Payment has receipt reference but Receipt document not found", 409)

#     zr_id = getattr(rdoc, "zakat_record", None)
#     if zr_id:
#         try:
#             zdoc = frappe.get_doc("Zakat Record", zr_id)
#         except frappe.DoesNotExistError:
#             return resp_error("Receipt is linked to missing Zakat Record", 409)
#     else:
#         return resp_error("Receipt is missing zakat_record link; cannot ensure PDF", 409)

#     try:
#         pdf_url = _ensure_receipt_pdf_or_fail(rdoc, zdoc, user)
#     except Exception as e:
#         return resp_error(f"Failed to generate receipt PDF: {str(e)}", 422)

#     _db_set("Payment", payment_doc.name, {"receipt_url": pdf_url})

#     return resp_success(
#         {
#             "payment_id": payment_doc.name,
#             "receipt_id": rdoc.name,
#             "receipt_url": pdf_url,
#             "transaction_id": getattr(payment_doc, "transaction_id", None),
#         },
#         "Payment already processed",
#     )


# # ----------------------------
# # API endpoints
# # ----------------------------

# @frappe.whitelist()
# @require_api_key
# def payment_create(cart_id=None, method="paypal", idempotency_key=None, metadata=None, **kwargs):
    
#     try:
#         user = _get_current_user()
#         if not user or user == "Guest":
#             return resp_error("Unauthorized: missing or invalid API credentials", 401)

#         if not cart_id:
#             return resp_error("cart_id is required", 422)

#         try:
#             cart = frappe.get_doc("Cart", cart_id)
#         except frappe.DoesNotExistError:
#             return resp_error("Cart not found", 404)

#         if getattr(cart, "user", None) != user:
#             return resp_error("You are not allowed to access this cart", 403)

#         total = float(_validate_cart(cart) or 0)
#         if total <= 0:
#             return resp_error("Cart total must be greater than 0", 422)

#         if not _doctype_exists("Payment"):
#             return resp_error("Payment DocType is not installed/configured", 500)

#         idem = (idempotency_key or "").strip() or f"{user}:{cart_id}"

#         # Optional idempotent return
#         if _has_field("Payment", "idempotency_key"):
#             filters = {"idempotency_key": idem, "user": user, "payment_status": "Pending"}
#             if _has_field("Payment", "cart"):
#                 filters["cart"] = cart_id
#             existing = frappe.db.get_value("Payment", filters, "name")
#             if existing:
#                 p = frappe.get_doc("Payment", existing)
#                 return resp_success(
#                     {
#                         "payment_id": p.name,
#                         "transaction_id": getattr(p, "transaction_id", None),
#                         "amount": getattr(p, "total_amount", None),
#                     },
#                     "Payment already initiated",
#                 )

#         pay_payload = {
#             "user": user,
#             "total_amount": total,
#             "currency": getattr(cart, "currency", None),
#             "payment_method": method,
#             "payment_status": "Pending",
#             "idempotency_key": idem,
#             "metadata": _safe_json(metadata, fallback="{}"),
#             "created_at": now(),
#         }
#         # ✅ إذا كان عندك حقل cart (وغالباً Required) سيتم إدخاله
#         if _has_field("Payment", "cart"):
#             pay_payload["cart"] = cart_id

#         payment = frappe.get_doc(_filter_payload_by_meta("Payment", pay_payload))
#         payment.insert(ignore_permissions=True)

#         # Create Payment Transaction for Payment (Pending only)
#         if not _doctype_exists("Payment Transaction"):
#             return resp_error("Payment Transaction DocType is not installed/configured", 500)

#         txn_id = f"TXN-{frappe.generate_hash(12)}"
#         txn_payload = {
#             "transaction_id": txn_id,
#             "payment": payment.name,
#             "amount": total,
#             "status": "Pending",
#             "gateway": "PayPal Sandbox",
#             "created_at": now(),
#         }
#         txn = frappe.get_doc(_filter_payload_by_meta("Payment Transaction", txn_payload))
#         txn.insert(ignore_permissions=True)

#         _db_set("Payment", payment.name, {"transaction_id": txn_id})

#         frappe.db.commit()

#         paypal_url = f"https://www.sandbox.paypal.com/checkoutnow?token={txn_id}"
#         return resp_success(
#             {
#                 "payment_id": payment.name,
#                 "transaction_id": txn_id,
#                 "amount": total,
#                 "paypal_url": paypal_url,
#             },
#             "Payment initiated",
#         )

#     except APIError as e:
#         return resp_error(str(e), getattr(e, "status_code", 422))
#     except Exception as e:
#         if _as_validation_error(e):
#             return resp_error(str(e), 422)
#         err = frappe.log_error(frappe.get_traceback(), "Payment Create Error")
#         ref = getattr(err, "name", None) or str(err)
#         return resp_error(f"Internal server error. Error ID: {ref}", 500)


# @frappe.whitelist()
# @require_api_key
# def payment_confirm(transaction_id=None, status=None, gateway_ref=None, cart_id=None, **kwargs):
#     """
#     ✅ Strict rule:
#     - If status == Success: must generate Receipt PDF and attach to Receipt.pdf_file
#       otherwise rollback and return 422 with clear message.
#     """
#     savepoint = "payment_confirm_sp"
#     frappe.db.savepoint(savepoint)

#     try:
#         user = _get_current_user()
#         if not user or user == "Guest":
#             frappe.db.rollback(save_point=savepoint)
#             return resp_error("Unauthorized: missing or invalid API credentials", 401)

#         if not transaction_id or not status:
#             frappe.db.rollback(save_point=savepoint)
#             return resp_error("transaction_id and status are required", 422)

#         normalized_status = _normalize_status(status)
#         if normalized_status not in ("Success", "Failed", "Pending"):
#             frappe.db.rollback(save_point=savepoint)
#             return resp_error("Invalid status (allowed: Success, Failed, Pending)", 422)

#         if not _doctype_exists("Payment"):
#             frappe.db.rollback(save_point=savepoint)
#             return resp_error("Payment DocType is not installed/configured", 500)

#         # Use transaction_id instead of payment_id
#         try:
#             payment = frappe.get_doc("Payment", {"transaction_id": transaction_id})  # Use transaction_id here
#         except frappe.DoesNotExistError:
#             frappe.db.rollback(save_point=savepoint)
#             return resp_error(f"Payment with transaction ID {transaction_id} not found", 404)

#         if _has_field("Payment", "user") and getattr(payment, "user", None) != user:
#             frappe.db.rollback(save_point=savepoint)
#             return resp_error("You are not allowed to confirm this payment", 403)

#         # Idempotent: if already has receipt -> ensure PDF strictly
#         if getattr(payment, "receipt", None):
#             resumed = _resume_or_fail_pdf(payment, user)
#             if resumed:
#                 frappe.db.commit()
#                 return resumed

#         # Update payment status WITHOUT save()
#         _db_set(
#             "Payment",
#             payment.name,
#             {
#                 "payment_status": normalized_status,
#                 "gateway_ref": gateway_ref,
#                 "applied_at": now(),
#             },
#         )

#         if normalized_status != "Success":
#             frappe.db.commit()
#             return resp_success({
#                 "payment_id": payment.name,
#                 "status": normalized_status,
#             }, "Payment status recorded")

#         # Resolve cart_id
#         resolved_cart_id = (str(cart_id).strip() if cart_id else None)
#         if not resolved_cart_id and _has_field("Payment", "cart"):
#             resolved_cart_id = getattr(payment, "cart", None)

#         if not resolved_cart_id:
#             # fallback: open cart
#             resolved_cart_id = frappe.db.get_value("Cart", {"user": user, "status": "Open"}, "name")

#         if not resolved_cart_id:
#             frappe.db.rollback(save_point=savepoint)
#             return resp_error("No cart found for this user to finalize payment", 404)

#         try:
#             cart = frappe.get_doc("Cart", resolved_cart_id)
#         except frappe.DoesNotExistError:
#             frappe.db.rollback(save_point=savepoint)
#             return resp_error("Cart not found", 404)

#         if getattr(cart, "user", None) != user:
#             frappe.db.rollback(save_point=savepoint)
#             return resp_error("You are not allowed to access this cart", 403)

#         total = float(_validate_cart(cart) or 0)
#         if total <= 0:
#             frappe.db.rollback(save_point=savepoint)
#             return resp_error("Cart total must be greater than 0", 422)

#         cart_items = list(cart.items or [])
#         snapshot_id = cart_items[0].calculation_snapshot if cart_items else None

#         # 1) Create Zakat Record (Open)
#         zakat_record = _create_zakat_record_open(user, total, snapshot_id)

#         # 2) Create Zakat Payment Transaction + mark Paid
#         reference = gateway_ref or getattr(payment, "transaction_id", None) or payment.name
#         _create_zakat_payment_transaction(
#             user=user,
#             zakat_record_id=zakat_record.name,
#             amount=total,
#             payment_method=(getattr(payment, "payment_method", None) or "paypal"),
#             reference=reference,
#         )
#         _mark_zakat_record_paid(zakat_record.name, total)

#         # 3) Receipt
#         order_ref = getattr(zakat_record, "order_number", None) or zakat_record.name
#         receipt = _create_receipt(user, total, zakat_record.name, order_ref=order_ref)

#         # 4) ✅ STRICT PDF generation (rollback if fails)
#         try:
#             pdf_url = _ensure_receipt_pdf_or_fail(receipt, zakat_record, user)
#         except Exception as e:
#             frappe.db.rollback(save_point=savepoint)
#             return resp_error(f"Failed to generate receipt PDF: {str(e)}", 422)

#         # Link Receipt back to Payment
#         _db_set("Payment", payment.name, {"receipt": receipt.name, "receipt_url": pdf_url})

#         # 5) Allocate + checkout cart + items update
#         _allocate_payment(payment.name, zakat_record.name, cart_items)

#         _db_set("Cart", cart.name, {"status": "Checked Out", "updated_at": now()})

#         for it in cart_items:
#             _db_set(
#                 "Cart Item",
#                 it.name,
#                 {
#                     "amount_paid": float(getattr(it, "amount", 0) or 0),
#                     "outstanding_amount": 0,
#                     "saved_as_zakat": 1,
#                     "zakat_record": zakat_record.name,
#                 },
#             )

#         _send_admin_notification(user, total, zakat_record.name)

#         frappe.db.commit()

#         return resp_success(
#             {
#                 "payment_id": payment.name,
#                 "zakat_record_id": zakat_record.name,
#                 "status": normalized_status,
#                 "receipt_id": receipt.name,
#                 "receipt_url": pdf_url,
#                 "transaction_id": getattr(payment, "transaction_id", None),
#             },
#             "Payment confirmed and Zakat processed",
#         )

#     except APIError as e:
#         frappe.db.rollback(save_point=savepoint)
#         return resp_error(str(e), getattr(e, "status_code", 422))
#     except Exception as e:
#         frappe.db.rollback(save_point=savepoint)

#         msg = str(e)
#         if "cannot be modified" in msg or _as_validation_error(e):
#             return resp_error(msg, 422)

#         err = frappe.log_error(frappe.get_traceback(), "Payment Confirm Error")
#         ref = getattr(err, "name", None) or str(err)
#         return resp_error(f"Internal server error. Error ID: {ref}", 500)




import json
import frappe
from frappe.utils.data import now, nowdate

from .auth_utils import require_api_key
from .cart import _validate_cart
from .utils import resp_error, resp_success, APIError

# ✅ توحيد توليد PDF باستخدام نفس ملف القالب/المنطق
from .zakat_receipt import (
    _ensure_receipt_pdf as _ensure_receipt_pdf_unified,
    _get_receipt_pdf_attach_fieldname as _get_receipt_pdf_attach_fieldname_unified,
)
# ----------------------------
# Meta-safe helpers
# ----------------------------

def _get_current_user():
    return getattr(frappe.local, "request_user", None)


def _doctype_exists(doctype: str) -> bool:
    try:
        frappe.get_meta(doctype)
        return True
    except Exception:
        return False


def _has_field(doctype: str, fieldname: str) -> bool:
    try:
        return frappe.get_meta(doctype).has_field(fieldname)
    except Exception:
        return False


def _filter_payload_by_meta(doctype: str, payload: dict) -> dict:
    meta = frappe.get_meta(doctype)
    allowed = {df.fieldname for df in meta.fields} | {"doctype", "name"}
    clean = {"doctype": doctype}
    for k, v in (payload or {}).items():
        if k in allowed:
            clean[k] = v
    return clean


def _normalize_status(status: str) -> str:
    s = (status or "").strip()
    if not s:
        return ""
    low = s.lower()
    if low in ("success", "succeeded", "successful", "completed", "paid", "ok"):
        return "Success"
    if low in ("failed", "failure", "cancelled", "canceled", "error"):
        return "Failed"
    if low in ("pending", "processing"):
        return "Pending"
    return s


def _safe_json(value, fallback="{}") -> str:
    if value is None:
        return fallback
    if isinstance(value, str):
        v = value.strip()
        if not v:
            return fallback
        try:
            json.loads(v)
            return v
        except Exception:
            return fallback
    try:
        return json.dumps(value, ensure_ascii=False)
    except Exception:
        return fallback


def _as_validation_error(e: Exception) -> bool:
    name = e.__class__.__name__
    return ("ValidationError" in name) or ("MandatoryError" in name) or ("LinkValidationError" in name)


def _db_set(doctype: str, name: str, values: dict):
    """Update specific fields without doc.save(), only if field exists."""
    clean = {}
    for k, v in (values or {}).items():
        if _has_field(doctype, k):
            clean[k] = v
    if not clean:
        return
    frappe.db.set_value(doctype, name, clean, update_modified=True)


def _get_receipt_pdf_url(receipt_doc) -> str | None:
    try:
        pdf_field = _get_receipt_pdf_attach_fieldname_unified()
        if pdf_field:
            url = receipt_doc.get(pdf_field)
            if url:
                return url
    except Exception:
        pass
    return None


def _ensure_receipt_pdf_or_fail(receipt_doc, zakat_doc, user: str) -> str:
    """
    ✅ STRICT: must generate and attach pdf or raise ValidationError for user-facing 422.
    Returns pdf_url.
    """
    info = _ensure_receipt_pdf_unified(receipt_doc, zakat_doc, user)
    pdf_url = (info or {}).get("pdf_url")
    if not pdf_url:
        # محاولة قراءة من الحقل بعد التحديث
        receipt_doc.reload()
        pdf_url = _get_receipt_pdf_url(receipt_doc)

    if not pdf_url:
        raise frappe.ValidationError("Receipt PDF was not generated/attached (pdf_file is empty).")

    return pdf_url


# ----------------------------
# Business helpers
# ----------------------------

def _create_zakat_record_open(user, amount, zakat_type=None, nisab=None, snapshot_id=None):
    """Create Zakat Record as Open first to avoid post-payment constraints during insert."""
    if not _doctype_exists("Zakat Record"):
        raise APIError("Zakat Record DocType is not installed/configured", 500)

    payload = {
        "user": user,
        "calculation_snapshot": snapshot_id,
        "zakat_type": zakat_type,
        "nisab": nisab,
        "zakat_amount": amount,
        "amount_paid": 0,
        "outstanding_amount": amount,
        "calculation_method": "auto",
        "notes": "",
        "status": "Open",
        "valuation_date": nowdate(),
        "order_number": f"ZK-{frappe.generate_hash(8)}",
    }

    zr = frappe.get_doc(_filter_payload_by_meta("Zakat Record", payload))
    zr.insert(ignore_permissions=True)
    return zr


def _mark_zakat_record_paid(zr_name: str, paid_amount: float):
    """Mark Paid without touching zakat_amount."""
    values = {
        "amount_paid": paid_amount,
        "outstanding_amount": 0,
        "status": "Paid",
    }
    for f in ("paid_at", "payment_date", "applied_at"):
        if _has_field("Zakat Record", f):
            values[f] = now()
            break
    _db_set("Zakat Record", zr_name, values)


def _create_zakat_payment_transaction(user, zakat_record_id, amount, payment_method="paypal", reference=None):
    """
    Create zakat Payment Transaction safely:
    - insert Pending (amount written once)
    - then db_set -> Success without changing amount
    """
    if not _doctype_exists("Payment Transaction"):
        raise APIError("Payment Transaction DocType is not installed/configured", 500)

    txn_id = f"ZKTXN-{frappe.generate_hash(12)}"

    payload = {
        "transaction_id": txn_id,
        "user": user,
        "zakat_record": zakat_record_id,
        "amount": amount,
        "payment_method": payment_method,
        "reference": reference,
        "payment_date": now(),
        "status": "Pending",
        "created_at": now(),
    }

    txn = frappe.get_doc(_filter_payload_by_meta("Payment Transaction", payload))
    txn.insert(ignore_permissions=True)

    _db_set("Payment Transaction", txn.name, {
        "status": "Success",
        "payment_date": now(),
        "reference": reference,
    })

    return txn


def _create_receipt(user, amount, zakat_record_id, order_ref=None):
    """Create Receipt record (PDF will be generated strictly in payment_confirm)."""
    if not _doctype_exists("Receipt"):
        raise APIError("Receipt DocType is not installed/configured", 500)

    payload = {
        "receipt_number": f"RC-{frappe.generate_hash(10)}",
        "user": user,
        "zakat_record": zakat_record_id,
        "amount": amount,
        "breakdown": "[]",
        "created_at": now(),
        "issued_at": now(),
        "status": "Issued",
        "reference": order_ref or zakat_record_id,
    }
    r = frappe.get_doc(_filter_payload_by_meta("Receipt", payload))
    r.insert(ignore_permissions=True)
    return r

def _allocate_payment(transaction_id, zakat_record_id, cart_items):
    """
    Payment Allocation constraint:
      Must reference EXACTLY ONE target: cart_item XOR zakat_record
    We'll prefer cart_item if available, else zakat_record only.
    """
    if not _doctype_exists("Payment Allocation"):
        return

    has_cart_item_field = _has_field("Payment Allocation", "cart_item")
    has_zakat_record_field = _has_field("Payment Allocation", "zakat_record")

    for item in list(cart_items or []):
        amt = float(getattr(item, "amount", 0) or 0)

        payload = {
            "payment": transaction_id,  # استبدال payment_id بـ transaction_id
            "amount_applied": amt,
            "created_at": now(),
        }

        if has_cart_item_field and getattr(item, "name", None):
            payload["cart_item"] = item.name
        elif has_zakat_record_field and zakat_record_id:
            payload["zakat_record"] = zakat_record_id
        else:
            continue

        alloc = frappe.get_doc(_filter_payload_by_meta("Payment Allocation", payload))
        alloc.insert(ignore_permissions=True)


def _send_admin_notification(user, amount, zakat_record_id):
    if not _doctype_exists("AdminNotification"):
        return
    payload = {
        "title": "New Zakat Payment",
        "message": f"User {user} paid {amount} YER",
        "notification_type": "payment",
        "zakat_record": zakat_record_id,
        "created_at": now(),
    }
    notif = frappe.get_doc(_filter_payload_by_meta("AdminNotification", payload))
    notif.insert(ignore_permissions=True)


def _resume_or_fail_pdf(payment_doc, user: str):
    """
    If Payment already has receipt, ensure receipt pdf exists strictly.
    """
    receipt_id = getattr(payment_doc, "receipt", None)
    if not receipt_id:
        return None

    try:
        rdoc = frappe.get_doc("Receipt", receipt_id)
    except frappe.DoesNotExistError:
        return resp_error("Payment has receipt reference but Receipt document not found", 409)

    zr_id = getattr(rdoc, "zakat_record", None)
    if zr_id:
        try:
            zdoc = frappe.get_doc("Zakat Record", zr_id)
        except frappe.DoesNotExistError:
            return resp_error("Receipt is linked to missing Zakat Record", 409)
    else:
        return resp_error("Receipt is missing zakat_record link; cannot ensure PDF", 409)

    try:
        pdf_url = _ensure_receipt_pdf_or_fail(rdoc, zdoc, user)
    except Exception as e:
        return resp_error(f"Failed to generate receipt PDF: {str(e)}", 422)

    _db_set("Payment", payment_doc.name, {"receipt_url": pdf_url})

    return resp_success(
        {
            "transaction_id": getattr(payment_doc, "transaction_id", None),  # استخدم transaction_id هنا
            "receipt_id": rdoc.name,
            "receipt_url": pdf_url,
        },
        "Payment already processed",
    )

# ----------------------------
# API endpoints
# ----------------------------
@frappe.whitelist()
@require_api_key
def payment_create(cart_id=None, method="paypal", idempotency_key=None, metadata=None, **kwargs):
    try:
        # Ensure the user is authenticated
        user = _get_current_user()
        if not user or user == "Guest":
            return resp_error("Unauthorized: missing or invalid API credentials", 401)

        # Validate cart_id presence
        if not cart_id:
            return resp_error("cart_id is required", 422)

        # Fetch the cart document
        try:
            cart = frappe.get_doc("Cart", cart_id)
        except frappe.DoesNotExistError:
            return resp_error("Cart not found", 404)

        # Ensure the cart belongs to the user
        if getattr(cart, "user", None) != user:
            return resp_error("You are not allowed to access this cart", 403)

        # Validate the cart total
        total = float(_validate_cart(cart) or 0)
        if total <= 0:
            return resp_error("Cart total must be greater than 0", 422)

        # Ensure Payment DocType exists
        if not _doctype_exists("Payment"):
            return resp_error("Payment DocType is not installed/configured", 500)

        # Handle idempotency
        idem = (idempotency_key or "").strip() or f"{user}:{cart_id}"

        if _has_field("Payment", "idempotency_key"):
            filters = {"idempotency_key": idem, "user": user, "payment_status": "Pending"}
            if _has_field("Payment", "cart"):
                filters["cart"] = cart_id
            existing = frappe.db.get_value("Payment", filters, "name")
            if existing:
                p = frappe.get_doc("Payment", existing)
                return resp_success(
                    {
                        "payment_id": p.name,
                        "transaction_id": getattr(p, "transaction_id", None),
                        "amount": getattr(p, "total_amount", None),
                    },
                    "Payment already initiated",
                )

        # Prepare the payment payload
        pay_payload = {
            "user": user,
            "total_amount": total,
            "currency": getattr(cart, "currency", None),
            "payment_method": method,
            "payment_status": "Pending",
            "idempotency_key": idem,
            "metadata": _safe_json(metadata, fallback="{}"),
            "created_at": now(),
        }

        if _has_field("Payment", "cart"):
            pay_payload["cart"] = cart_id

        # Create the payment document
        payment = frappe.get_doc(_filter_payload_by_meta("Payment", pay_payload))
        payment.insert(ignore_permissions=True)

        # Handle payment transaction creation
        if not _doctype_exists("Payment Transaction"):
            return resp_error("Payment Transaction DocType is not installed/configured", 500)

        txn_id = f"TXN-{frappe.generate_hash(12)}"
        txn_payload = {
            "transaction_id": txn_id,
            "payment": payment.name,
            "amount": total,
            "status": "Pending",
            "gateway": "PayPal Sandbox",
            "created_at": now(),
        }
        txn = frappe.get_doc(_filter_payload_by_meta("Payment Transaction", txn_payload))
        txn.insert(ignore_permissions=True)

        # Link the transaction ID to the payment
        _db_set("Payment", payment.name, {"transaction_id": txn_id})

        frappe.db.commit()

        # Generate the PayPal URL for the payment
        paypal_url = f"https://www.sandbox.paypal.com/checkoutnow?token={txn_id}"

        return resp_success(
            {
                "payment_id": payment.name,
                "transaction_id": txn_id,
                "amount": total,
                "paypal_url": paypal_url,
            },
            "Payment initiated",
        )

    except APIError as e:
        return resp_error(str(e), getattr(e, "status_code", 422))
    except Exception as e:
        if _as_validation_error(e):
            return resp_error(str(e), 422)
        err = frappe.log_error(frappe.get_traceback(), "Payment Create Error")
        ref = getattr(err, "name", None) or str(err)
        return resp_error(f"Internal server error. Error ID: {ref}", 500)

@frappe.whitelist()
@require_api_key
def payment_confirm(transaction_id=None, status=None, gateway_ref=None, cart_id=None, **kwargs):
    """
    ✅ STRICT RULE: 
    - If status == Success: generate Receipt PDF and attach it to Receipt.pdf_file
    - Create a new cart after confirming the payment
    """
    savepoint = "payment_confirm_sp"
    frappe.db.savepoint(savepoint)

    try:
        user = _get_current_user()
        if not user or user == "Guest":
            frappe.db.rollback(savepoint=savepoint)
            return resp_error("Unauthorized: missing or invalid API credentials", 401)

        if not transaction_id or not status:
            frappe.db.rollback(savepoint=savepoint)
            return resp_error("transaction_id and status are required", 422)

        normalized_status = _normalize_status(status)
        if normalized_status not in ("Success", "Failed", "Pending"):
            frappe.db.rollback(savepoint=savepoint)
            return resp_error("Invalid status (allowed: Success, Failed, Pending)", 422)

        if not _doctype_exists("Payment"):
            frappe.db.rollback(savepoint=savepoint)
            return resp_error("Payment DocType is not installed/configured", 500)

        # Use transaction_id instead of payment_id
        try:
            payment = frappe.get_doc("Payment", {"transaction_id": transaction_id})  # Use transaction_id here
        except frappe.DoesNotExistError:
            frappe.db.rollback(savepoint=savepoint)
            return resp_error(f"Payment with transaction ID {transaction_id} not found", 404)

        if _has_field("Payment", "user") and getattr(payment, "user", None) != user:
            frappe.db.rollback(savepoint=savepoint)
            return resp_error("You are not allowed to confirm this payment", 403)

        # Idempotent: if already has receipt -> ensure PDF strictly
        if getattr(payment, "receipt", None):
            resumed = _resume_or_fail_pdf(payment, user)
            if resumed:
                frappe.db.commit()
                return resumed

        # Update payment status WITHOUT save()
        _db_set(
            "Payment",
            payment.name,
            {
                "payment_status": normalized_status,
                "gateway_ref": gateway_ref,
                "applied_at": now(),
            },
        )

        if normalized_status != "Success":
            frappe.db.commit()
            return resp_success({
                "payment_id": payment.name,
                "status": normalized_status,
            }, "Payment status recorded")

        # Resolve cart_id
        resolved_cart_id = (str(cart_id).strip() if cart_id else None)
        if not resolved_cart_id and _has_field("Payment", "cart"):
            resolved_cart_id = getattr(payment, "cart", None)

        if not resolved_cart_id:
            # fallback: open cart
            resolved_cart_id = frappe.db.get_value("Cart", {"user": user, "status": "Open"}, "name")

        if not resolved_cart_id:
            frappe.db.rollback(savepoint=savepoint)
            return resp_error("No cart found for this user to finalize payment", 404)

        try:
            cart = frappe.get_doc("Cart", resolved_cart_id)
        except frappe.DoesNotExistError:
            frappe.db.rollback(savepoint=savepoint)
            return resp_error("Cart not found", 404)

        if getattr(cart, "user", None) != user:
            frappe.db.rollback(savepoint=savepoint)
            return resp_error("You are not allowed to access this cart", 403)

        total = float(_validate_cart(cart) or 0)
        if total <= 0:
            frappe.db.rollback(savepoint=savepoint)
            return resp_error("Cart total must be greater than 0", 422)

        cart_items = list(cart.items or [])
        
        # ---------------------------------------------------------------------
        # ✅ بداية التعديل: استخراج نوع الزكاة وتمريره بشكل صحيح
        # ---------------------------------------------------------------------
        first_item = cart_items[0] if cart_items else None
        snapshot_id = first_item.calculation_snapshot if first_item else None
        
        # 1. محاولة جلب النوع من عنصر السلة (المكان الجديد)
        zakat_type = getattr(first_item, "zakat_type", None)
        
        # 2. إذا لم يوجد (بيانات قديمة)، نحاول جلبه من Snapshot
        if not zakat_type and snapshot_id:
            zakat_type = frappe.db.get_value("Calculation Snapshot", snapshot_id, "zakat_type")

        # 1) Create Zakat Record (Open)
        # ملاحظة: نستخدم الـ Keyword Arguments لضمان وصول القيم للحقول الصحيحة
        zakat_record = _create_zakat_record_open(
            user=user, 
            amount=total, 
            zakat_type=zakat_type, # ✅ تم تمرير النوع هنا
            snapshot_id=snapshot_id
        )
        # ---------------------------------------------------------------------

        # 2) Create Zakat Payment Transaction + mark Paid
        reference = gateway_ref or getattr(payment, "transaction_id", None) or payment.name
        _create_zakat_payment_transaction(
            user=user,
            zakat_record_id=zakat_record.name,
            amount=total,
            payment_method=(getattr(payment, "payment_method", None) or "paypal"),
            reference=reference,
        )
        _mark_zakat_record_paid(zakat_record.name, total)

        # 3) Receipt
        order_ref = getattr(zakat_record, "order_number", None) or zakat_record.name
        receipt = _create_receipt(user, total, zakat_record.name, order_ref=order_ref)

        # 4) ✅ STRICT PDF generation (rollback if fails)
        try:
            pdf_url = _ensure_receipt_pdf_or_fail(receipt, zakat_record, user)
        except Exception as e:
            frappe.db.rollback(savepoint=savepoint)
            return resp_error(f"Failed to generate receipt PDF: {str(e)}", 422)

        # Link Receipt back to Payment
        _db_set("Payment", payment.name, {"receipt": receipt.name, "receipt_url": pdf_url})

        # 5) Allocate + checkout cart + items update
        _allocate_payment(payment.name, zakat_record.name, cart_items)

        _db_set("Cart", cart.name, {"status": "Checked Out", "updated_at": now()})

        for it in cart_items:
            _db_set(
                "Cart Item",
                it.name,
                {
                    "amount_paid": float(getattr(it, "amount", 0) or 0),
                    "outstanding_amount": 0,
                    "saved_as_zakat": 1,
                    "zakat_record": zakat_record.name,
                },
            )

        _send_admin_notification(user, total, zakat_record.name)

        # After the payment, create a new cart for the user
        new_cart = frappe.get_doc({
            "doctype": "Cart",
            "user": user,
            "status": "Open",
            "currency": cart.currency,
        })
        new_cart.insert(ignore_permissions=True)
        frappe.db.commit()

        return resp_success(
            {
                "payment_id": payment.name,
                "zakat_record_id": zakat_record.name,
                "status": normalized_status,
                "receipt_id": receipt.name,
                "receipt_url": pdf_url,
                "transaction_id": getattr(payment, "transaction_id", None),
                "new_cart_id": new_cart.name,  # New cart ID
            },
            "Payment confirmed and Zakat processed, new cart created",
        )

    except APIError as e:
        frappe.db.rollback(savepoint=savepoint)
        return resp_error(str(e), getattr(e, "status_code", 422))
    except Exception as e:
        frappe.db.rollback(savepoint=savepoint)

        msg = str(e)
        if "cannot be modified" in msg or _as_validation_error(e):
            return resp_error(msg, 422)

        err = frappe.log_error(frappe.get_traceback(), "Payment Confirm Error")
        ref = getattr(err, "name", None) or str(err)
        return resp_error(f"Internal server error. Error ID: {ref}", 500)
