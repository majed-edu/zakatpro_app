





# zakatpro_app/api/payment.py

# import json
# import frappe
# from frappe.utils.data import now, nowdate
# from frappe.utils import get_url

# from .auth_utils import require_api_key
# from .cart import _validate_cart
# from .utils import resp_error, resp_success, APIError

# from .zakat_receipt import (
#     _ensure_receipt_pdf as _ensure_receipt_pdf_unified,
#     _get_receipt_pdf_attach_fieldname as _get_receipt_pdf_attach_fieldname_unified,
# )

# # ----------------------------
# # Generic helpers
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
#     """
#     لا تسمح بتمرير مفاتيح ليست حقول في DocType (حتى لا ينهار insert/save).
#     """
#     meta = frappe.get_meta(doctype)
#     allowed = {df.fieldname for df in meta.fields} | {"doctype", "name"}
#     clean = {"doctype": doctype}
#     for k, v in (payload or {}).items():
#         if k in allowed:
#             clean[k] = v
#     return clean


# def _normalize_status(status: str) -> str:
#     """
#     توحيد الحالات داخلياً على:
#     Pending / Success / Failed / Refunded
#     """
#     s = (status or "").strip()
#     if not s:
#         return ""
#     low = s.lower()

#     # Success
#     if low in ("success", "succeeded", "successful", "completed", "paid", "ok", "done"):
#         return "Success"

#     # Failed
#     if low in ("failed", "failure", "cancelled", "canceled", "error"):
#         return "Failed"

#     # Pending
#     if low in ("pending", "processing", "in_progress"):
#         return "Pending"

#     # Refunded
#     if low in ("refunded", "refund"):
#         return "Refunded"

#     # Default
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
#     """
#     Update specific fields without doc.save(), only if field exists.
#     """
#     clean = {}
#     for k, v in (values or {}).items():
#         if _has_field(doctype, k):
#             clean[k] = v
#     if not clean:
#         return
#     frappe.db.set_value(doctype, name, clean, update_modified=True)

# # ----------------------------
# # Receipt PDF helpers (strict)
# # ----------------------------

# def _get_receipt_pdf_url(receipt_doc):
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
#         try:
#             receipt_doc.reload()
#         except Exception:
#             pass
#         pdf_url = _get_receipt_pdf_url(receipt_doc)

#     if not pdf_url:
#         raise frappe.ValidationError("Receipt PDF was not generated/attached (pdf_file is empty).")

#     return pdf_url

# # ----------------------------
# # Business helpers
# # ----------------------------

# def _create_zakat_record_open(user, amount, zakat_type=None, nisab=None, snapshot_id=None):
#     """
#     Create aggregated Zakat Record as Open first,
#     then we mark it Paid after success confirmation.
#     """
#     if not _doctype_exists("Zakat Record"):
#         raise APIError("Zakat Record DocType is not installed/configured", 500)

#     payload = {
#         "user": user,
#         "calculation_snapshot": snapshot_id,
#         "zakat_type": zakat_type,
#         "nisab": nisab,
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
#     """
#     Mark Paid without touching zakat_amount.
#     """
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


# def _create_receipt(user, amount, zakat_record_id, order_ref=None):
#     """
#     Create Receipt record (PDF will be generated strictly in payment_confirm).
#     """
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


# def _allocate_payment(payment_id: str, zakat_record_id: str, cart_items):
#     """
#     ✅ FIXED:
#     Payment Allocation يشير إلى Payment.name (وليس transaction_id).
#     Constraint:
#       Must reference EXACTLY ONE target: cart_item XOR zakat_record
#     We'll prefer cart_item if available; otherwise zakat_record only.
#     """
#     if not _doctype_exists("Payment Allocation"):
#         return

#     has_cart_item_field = _has_field("Payment Allocation", "cart_item")
#     has_zakat_record_field = _has_field("Payment Allocation", "zakat_record")

#     for item in list(cart_items or []):
#         amt = float(getattr(item, "amount", 0) or 0)

#         payload = {
#             "payment": payment_id,   # ✅ الصحيح: اسم مستند Payment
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


# def _find_payment_by_gateway_transaction_id(gateway_txn_id: str):
#     """
#     ✅ مهم جداً:
#     إذا جاء transaction_id من بوابة الدفع (مثل TXN-... حالياً)
#     فهو محفوظ في Payment Transaction.transaction_id (Data)
#     وليس في Payment.transaction_id (Link)

#     فنبحث:
#       Payment Transaction where transaction_id == gateway_txn_id
#       ثم نأخذ txn.payment -> Payment
#     """
#     if not gateway_txn_id:
#         return None, None

#     if not _doctype_exists("Payment Transaction") or not _doctype_exists("Payment"):
#         return None, None

#     txn_name = frappe.db.get_value(
#         "Payment Transaction",
#         {"transaction_id": gateway_txn_id},
#         "name"
#     )
#     if not txn_name:
#         return None, None

#     txn = frappe.get_doc("Payment Transaction", txn_name)
#     payment_name = getattr(txn, "payment", None)
#     if not payment_name:
#         return None, txn

#     if not frappe.db.exists("Payment", payment_name):
#         return None, txn

#     payment = frappe.get_doc("Payment", payment_name)
#     return payment, txn


# # ----------------------------
# # API endpoints
# # ----------------------------

# @frappe.whitelist()
# @require_api_key
# def payment_create(cart_id=None, method="manual", idempotency_key=None, metadata=None, **kwargs):
#     """
#     ✅ NOW: Correct internal model (no PayPal dependency)
#     - Create Payment (Pending)
#     - Create Payment Transaction (Pending)
#     - Payment.transaction_id = txn.name (Link)
#     - PaymentTransaction.transaction_id = GATEWAY TX ID (Data) (simulated: TXN-...)
#     - Returns transaction_id (gateway simulated id) for testing
#     """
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

#         if not _doctype_exists("Payment Transaction"):
#             return resp_error("Payment Transaction DocType is not installed/configured", 500)

#         # Idempotency (re-use pending)
#         idem = (idempotency_key or "").strip() or f"{user}:{cart_id}"

#         # If Payment has idempotency_key, re-use existing Pending payment
#         if _has_field("Payment", "idempotency_key"):
#             filters = {"idempotency_key": idem, "user": user, "payment_status": "Pending"}
#             if _has_field("Payment", "cart"):
#                 filters["cart"] = cart_id

#             existing = frappe.db.get_value("Payment", filters, "name")
#             if existing:
#                 p = frappe.get_doc("Payment", existing)

#                 linked_txn_name = getattr(p, "transaction_id", None)
#                 gateway_txn_id = None
#                 if linked_txn_name and frappe.db.exists("Payment Transaction", linked_txn_name):
#                     gateway_txn_id = frappe.db.get_value("Payment Transaction", linked_txn_name, "transaction_id")

#                 return resp_success(
#                     {
#                         "payment_id": p.name,
#                         "payment_transaction_id": linked_txn_name,
#                         "transaction_id": gateway_txn_id,
#                         "amount": getattr(p, "total_amount", None),
#                         "currency": getattr(p, "currency", None),
#                         "status": getattr(p, "payment_status", None),
#                     },
#                     "Payment already initiated",
#                 )

#         # Create Payment Pending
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

#         if _has_field("Payment", "cart"):
#             pay_payload["cart"] = cart_id

#         payment = frappe.get_doc(_filter_payload_by_meta("Payment", pay_payload))
#         payment.insert(ignore_permissions=True)

#         # ✅ PATCH: fill Payment.payment_id (Data) if exists
#         if _has_field("Payment", "payment_id"):
#             _db_set("Payment", payment.name, {"payment_id": payment.name})

#         # Create Payment Transaction Pending
#         gateway_txn_id = f"TXN-{frappe.generate_hash(18)}"  # Simulated external gateway id

#         txn_payload = {
#             "transaction_id": gateway_txn_id,
#             "payment": payment.name,
#             "amount": total,
#             "status": "Pending",
#             "gateway": "SIMULATED",
#             "gateway_ref": gateway_txn_id,
#             "raw_response": _safe_json({"simulated": True}, fallback="{}"),
#             "created_at": now(),
#         }
#         txn = frappe.get_doc(_filter_payload_by_meta("Payment Transaction", txn_payload))
#         txn.insert(ignore_permissions=True)

#         # ✅ IMPORTANT FIX:
#         _db_set("Payment", payment.name, {
#             "transaction_id": txn.name,
#             "gateway_ref": gateway_txn_id,
#             "payment_method": method,
#         })

#         frappe.db.commit()

#         return resp_success(
#             {
#                 "payment_id": payment.name,
#                 "payment_transaction_id": txn.name,
#                 "transaction_id": gateway_txn_id,
#                 "amount": total,
#                 "currency": getattr(cart, "currency", None),
#                 "status": "Pending",
#             },
#             "Payment initiated (Simulation - internal model fixed)",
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
# def payment_confirm(
#     payment_id=None,
#     transaction_id=None,
#     status=None,
#     gateway_ref=None,
#     cart_id=None,
#     **kwargs
# ):
#     """
#     ✅ Payment Confirm - CLEAN FLOW (fixed lookups)
#     """
#     try:
#         user = _get_current_user()
#         if not user or user == "Guest":
#             frappe.db.rollback()
#             return resp_error("Unauthorized", 401)

#         if not status:
#             frappe.db.rollback()
#             return resp_error("status is required", 422)

#         normalized_status = _normalize_status(status)
#         if normalized_status not in ("Success", "Failed", "Pending", "Refunded"):
#             frappe.db.rollback()
#             return resp_error("Invalid status", 422)

#         if not _doctype_exists("Payment") or not _doctype_exists("Payment Transaction"):
#             frappe.db.rollback()
#             return resp_error("Payment/Payment Transaction DocTypes are not installed", 500)

#         payment = None
#         txn = None

#         if payment_id and frappe.db.exists("Payment", payment_id):
#             payment = frappe.get_doc("Payment", payment_id)
#             linked_txn_name = getattr(payment, "transaction_id", None)
#             if linked_txn_name and frappe.db.exists("Payment Transaction", linked_txn_name):
#                 txn = frappe.get_doc("Payment Transaction", linked_txn_name)

#         if not payment:
#             payment_transaction_id = kwargs.get("payment_transaction_id")
#             if payment_transaction_id and frappe.db.exists("Payment Transaction", payment_transaction_id):
#                 txn = frappe.get_doc("Payment Transaction", payment_transaction_id)
#                 payment_name = getattr(txn, "payment", None)
#                 if payment_name and frappe.db.exists("Payment", payment_name):
#                     payment = frappe.get_doc("Payment", payment_name)

#         if not payment and transaction_id:
#             payment, txn = _find_payment_by_gateway_transaction_id(str(transaction_id).strip())

#         if not payment:
#             frappe.db.rollback()
#             return resp_error("Payment not found using given identifiers", 404)

#         if _has_field("Payment", "user") and getattr(payment, "user", None) != user:
#             frappe.db.rollback()
#             return resp_error("You are not allowed to confirm this payment", 403)

#         if getattr(payment, "payment_status", None) == "Success" and getattr(payment, "receipt", None):
#             frappe.db.commit()
#             return resp_success(
#                 {
#                     "payment_id": payment.name,
#                     "status": "Success",
#                     "receipt_id": payment.receipt,
#                     "receipt_url": getattr(payment, "receipt_url", None),
#                     "transaction_id": transaction_id or getattr(payment, "gateway_ref", None),
#                     "payment_transaction_id": getattr(payment, "transaction_id", None),
#                 },
#                 "Already confirmed",
#             )

#         payment_update = {
#             "payment_status": normalized_status,
#             "gateway_ref": gateway_ref or transaction_id or getattr(payment, "gateway_ref", None),
#             "applied_at": now(),
#         }
#         _db_set("Payment", payment.name, payment_update)

#         # ✅ PATCH: fill Payment.payment_id if exists (covers older payments too)
#         if _has_field("Payment", "payment_id"):
#             _db_set("Payment", payment.name, {"payment_id": payment.name})

#         if not txn:
#             linked_txn_name = getattr(payment, "transaction_id", None)
#             if linked_txn_name and frappe.db.exists("Payment Transaction", linked_txn_name):
#                 txn = frappe.get_doc("Payment Transaction", linked_txn_name)

#         if txn:
#             txn_update = {
#                 "status": normalized_status,
#                 "gateway_ref": gateway_ref or transaction_id or getattr(txn, "gateway_ref", None),
#                 "raw_response": _safe_json(
#                     {"status": normalized_status, "gateway_ref": (gateway_ref or transaction_id)},
#                     fallback="{}"
#                 ),
#             }
#             if _has_field("Payment Transaction", "payment_date"):
#                 txn_update["payment_date"] = now()
#             _db_set("Payment Transaction", txn.name, txn_update)

#         if normalized_status != "Success":
#             frappe.db.commit()
#             return resp_success(
#                 {
#                     "payment_id": payment.name,
#                     "status": normalized_status,
#                     "payment_transaction_id": getattr(payment, "transaction_id", None),
#                 },
#                 "Payment updated",
#             )

#         # --- Cart resolution ---
#         resolved_cart_id = (str(cart_id).strip() if cart_id else None)

#         if not resolved_cart_id and _has_field("Payment", "cart"):
#             resolved_cart_id = getattr(payment, "cart", None)

#         if not resolved_cart_id:
#             resolved_cart_id = frappe.db.get_value("Cart", {"user": user, "status": "Open"}, "name")

#         if not resolved_cart_id:
#             frappe.db.rollback()
#             return resp_error("No cart found to finalize", 404)

#         cart = frappe.get_doc("Cart", resolved_cart_id)
#         if getattr(cart, "user", None) != user:
#             frappe.db.rollback()
#             return resp_error("Cart does not belong to user", 403)

#         total = float(_validate_cart(cart) or 0)
#         cart_items = list(cart.items or [])
#         if not cart_items:
#             frappe.db.rollback()
#             return resp_error("Cart is empty", 422)

#         unique_types = sorted(list({
#             (getattr(it, "zakat_type", None) or "").strip()
#             for it in cart_items if getattr(it, "zakat_type", None)
#         }))
#         is_mixed = len(unique_types) > 1

#         first_item = cart_items[0]
#         snapshot_id = getattr(first_item, "calculation_snapshot", None)

#         zakat_type = None
#         if not is_mixed:
#             zakat_type = getattr(first_item, "zakat_type", None)

#         zakat_record = _create_zakat_record_open(
#             user=user,
#             amount=total,
#             zakat_type=zakat_type,
#             snapshot_id=snapshot_id
#         )

#         # Fill items best effort
#         try:
#             zr = frappe.get_doc("Zakat Record", zakat_record.name)

#             if is_mixed and hasattr(zr, "zakat_type"):
#                 zr.zakat_type = None

#             for it in cart_items:
#                 sid = getattr(it, "calculation_snapshot", None)
#                 item_amount = float(getattr(it, "amount", 0) or 0)

#                 asset_value = None
#                 raw_json = {
#                     "cart_item_id": getattr(it, "name", None),
#                     "snapshot_id": sid,
#                     "zakat_type": getattr(it, "zakat_type", None),
#                     "amount": item_amount,
#                     "currency": getattr(it, "currency", None),
#                 }

#                 try:
#                     if sid and frappe.db.exists("Calculation Snapshot", sid):
#                         snap = frappe.get_doc("Calculation Snapshot", sid)
#                         snap_data = json.loads(getattr(snap, "snapshot_data", "{}") or "{}")
#                         asset_value = float(snap_data.get("total_value") or 0)
#                         raw_json["snapshot"] = snap_data
#                 except Exception:
#                     pass

#                 zr.append("items", {
#                     "zakat_type": getattr(it, "zakat_type", None),
#                     "description": getattr(it, "item_title", None) or "Zakat Item",
#                     "amount": item_amount,
#                     "asset_value": asset_value,
#                     "item_data": json.dumps(raw_json, ensure_ascii=False),
#                 })

#             zr.save(ignore_permissions=True)

#         except Exception:
#             frappe.log_error(frappe.get_traceback(), "Fill Zakat Record Items Failed")

#         _mark_zakat_record_paid(zakat_record.name, total)

#         # Receipt + PDF strict
#         order_ref = getattr(zakat_record, "order_number", None) or zakat_record.name
#         receipt = _create_receipt(user, total, zakat_record.name, order_ref=order_ref)

#         try:
#             pdf_url = _ensure_receipt_pdf_or_fail(receipt, zakat_record, user)
#         except Exception as e:
#             frappe.db.rollback()
#             return resp_error(f"PDF Error: {str(e)}", 422)

#         _db_set("Payment", payment.name, {"receipt": receipt.name, "receipt_url": pdf_url})

#         # ✅ PATCH: link Payment Transaction -> Zakat Record + Receipt (so it won't stay empty)
#         if txn:
#             _db_set("Payment Transaction", txn.name, {
#                 "zakat_record": zakat_record.name,
#                 "receipt": receipt.name,
#                 "payment_id": payment.name,   # field exists in your json
#             })

#         _allocate_payment(payment.name, zakat_record.name, cart_items)
#         _db_set("Cart", cart.name, {"status": "Checked Out", "updated_at": now()})

#         for it in cart_items:
#             _db_set("Cart Item", it.name, {
#                 "amount_paid": float(getattr(it, "amount", 0) or 0),
#                 "outstanding_amount": 0,
#                 "saved_as_zakat": 1,
#                 "zakat_record": zakat_record.name,
#             })

#         _send_admin_notification(user, total, zakat_record.name)

#         new_cart = frappe.get_doc({
#             "doctype": "Cart",
#             "user": user,
#             "status": "Open",
#             "currency": cart.currency,
#         })
#         new_cart.insert(ignore_permissions=True)

#         frappe.db.commit()

#         return resp_success(
#             {
#                 "payment_id": payment.name,
#                 "payment_transaction_id": getattr(payment, "transaction_id", None),
#                 "zakat_record_id": zakat_record.name,
#                 "status": "Success",
#                 "receipt_id": receipt.name,
#                 "receipt_url": pdf_url,
#                 "transaction_id": transaction_id or gateway_ref or getattr(payment, "gateway_ref", None),
#                 "new_cart_id": new_cart.name,
#                 "amount": total,
#             },
#             "Payment confirmed successfully",
#         )

#     except APIError as e:
#         frappe.db.rollback()
#         return resp_error(str(e), getattr(e, "status_code", 422))
#     except Exception:
#         frappe.db.rollback()
#         frappe.log_error(frappe.get_traceback(), "Payment Confirm Error")
#         return resp_error("Internal server error", 500)


# @frappe.whitelist(allow_guest=True)
# def handle_payment_return(transaction_id=None, status="Success", **kwargs):
#     """
#     (اختياري - محاكاة قديمة)
#     """
#     if not transaction_id:
#         transaction_id = kwargs.get("token") or kwargs.get("paymentId")

#     if not transaction_id:
#         return "Error: Transaction ID is missing."

#     app_deep_link = f"zakat3://payment-callback?transaction_id={transaction_id}&status={status}"

#     frappe.local.response["type"] = "redirect"
#     frappe.local.response["location"] = app_deep_link


























# zakatpro_app/api/payment.py
# Hardened & Strict API Endpoints (method lock, input validation, rate limit, race-condition guard)

import json
import re
import frappe
from frappe.utils.data import now, nowdate

from .auth_utils import require_api_key
from .cart import _validate_cart
from .utils import resp_error, resp_success, APIError

from .zakat_receipt import (
    _ensure_receipt_pdf as _ensure_receipt_pdf_unified,
    _get_receipt_pdf_attach_fieldname as _get_receipt_pdf_attach_fieldname_unified,
)

# -----------------------------------------------------------------------------
# Security constants
# -----------------------------------------------------------------------------

_ALLOWED_PAYMENT_METHODS = {"manual", "simulated"}  # keep tight; expand explicitly if needed
_ALLOWED_CONFIRM_STATUS = {"Success", "Failed", "Pending", "Refunded"}

_DOCNAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9\-\_\.]{0,139}$")
_GATEWAY_TXN_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9\-\_]{0,80}$")  # e.g. TXN-xxxx

_MAX_STR = 2000
_MAX_JSON = 20_000

# Rate limit (simple, adjustable)
_RATE_LIMIT_WINDOW_SEC = 30
_RATE_LIMIT_MAX_CALLS_CREATE = 20
_RATE_LIMIT_MAX_CALLS_CONFIRM = 30
_RATE_LIMIT_MAX_CALLS_RETURN = 60


# -----------------------------------------------------------------------------
# Generic helpers
# -----------------------------------------------------------------------------

def _get_current_user():
    return getattr(frappe.local, "request_user", None) or frappe.session.user


def _request_method() -> str:
    try:
        req = getattr(frappe.local, "request", None)
        if req and hasattr(req, "method"):
            return (req.method or "").upper()
    except Exception:
        pass
    # Fallback
    return ""


def _enforce_http_method(allowed_methods):
    """
    Defense in depth: even if whitelist methods exist, enforce at runtime.
    """
    m = _request_method()
    if m and allowed_methods and m not in allowed_methods:
        raise frappe.PermissionError(f"Method {m} not allowed")


def _get_client_ip() -> str:
    try:
        req = getattr(frappe.local, "request", None)
        if req:
            # common reverse-proxy header (best effort)
            fwd = req.headers.get("X-Forwarded-For")
            if fwd:
                return fwd.split(",")[0].strip()[:80]
            real = req.headers.get("X-Real-IP")
            if real:
                return real.strip()[:80]
            if hasattr(req, "remote_addr") and req.remote_addr:
                return str(req.remote_addr)[:80]
    except Exception:
        pass
    return "unknown"


def _rate_limit(key: str, max_calls: int, window_sec: int):
    """
    Simple sliding window using frappe.cache() counters.
    Not a silver bullet, but effective vs brute force/abuse.
    """
    try:
        cache = frappe.cache()
        k = f"zakat_api_rl:{key}"
        cur = cache.incr(k)
        if cur == 1:
            cache.expire(k, window_sec)
        if cur > max_calls:
            raise frappe.ThrottledError("Too many requests. Please retry later.")
    except frappe.ThrottledError:
        raise
    except Exception:
        # if cache not available, do not hard-fail the payment flow
        return


def _clean_str(v, *, max_len=200, allow_empty=False) -> str:
    if v is None:
        return "" if allow_empty else ""
    s = str(v).strip()
    if not s and not allow_empty:
        return ""
    if len(s) > max_len:
        s = s[:max_len]
    return s


def _validate_docname(value: str, field: str) -> str:
    s = _clean_str(value, max_len=140)
    if not s:
        raise frappe.ValidationError(f"{field} is required")
    if not _DOCNAME_RE.match(s):
        raise frappe.ValidationError(f"Invalid {field}")
    return s


def _validate_gateway_txn(value: str, field: str) -> str:
    s = _clean_str(value, max_len=81)
    if not s:
        raise frappe.ValidationError(f"{field} is required")
    if not _GATEWAY_TXN_RE.match(s):
        raise frappe.ValidationError(f"Invalid {field}")
    return s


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
    """
    Allow only DocType fields (prevents insert/save failures & prevents payload injection).
    """
    meta = frappe.get_meta(doctype)
    allowed = {df.fieldname for df in meta.fields} | {"doctype", "name"}
    clean = {"doctype": doctype}
    for k, v in (payload or {}).items():
        if k in allowed:
            clean[k] = v
    return clean


def _safe_json(value, fallback="{}") -> str:
    """
    Force JSON string with size limits.
    """
    if value is None:
        return fallback
    if isinstance(value, str):
        v = value.strip()
        if not v:
            return fallback
        if len(v) > _MAX_JSON:
            return fallback
        try:
            json.loads(v)
            return v
        except Exception:
            return fallback
    try:
        s = json.dumps(value, ensure_ascii=False)
        if len(s) > _MAX_JSON:
            return fallback
        return s
    except Exception:
        return fallback


def _normalize_status(status: str) -> str:
    s = (status or "").strip()
    if not s:
        return ""
    low = s.lower()

    if low in ("success", "succeeded", "successful", "completed", "paid", "ok", "done"):
        return "Success"
    if low in ("failed", "failure", "cancelled", "canceled", "error"):
        return "Failed"
    if low in ("pending", "processing", "in_progress"):
        return "Pending"
    if low in ("refunded", "refund"):
        return "Refunded"

    return s


def _as_validation_error(e: Exception) -> bool:
    name = e.__class__.__name__
    return ("ValidationError" in name) or ("MandatoryError" in name) or ("LinkValidationError" in name)


def _db_set(doctype: str, name: str, values: dict):
    """
    Update specific fields without doc.save(), only if field exists.
    """
    clean = {}
    for k, v in (values or {}).items():
        if _has_field(doctype, k):
            clean[k] = v
    if not clean:
        return
    frappe.db.set_value(doctype, name, clean, update_modified=True)


def _reject_unknown_params(allowed: set, provided: dict):
    """
    Reject unexpected parameters to reduce attack surface.
    """
    unknown = [k for k in (provided or {}).keys() if k not in allowed]
    if unknown:
        raise frappe.ValidationError(f"Unknown parameters: {', '.join(sorted(unknown)[:10])}")


# -----------------------------------------------------------------------------
# Receipt PDF helpers (strict)
# -----------------------------------------------------------------------------

def _get_receipt_pdf_url(receipt_doc):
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
    STRICT: must generate and attach pdf or raise ValidationError (422).
    """
    info = _ensure_receipt_pdf_unified(receipt_doc, zakat_doc, user)
    pdf_url = (info or {}).get("pdf_url")

    if not pdf_url:
        try:
            receipt_doc.reload()
        except Exception:
            pass
        pdf_url = _get_receipt_pdf_url(receipt_doc)

    if not pdf_url:
        raise frappe.ValidationError("Receipt PDF was not generated/attached (pdf_file is empty).")

    return pdf_url


# -----------------------------------------------------------------------------
# Business helpers
# -----------------------------------------------------------------------------

def _create_zakat_record_open(user, amount, zakat_type=None, nisab=None, snapshot_id=None):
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


def _create_receipt(user, amount, zakat_record_id, order_ref=None):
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


def _allocate_payment(payment_id: str, zakat_record_id: str, cart_items):
    if not _doctype_exists("Payment Allocation"):
        return

    has_cart_item_field = _has_field("Payment Allocation", "cart_item")
    has_zakat_record_field = _has_field("Payment Allocation", "zakat_record")

    for item in list(cart_items or []):
        amt = float(getattr(item, "amount", 0) or 0)

        payload = {
            "payment": payment_id,  # Payment.name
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
    """
    Optional admin notification:
    - If DocType is missing, do NOT throw.
    - Just log and continue (payments must not fail بسبب إشعار).
    """
    try:
        # بعض الأنظمة تسميه "Admin Notification" بمسافة
        if frappe.db.exists("DocType", "AdminNotification"):
            doctype_name = "AdminNotification"
        elif frappe.db.exists("DocType", "Admin Notification"):
            doctype_name = "Admin Notification"
        else:
            frappe.log_error("AdminNotification DocType not found (ignored)", "AdminNotification Missing")
            return

        doc = frappe.new_doc(doctype_name)
        doc.title = "New Zakat Payment"
        doc.message = f"User {user} paid {amount} YER"
        if hasattr(doc, "notification_type"):
            doc.notification_type = "payment"
        if hasattr(doc, "zakat_record"):
            doc.zakat_record = zakat_record_id
        if hasattr(doc, "created_at"):
            doc.created_at = now()

        doc.insert(ignore_permissions=True)

    except Exception:
        # لا توقف الدفع لأي سبب هنا
        frappe.log_error(frappe.get_traceback(), "AdminNotification Create Failed (ignored)")
        return


def _find_payment_by_gateway_transaction_id(gateway_txn_id: str):
    if not gateway_txn_id:
        return None, None

    if not _doctype_exists("Payment Transaction") or not _doctype_exists("Payment"):
        return None, None

    txn_name = frappe.db.get_value(
        "Payment Transaction",
        {"transaction_id": gateway_txn_id},
        "name"
    )
    if not txn_name:
        return None, None

    txn = frappe.get_doc("Payment Transaction", txn_name)
    payment_name = getattr(txn, "payment", None)
    if not payment_name:
        return None, txn

    if not frappe.db.exists("Payment", payment_name):
        return None, txn

    payment = frappe.get_doc("Payment", payment_name)
    return payment, txn


def _finalize_success_payment(
    *,
    user: str,
    payment,
    txn=None,
    cart_id: str | None = None,
    gateway_transaction_id: str | None = None,
    gateway_payload: dict | None = None,
):
    """
    INTERNAL (NOT API):
    Finalize a successful payment using the SAME logic used by payment_confirm.
    - Updates Payment + Payment Transaction (Success)
    - Finalizes cart -> Zakat Record + Receipt + PDF
    - Checks out old cart + opens a new one
    """

    # -------------------------
    # Resolve Cart (Payment has no 'cart' in your DocType)
    # -------------------------
    resolved_cart_id = (str(cart_id).strip() if cart_id else None)

    if not resolved_cart_id:
        # Try from Payment.metadata
        try:
            meta_raw = getattr(payment, "metadata", None)
            meta_obj = json.loads(meta_raw) if isinstance(meta_raw, str) and meta_raw.strip() else {}
            if isinstance(meta_obj, dict):
                resolved_cart_id = (meta_obj.get("cart_id") or meta_obj.get("cart") or "").strip() or None
        except Exception:
            resolved_cart_id = None

    if not resolved_cart_id:
        # last resort: user's open cart
        resolved_cart_id = frappe.db.get_value("Cart", {"user": user, "status": "Open"}, "name")

    if not resolved_cart_id:
        frappe.db.rollback()
        return resp_error("No cart found to finalize", 404)

    resolved_cart_id = _validate_docname(resolved_cart_id, "cart_id")

    cart = frappe.get_doc("Cart", resolved_cart_id)
    if getattr(cart, "user", None) != user:
        frappe.db.rollback()
        return resp_error("Cart does not belong to user", 403)

    total = float(_validate_cart(cart) or 0)
    if total <= 0:
        frappe.db.rollback()
        return resp_error("Cart total must be greater than 0", 422)

    # Cart items (your Cart has field 'items')
    cart_items = list(getattr(cart, "items", []) or [])
    if not cart_items:
        frappe.db.rollback()
        return resp_error("Cart is empty", 422)

    # -------------------------
    # Create NEW Zakat Record from cart (aggregated)
    # -------------------------
    unique_types = sorted(list({
        (getattr(it, "zakat_type", None) or "").strip()
        for it in cart_items if getattr(it, "zakat_type", None)
    }))
    is_mixed = len(unique_types) > 1

    first_item = cart_items[0]
    snapshot_id = getattr(first_item, "calculation_snapshot", None)

    zakat_type = None
    if not is_mixed:
        zakat_type = getattr(first_item, "zakat_type", None)

    zakat_record = _create_zakat_record_open(
        user=user,
        amount=total,
        zakat_type=zakat_type,
        snapshot_id=snapshot_id
    )

    # Fill Zakat Record items (best effort)
    try:
        zr = frappe.get_doc("Zakat Record", zakat_record.name)

        if is_mixed and hasattr(zr, "zakat_type"):
            zr.zakat_type = None

        for it in cart_items:
            sid = getattr(it, "calculation_snapshot", None)
            item_amount = float(getattr(it, "amount", 0) or 0)

            asset_value = None
            raw_json = {
                "cart_item_id": getattr(it, "name", None),
                "snapshot_id": sid,
                "zakat_type": getattr(it, "zakat_type", None),
                "amount": item_amount,
                "currency": getattr(it, "currency", None),
            }

            try:
                if sid and frappe.db.exists("Calculation Snapshot", sid):
                    snap = frappe.get_doc("Calculation Snapshot", sid)
                    snap_data = json.loads(getattr(snap, "snapshot_data", "{}") or "{}")
                    asset_value = float(snap_data.get("total_value") or 0)
                    raw_json["snapshot"] = snap_data
            except Exception:
                pass

            zr.append("items", {
                "zakat_type": getattr(it, "zakat_type", None),
                "description": getattr(it, "item_title", None) or "Zakat Item",
                "amount": item_amount,
                "asset_value": asset_value,
                "item_data": json.dumps(raw_json, ensure_ascii=False)[:_MAX_JSON],
            })

        zr.save(ignore_permissions=True)
    except Exception:
        frappe.log_error(frappe.get_traceback(), "Fill Zakat Record Items Failed")

    _mark_zakat_record_paid(zakat_record.name, total)

    # -------------------------
    # Receipt + PDF strict
    # -------------------------
    order_ref = getattr(zakat_record, "order_number", None) or zakat_record.name
    receipt = _create_receipt(user, total, zakat_record.name, order_ref=order_ref)

    pdf_url = _ensure_receipt_pdf_or_fail(receipt, zakat_record, user)

    _db_set("Payment", payment.name, {"receipt": receipt.name, "receipt_url": pdf_url})

    # -------------------------
    # Update / create Payment Transaction
    # -------------------------
    if not txn and _doctype_exists("Payment Transaction"):
        # Try load linked txn via Payment.transaction_id (Link -> PTX)
        linked_txn_name = getattr(payment, "transaction_id", None)
        if linked_txn_name and frappe.db.exists("Payment Transaction", linked_txn_name):
            txn = frappe.get_doc("Payment Transaction", linked_txn_name)

    if not txn and _doctype_exists("Payment Transaction"):
        # Create pending PTX if missing (rare but safe)
        txn_payload = {
            "transaction_id": f"TXN-{frappe.generate_hash(18)}",
            "payment": payment.name,
            "amount": total,
            "status": "Pending",
            "gateway": "Stripe",
            "raw_response": _safe_json({"created_by_finalize": True}, fallback="{}"),
            "created_at": now(),
        }
        txn = frappe.get_doc(_filter_payload_by_meta("Payment Transaction", txn_payload))
        txn.insert(ignore_permissions=True)
        _db_set("Payment", payment.name, {"transaction_id": txn.name})

    if txn:
        txn_update = {
            "status": "Success",
            "raw_response": _safe_json(gateway_payload or {}, fallback="{}"),
            "zakat_record": zakat_record.name,
            "receipt": receipt.name,
            "payment": payment.name,
            "gateway": getattr(txn, "gateway", None) or "Stripe",
        }

        # IMPORTANT:
        # your PTX DocType (as you shared) does NOT have gateway_ref/payment_date fields,
        # so we only set fields that exist using _db_set (it already checks _has_field).
        _db_set("Payment Transaction", txn.name, txn_update)

        # Important: set PTX.transaction_id to Stripe PaymentIntent if provided (unique field)
        if gateway_transaction_id:
            _db_set("Payment Transaction", txn.name, {"transaction_id": gateway_transaction_id})

    # -------------------------
    # Allocation + cart checkout + new cart
    # -------------------------
    _allocate_payment(payment.name, zakat_record.name, cart_items)

    _db_set("Cart", cart.name, {"status": "Checked Out", "updated_at": now()})

    for it in cart_items:
        _db_set("Cart Item", it.name, {
            "amount_paid": float(getattr(it, "amount", 0) or 0),
            "outstanding_amount": 0,
            "saved_as_zakat": 1,
            "zakat_record": zakat_record.name,
        })

    _send_admin_notification(user, total, zakat_record.name)

    new_cart = frappe.get_doc({
        "doctype": "Cart",
        "user": user,
        "status": "Open",
        "currency": cart.currency,
    })
    if _has_field("Cart", "created_at"):
        new_cart.created_at = now()
    if _has_field("Cart", "updated_at"):
        new_cart.updated_at = now()
    new_cart.insert(ignore_permissions=True)

    return {
        "zakat_record_id": zakat_record.name,
        "receipt_id": receipt.name,
        "receipt_url": pdf_url,
        "new_cart_id": new_cart.name,
        "amount": total,
    }


# -----------------------------------------------------------------------------
# API endpoints (STRICT METHODS)
# -----------------------------------------------------------------------------

@frappe.whitelist(methods=["POST"])
@require_api_key
def payment_create(cart_id=None, method="manual", idempotency_key=None, metadata=None, **kwargs):
    """
    Secure Payment Create:
    - POST only
    - Strict input validation
    - Reject unknown params
    - Rate limiting
    - Idempotency
    """
    try:
        _enforce_http_method({"POST"})

        user = _get_current_user()
        if not user or user == "Guest":
            return resp_error("Unauthorized: missing or invalid API credentials", 401)

        ip = _get_client_ip()
        _rate_limit(f"create:{user}:{ip}", _RATE_LIMIT_MAX_CALLS_CREATE, _RATE_LIMIT_WINDOW_SEC)

        allowed_params = {"cart_id", "method", "idempotency_key", "metadata"}
        # kwargs may include framework-injected keys; reject only if meaningful
        if kwargs:
            _reject_unknown_params(allowed_params, {**kwargs})

        cart_id = _validate_docname(cart_id, "cart_id")

        method = _clean_str(method, max_len=32)
        if not method:
            method = "manual"
        if method not in _ALLOWED_PAYMENT_METHODS:
            return resp_error("Invalid payment method", 422)

        if not _doctype_exists("Cart"):
            return resp_error("Cart DocType is not installed/configured", 500)

        try:
            cart = frappe.get_doc("Cart", cart_id)
        except frappe.DoesNotExistError:
            return resp_error("Cart not found", 404)

        if getattr(cart, "user", None) != user:
            return resp_error("You are not allowed to access this cart", 403)

        total = float(_validate_cart(cart) or 0)
        if total <= 0:
            return resp_error("Cart total must be greater than 0", 422)

        if not _doctype_exists("Payment"):
            return resp_error("Payment DocType is not installed/configured", 500)

        if not _doctype_exists("Payment Transaction"):
            return resp_error("Payment Transaction DocType is not installed/configured", 500)

        # Idempotency (tight)
        idem = _clean_str(idempotency_key, max_len=200, allow_empty=True) or f"{user}:{cart_id}"

        # Reuse existing Pending payment if supported
        if _has_field("Payment", "idempotency_key"):
            filters = {"idempotency_key": idem, "user": user, "payment_status": "Pending"}
            if _has_field("Payment", "cart"):
                filters["cart"] = cart_id

            existing = frappe.db.get_value("Payment", filters, "name")
            if existing:
                p = frappe.get_doc("Payment", existing)
                linked_txn_name = getattr(p, "transaction_id", None)

                gateway_txn_id = None
                if linked_txn_name and frappe.db.exists("Payment Transaction", linked_txn_name):
                    gateway_txn_id = frappe.db.get_value("Payment Transaction", linked_txn_name, "transaction_id")

                return resp_success(
                    {
                        "payment_id": p.name,
                        "payment_transaction_id": linked_txn_name,
                        "transaction_id": gateway_txn_id,
                        "amount": getattr(p, "total_amount", None),
                        "currency": getattr(p, "currency", None),
                        "status": getattr(p, "payment_status", None),
                    },
                    "Payment already initiated",
                )

        # Create Payment Pending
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

        payment = frappe.get_doc(_filter_payload_by_meta("Payment", pay_payload))
        payment.insert(ignore_permissions=True)

        # fill Payment.payment_id if exists
        if _has_field("Payment", "payment_id"):
            _db_set("Payment", payment.name, {"payment_id": payment.name})

        # Create Payment Transaction Pending
        gateway_txn_id = f"TXN-{frappe.generate_hash(18)}"

        txn_payload = {
            "transaction_id": gateway_txn_id,
            "payment": payment.name,
            "amount": total,
            "status": "Pending",
            "gateway": "SIMULATED",
            "gateway_ref": gateway_txn_id,
            "raw_response": _safe_json({"simulated": True}, fallback="{}"),
            "created_at": now(),
        }
        txn = frappe.get_doc(_filter_payload_by_meta("Payment Transaction", txn_payload))
        txn.insert(ignore_permissions=True)

        _db_set("Payment", payment.name, {
            "transaction_id": txn.name,
            "gateway_ref": gateway_txn_id,
            "payment_method": method,
        })

        frappe.db.commit()

        return resp_success(
            {
                "payment_id": payment.name,
                "payment_transaction_id": txn.name,
                "transaction_id": gateway_txn_id,
                "amount": total,
                "currency": getattr(cart, "currency", None),
                "status": "Pending",
            },
            "Payment initiated",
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
        err = frappe.log_error(frappe.get_traceback(), "Payment Create Error")
        ref = getattr(err, "name", None) or str(err)
        return resp_error(f"Internal server error. Error ID: {ref}", 500)



@frappe.whitelist(methods=["POST"])
@require_api_key
def payment_confirm(
    payment_id=None,
    transaction_id=None,      # gateway txn id (Stripe: pi_... or similar)
    status=None,
    gateway_ref=None,         # optional gateway reference
    cart_id=None,
    **kwargs
):
    """
    Payment Confirm (Stripe-compatible, DocType-compatible):
    - POST only
    - Validates status + ids
    - Finds Payment by: payment_id OR by Payment.gateway_ref (session id) OR by PTX.transaction_id
    - Idempotent: if already Success + receipt => returns success
    - On Success: finalize cart -> Zakat Record + Receipt + PDF + allocations
      then checkout old cart and create NEW Open cart (never reopen paid cart)
    """
    try:
        user = _get_current_user()
        if not user or user == "Guest":
            frappe.db.rollback()
            return resp_error("Unauthorized", 401)

        # Basic required fields
        if not status:
            frappe.db.rollback()
            return resp_error("status is required", 422)

        normalized_status = _normalize_status(status)

        # -------------------------
        # Lookup Payment
        # -------------------------
        payment = None
        txn = None

        # 1) Direct payment_id
        if payment_id and frappe.db.exists("Payment", payment_id):
            payment = frappe.get_doc("Payment", payment_id)

        # 2) If not found and gateway_ref provided: try match Payment.gateway_ref (Stripe session id)
        if not payment and gateway_ref:
            p_name = frappe.db.get_value("Payment", {"gateway_ref": gateway_ref}, "name")
            if p_name:
                payment = frappe.get_doc("Payment", p_name)

        # 3) If not found and transaction_id provided:
        #    - maybe Payment.gateway_ref == transaction_id (depends on your flow)
        #    - or find PTX by PTX.transaction_id then load its payment
        if not payment and transaction_id:
            p_name = frappe.db.get_value("Payment", {"gateway_ref": transaction_id}, "name")
            if p_name:
                payment = frappe.get_doc("Payment", p_name)
            else:
                ptx_name = frappe.db.get_value("Payment Transaction", {"transaction_id": transaction_id}, "name")
                if ptx_name:
                    txn = frappe.get_doc("Payment Transaction", ptx_name)
                    p_name = getattr(txn, "payment", None)
                    if p_name and frappe.db.exists("Payment", p_name):
                        payment = frappe.get_doc("Payment", p_name)

        if not payment:
            frappe.db.rollback()
            return resp_error("Payment not found using given identifiers", 404)

        # Ownership check
        if _has_field("Payment", "user") and getattr(payment, "user", None) != user:
            frappe.db.rollback()
            return resp_error("You are not allowed to confirm this payment", 403)

        # Row lock (best effort)
        try:
            frappe.db.sql("SELECT name FROM `tabPayment` WHERE name=%s FOR UPDATE", (payment.name,))
        except Exception:
            pass

        # Idempotency: already confirmed
        if getattr(payment, "payment_status", None) == "Success" and getattr(payment, "receipt", None):
            frappe.db.commit()
            return resp_success(
                {
                    "payment_id": payment.name,
                    "status": "Success",
                    "receipt_id": payment.receipt,
                    "receipt_url": getattr(payment, "receipt_url", None),
                    "gateway_ref": getattr(payment, "gateway_ref", None),
                    "payment_transaction_id": getattr(payment, "transaction_id", None),
                },
                "Already confirmed",
            )

        # Load linked PTX if exists (Payment.transaction_id is Link -> Payment Transaction)
        if not txn:
            linked_txn_name = getattr(payment, "transaction_id", None)
            if linked_txn_name and frappe.db.exists("Payment Transaction", linked_txn_name):
                txn = frappe.get_doc("Payment Transaction", linked_txn_name)

        # Update Payment status (always)
        resolved_gateway_ref = (gateway_ref or transaction_id or getattr(payment, "gateway_ref", None))
        _db_set("Payment", payment.name, {
            "payment_status": normalized_status,
            "gateway_ref": resolved_gateway_ref,
            "applied_at": now(),
        })

        # Update PTX status if already linked
        if txn:
            _db_set("Payment Transaction", txn.name, {
                "status": normalized_status,
                "raw_response": _safe_json(
                    {"status": normalized_status, "gateway_ref": resolved_gateway_ref},
                    fallback="{}",
                ),
            })

        # Non-success: stop safely
        if normalized_status != "Success":
            frappe.db.commit()
            return resp_success(
                {
                    "payment_id": payment.name,
                    "status": normalized_status,
                    "payment_transaction_id": getattr(payment, "transaction_id", None),
                },
                "Payment updated",
            )

        # Success -> finalize using shared core
        gateway_txn_id = transaction_id or gateway_ref or getattr(payment, "gateway_ref", None)

        final_info = _finalize_success_payment(
            user=user,
            payment=payment,
            txn=txn,
            cart_id=cart_id,
            gateway_transaction_id=gateway_txn_id,
            gateway_payload={"status": "Success", "gateway_txn_id": gateway_txn_id},
        )

        # If finalize returned an error dict (resp_error), pass it through
        if isinstance(final_info, dict) and final_info.get("status") == "error":
            # finalize already did rollback
            return final_info

        # Ensure Payment is Success (final)
        _db_set("Payment", payment.name, {
            "payment_status": "Success",
            "gateway_ref": gateway_txn_id,
            "applied_at": now(),
        })

        frappe.db.commit()

        return resp_success(
            {
                "payment_id": payment.name,
                "payment_transaction_id": getattr(payment, "transaction_id", None),
                "zakat_record_id": final_info.get("zakat_record_id"),
                "status": "Success",
                "receipt_id": final_info.get("receipt_id"),
                "receipt_url": final_info.get("receipt_url"),
                "transaction_id": gateway_txn_id,
                "new_cart_id": final_info.get("new_cart_id"),
                "amount": final_info.get("amount"),
            },
            "Payment confirmed successfully",
        )

    except APIError as e:
        frappe.db.rollback()
        return resp_error(str(e), getattr(e, "status_code", 422))
    except Exception as e:
        frappe.db.rollback()
        if _as_validation_error(e):
            return resp_error(str(e), 422)
        frappe.log_error(frappe.get_traceback(), "Payment Confirm Error")
        return resp_error("Internal server error", 500)





@frappe.whitelist(allow_guest=True, methods=["GET"])
def handle_payment_return(transaction_id=None, status="Success", **kwargs):
    """
    Public redirect endpoint (GET only).
    Hardened:
      - strict input validation
      - allowed status normalization
      - fixed deep link scheme (no open redirect)
      - rate limiting by IP
    """
    try:
        _enforce_http_method({"GET"})

        ip = _get_client_ip()
        _rate_limit(f"return:{ip}", _RATE_LIMIT_MAX_CALLS_RETURN, _RATE_LIMIT_WINDOW_SEC)

        # Accept fallback legacy keys
        if not transaction_id:
            transaction_id = kwargs.get("token") or kwargs.get("paymentId")

        if not transaction_id:
            return "Error: Transaction ID is missing."

        tx = _validate_gateway_txn(transaction_id, "transaction_id")

        st = _normalize_status(status)
        if st not in _ALLOWED_CONFIRM_STATUS:
            st = "Pending"

        # Fixed deep-link only
        app_deep_link = f"zakat3://payment-callback?transaction_id={tx}&status={st}"

        frappe.local.response["type"] = "redirect"
        frappe.local.response["location"] = app_deep_link
        return

    except frappe.ThrottledError:
        return "Error: Too many requests. Please retry later."
    except Exception:
        frappe.log_error(frappe.get_traceback(), "handle_payment_return Error")
        return "Error: Something went wrong."



# import json                 # للتعامل مع JSON: تحويل dict <-> string، والتحقق من صحة JSON
# import re                   # لاستخدام Regular Expressions للتحقق من أن المدخلات بصيغة آمنة
# import frappe               # إطار عمل Frappe: الوصول لقاعدة البيانات والوثائق والطلب الحالي
# from frappe.utils.data import now, nowdate  # now() وقت/تاريخ كامل، nowdate() تاريخ فقط

# from .auth_utils import require_api_key     # ديكوريتر/وظيفة: تفرض API Key وتحدد المستخدم
# from .cart import _validate_cart            # وظيفة تتحقق من السلة وتحسب الإجمالي بطريقة موثوقة
# from .utils import resp_error, resp_success, APIError  # توحيد شكل الاستجابة + خطأ مخصص

# from .zakat_receipt import (                # استيراد وظائف توليد/تحديد ملف PDF للإيصال
#     _ensure_receipt_pdf as _ensure_receipt_pdf_unified,                 # توليد PDF وإرفاقه
#     _get_receipt_pdf_attach_fieldname as _get_receipt_pdf_attach_fieldname_unified,  # اسم حقل PDF في Receipt
# )


# # داخل payment.py (أعلى الملف)
# from frappe.exceptions import ThrottledError

# # -----------------------------------------------------------------
# # Rate limit (simple, adjustable)
# # -----------------------------------------------------------------
# def _rate_limit(key: str, max_calls: int, window_sec: int):
#     """
#     Simple sliding window using frappe.cache() counters.
#     Not a silver bullet, but effective vs brute force/abuse.
#     """
#     try:
#         cache = frappe.cache()
#         k = f"zakat_api_rl:{key}"
#         cur = cache.incr(k)
#         if cur == 1:
#             cache.expire(k, window_sec)
#         if cur > max_calls:
#             # ✅ استخدم الاستثناء الصحيح في نسختك من Frappe
#             raise ThrottledError("Too many requests. Please retry later.")
#     except ThrottledError:
#         raise
#     except Exception:
#         # if cache not available, do not hard-fail the payment flow
#         return


# def _reject_unknown_params(allowed: set, provided: dict):
#     """
#     العربية: رفض أي باراميترات غير متوقعة لتقليل مساحة الهجوم (Attack Surface).
#     ملاحظة مهمة: Frappe يضيف مفاتيح داخلية تلقائيًا مثل cmd، لذلك يتم تجاهلها.
#     """
#     # مفاتيح يضيفها Frappe/الـ framework تلقائيًا ولا يجب اعتبارها هجوم
#     framework_keys = {
#         "cmd", "_", "doctype", "name", "doc", "data", "ignore_permissions",
#         "run_method", "csrf_token"
#     }

#     provided = dict(provided or {})
#     for k in list(provided.keys()):
#         if k in framework_keys:
#             provided.pop(k, None)

#     unknown = [k for k in provided.keys() if k not in (allowed or set())]
#     if unknown:
#         raise frappe.ValidationError(f"Unknown parameters: {', '.join(sorted(unknown)[:10])}")


# # -----------------------------------------------------------------------------
# # Security constants
# # -----------------------------------------------------------------------------

# _ALLOWED_PAYMENT_METHODS = {"manual", "simulated"}  # طرق دفع مسموحة فقط (تقليل سطح الهجوم)
# _ALLOWED_CONFIRM_STATUS = {"Success", "Failed", "Pending", "Refunded"}  # حالات مسموحة للـ status

# # Regex للتحقق من اسم DocType/Docname (مثل Cart.name أو Payment.name) بصيغة آمنة
# # ^ بداية النص
# # [A-Za-z0-9] أول حرف/رقم يجب أن يكون حرف/رقم (لا يبدأ بشرطة أو نقطة)
# # [A-Za-z0-9\-\_\.]{0,139} بقية الاسم: حروف/أرقام/ - _ . وبطول أقصى 140
# # $ نهاية النص
# _DOCNAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9\-\_\.]{0,139}$")

# # Regex للتحقق من معرف بوابة الدفع transaction_id (مسموح: حروف/أرقام ثم - _ فقط)
# # طول أقصى 81 حرف تقريباً (1 + 80)
# _GATEWAY_TXN_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9\-\_]{0,80}$")  # مثل TXN-xxxx

# _MAX_STR = 2000     # حد أقصى للنصوص العامة (لتقليل إدخال ضخم/مؤذٍ)
# _MAX_JSON = 20_000  # حد أقصى لطول JSON string (لتجنب حمل زائد أو تخريب)

# # Rate limit (simple, adjustable)
# _RATE_LIMIT_WINDOW_SEC = 30          # نافذة زمنية للعدّ بالثواني
# _RATE_LIMIT_MAX_CALLS_CREATE = 20    # أقصى عدد لنداء payment_create داخل النافذة
# _RATE_LIMIT_MAX_CALLS_CONFIRM = 30   # أقصى عدد لنداء payment_confirm داخل النافذة
# _RATE_LIMIT_MAX_CALLS_RETURN = 60    # أقصى عدد لنداء handle_payment_return داخل النافذة

# # -----------------------------------------------------------------------------
# # Generic helpers
# # -----------------------------------------------------------------------------

# def _get_current_user():
#     # يحاول قراءة المستخدم الذي تم تعيينه في الطلب بواسطة require_api_key
#     # إذا لم يوجد، يرجع frappe.session.user (المستخدم الحالي في الجلسة)
#     return getattr(frappe.local, "request_user", None) or frappe.session.user


# def _request_method() -> str:
#     # يحاول استخراج نوع الطلب HTTP method (GET/POST...) من frappe.local.request
#     try:
#         req = getattr(frappe.local, "request", None)   # الحصول على request الحالي إن وجد
#         if req and hasattr(req, "method"):             # تأكد أن فيه خاصية method
#             return (req.method or "").upper()          # حوله Upper للتوحيد (POST بدل post)
#     except Exception:
#         pass
#     # Fallback: لو فشل، رجّع نص فارغ بدل ما نكسر سير الدفع
#     return ""


# def _enforce_http_method(allowed_methods):
#     """
#     Defense in depth: even if whitelist methods exist, enforce at runtime.
#     """
#     m = _request_method()                   # استخرج method
#     if m and allowed_methods and m not in allowed_methods:
#         # لو method موجود ومش ضمن المسموح => ارفض بصلاحيات
#         raise frappe.PermissionError(f"Method {m} not allowed")


# def _get_client_ip() -> str:
#     # يستخرج IP العميل. مهم لتحديد المعدل rate-limit وقراءة السلوك.
#     try:
#         req = getattr(frappe.local, "request", None)   # الطلب الحالي
#         if req:
#             # X-Forwarded-For شائع لو كان أمامك proxy / load balancer
#             fwd = req.headers.get("X-Forwarded-For")
#             if fwd:
#                 return fwd.split(",")[0].strip()[:80]  # خذ أول IP فقط + قصّ لطول آمن

#             # X-Real-IP بديل شائع
#             real = req.headers.get("X-Real-IP")
#             if real:
#                 return real.strip()[:80]

#             # remote_addr من السيرفر مباشرة
#             if hasattr(req, "remote_addr") and req.remote_addr:
#                 return str(req.remote_addr)[:80]
#     except Exception:
#         pass
#     return "unknown"   # لو تعذّر، لا نكسر النظام، فقط نضع unknown


# def _rate_limit(key: str, max_calls: int, window_sec: int):
#     """
#     Simple sliding window using frappe.cache() counters.
#     Not a silver bullet, but effective vs brute force/abuse.
#     """
#     try:
#         cache = frappe.cache()                 # كاش Frappe (Redis غالباً)
#         k = f"zakat_api_rl:{key}"              # مفتاح خاص بالـ rate limit
#         cur = cache.incr(k)                    # يزيد العداد + يرجع القيمة الحالية
#         if cur == 1:
#             cache.expire(k, window_sec)        # لو أول مرة، اضبط مدة انتهاء المفتاح
#         if cur > max_calls:
#             # تجاوز الحد => ارفع خطأ Throttled (429 غالباً)
#             raise frappe.ThrottledError("Too many requests. Please retry later.")
#     except frappe.ThrottledError:
#         raise                                  # لو هو Throttled بالفعل، مرره للأعلى
#     except Exception:
#         # إذا الكاش غير متوفر، لا نوقف عملية الدفع (أهم شيء الدفع ما ينكسر)
#         return


# def _clean_str(v, *, max_len=200, allow_empty=False) -> str:
#     # تحويل أي قيمة إلى نص منظّف (strip) مع طول أقصى
#     if v is None:
#         return "" if allow_empty else ""      # هنا النتيجة نفسها، لكنها تبيّن نية المصمم
#     s = str(v).strip()                        # تحويل إلى نص وإزالة الفراغات
#     if not s and not allow_empty:
#         return ""                             # إذا فاضي وغير مسموح يكون فاضي => رجّع فاضي
#     if len(s) > max_len:
#         s = s[:max_len]                       # قص النص للطول الأقصى
#     return s


# def _validate_docname(value: str, field: str) -> str:
#     # يتحقق أن قيمة docname موجودة وآمنة حسب Regex
#     s = _clean_str(value, max_len=140)        # نظّف وقيّد الطول
#     if not s:
#         raise frappe.ValidationError(f"{field} is required")  # مطلوب
#     if not _DOCNAME_RE.match(s):
#         raise frappe.ValidationError(f"Invalid {field}")      # صيغة غير مقبولة
#     return s


# def _validate_gateway_txn(value: str, field: str) -> str:
#     # يتحقق أن transaction_id (معرف البوابة) موجود وآمن حسب Regex
#     s = _clean_str(value, max_len=81)         # نظّف وقيّد الطول
#     if not s:
#         raise frappe.ValidationError(f"{field} is required")
#     if not _GATEWAY_TXN_RE.match(s):
#         raise frappe.ValidationError(f"Invalid {field}")
#     return s


# def _doctype_exists(doctype: str) -> bool:
#     # يتحقق أن DocType موجود (مهم لأن بعض البيئات قد تفتقد DocType)
#     try:
#         frappe.get_meta(doctype)              # لو نجح => موجود
#         return True
#     except Exception:
#         return False                          # لو فشل => غير موجود أو غير قابل للقراءة


# def _has_field(doctype: str, fieldname: str) -> bool:
#     # يتحقق أن الحقل موجود في DocType (للتوافق بين نسخ مختلفة)
#     try:
#         return frappe.get_meta(doctype).has_field(fieldname)
#     except Exception:
#         return False


# def _filter_payload_by_meta(doctype: str, payload: dict) -> dict:
#     """
#     Allow only DocType fields (prevents insert/save failures & prevents payload injection).
#     """
#     meta = frappe.get_meta(doctype)                             # ميتاداتا الدوكتايب
#     allowed = {df.fieldname for df in meta.fields} | {"doctype", "name"}  # قائمة الحقول المسموحة
#     clean = {"doctype": doctype}                                # نضمن doctype دائماً
#     for k, v in (payload or {}).items():                        # مرّ على قيم payload
#         if k in allowed:                                        # اسمح فقط إن كان ضمن الحقول
#             clean[k] = v
#     return clean                                                # يرجع payload "مُنقّى"


# def _safe_json(value, fallback="{}") -> str:
#     """
#     Force JSON string with size limits.
#     """
#     if value is None:
#         return fallback                                         # لو None ارجع fallback

#     if isinstance(value, str):
#         v = value.strip()                                       # نظّف
#         if not v:
#             return fallback                                     # فاضي => fallback
#         if len(v) > _MAX_JSON:
#             return fallback                                     # كبير جداً => fallback
#         try:
#             json.loads(v)                                       # تحقق أنه JSON صحيح
#             return v                                            # رجعه كما هو
#         except Exception:
#             return fallback                                     # غير صالح => fallback

#     try:
#         s = json.dumps(value, ensure_ascii=False)               # حوّل dict/obj إلى JSON string
#         if len(s) > _MAX_JSON:
#             return fallback                                     # كبير => fallback
#         return s
#     except Exception:
#         return fallback


# def _normalize_status(status: str) -> str:
#     # يوحّد أسماء الحالات القادمة من بوابات مختلفة إلى قيم ثابتة داخل النظام
#     s = (status or "").strip()          # نظّف، ولو None خليها ""
#     if not s:
#         return ""                       # لو فاضي رجع فاضي
#     low = s.lower()                     # نسخة lower للمقارنة

#     # أي كلمة من هذه => اعتبرها Success
#     if low in ("success", "succeeded", "successful", "completed", "paid", "ok", "done"):
#         return "Success"

#     # أي كلمة من هذه => Failed
#     if low in ("failed", "failure", "cancelled", "canceled", "error"):
#         return "Failed"

#     # أي كلمة من هذه => Pending
#     if low in ("pending", "processing", "in_progress"):
#         return "Pending"

#     # أي كلمة من هذه => Refunded
#     if low in ("refunded", "refund"):
#         return "Refunded"

#     # لو حالة غير معروفة، أرجعها كما هي (قد تستخدم حالات خاصة لاحقًا)
#     return s


# def _as_validation_error(e: Exception) -> bool:
#     # يحدد هل الخطأ من نوع أخطاء التحقق/الإلزام في Frappe
#     name = e.__class__.__name__               # اسم نوع الاستثناء
#     return ("ValidationError" in name) or ("MandatoryError" in name) or ("LinkValidationError" in name)


# def _db_set(doctype: str, name: str, values: dict):
#     """
#     Update specific fields without doc.save(), only if field exists.
#     """
#     clean = {}                                # سنجمع هنا الحقول التي “توجد فعلاً”
#     for k, v in (values or {}).items():       # مرّ على القيم المطلوبة للتحديث
#         if _has_field(doctype, k):            # لا حدّث إلا إن كان الحقل موجود في الدوكتايب
#             clean[k] = v
#     if not clean:
#         return                                # لا شيء لتحديثه
#     # تحديث مباشر على قاعدة البيانات + تحديث modified
#     frappe.db.set_value(doctype, name, clean, update_modified=True)


# # -----------------------------------------------------------------------------
# # Receipt PDF helpers (strict)
# # -----------------------------------------------------------------------------

# def _get_receipt_pdf_url(receipt_doc):
#     # هذه الدالة تحاول استخراج رابط الـ PDF من وثيقة الإيصال Receipt
#     # الفكرة: بعض البيئات يكون اسم الحقل الذي يخزن ملف الـ PDF مختلف أو يُحدد ديناميكيًا
#     try:
#         # نطلب من الدالة الموحدة اسم الحقل الذي يحتوي على المرفق (Attachment field)
#         pdf_field = _get_receipt_pdf_attach_fieldname_unified()

#         # إذا رجعت اسم حقل
#         if pdf_field:
#             # اقرأ القيمة من وثيقة الإيصال (قد تكون رابط/مسار ملف)
#             url = receipt_doc.get(pdf_field)

#             # إذا وجد رابط فعلاً، أرجعه
#             if url:
#                 return url
#     except Exception:
#         # أي خطأ لا يجب أن يكسر النظام، فقط نرجع None
#         pass

#     # إذا لم يوجد رابط
#     return None


# def _ensure_receipt_pdf_or_fail(receipt_doc, zakat_doc, user: str) -> str:
#     """
#     العربية: (صارم) يجب توليد وإرفاق ملف PDF للإيصال، وإلا يتم رفع خطأ تحقق (422).
#     """
#     # هذه الدالة “صارمة” (STRICT):
#     # معناها: إذا دفع المستخدم وتم إنشاء الإيصال لكن لم يتولّد PDF => نعتبر العملية غير مقبولة ونفشل

#     # تستدعي المولّد الموحد للإيصال:
#     # غالبًا يقوم بإنشاء PDF + إرفاقه في Receipt + يرجع معلومات مثل pdf_url
#     info = _ensure_receipt_pdf_unified(receipt_doc, zakat_doc, user)

#     # نحاول أخذ الرابط من نتيجة الدالة
#     pdf_url = (info or {}).get("pdf_url")

#     # إذا لم يرجع pdf_url مباشرة
#     if not pdf_url:
#         try:
#             # أحيانًا يكون PDF تم إرفاقه لكن receipt_doc في الذاكرة ليس محدثًا
#             # لذلك نعمل reload من قاعدة البيانات
#             receipt_doc.reload()
#         except Exception:
#             pass

#         # بعد reload نجرب استخراج الرابط من الحقل فعليًا
#         pdf_url = _get_receipt_pdf_url(receipt_doc)

#     # إذا ما زال لا يوجد PDF
#     if not pdf_url:
#         # هنا نرفع ValidationError ليُترجم عادةً إلى 422
#         # هذه “حماية جودة”: لا نريد نجاح دفع بدون إيصال PDF
#         raise frappe.ValidationError("Receipt PDF was not generated/attached (pdf_file is empty).")

#     # إن وجد رابط PDF نرجعه
#     return pdf_url

# # -----------------------------------------------------------------------------
# # Business helpers
# # -----------------------------------------------------------------------------

# def _create_zakat_record_open(user, amount, zakat_type=None, nisab=None, snapshot_id=None):
#     # هذه الدالة تنشئ “Zakat Record” جديد بحالة Open
#     # الهدف: تحويل سلة (cart) إلى “سجل زكاة” رسمي داخل النظام

#     # تحقق أن DocType موجود في النظام
#     if not _doctype_exists("Zakat Record"):
#         # لو غير موجود نرمي APIError 500 لأن هذا خلل إعدادات وليس خطأ مستخدم
#         raise APIError("Zakat Record DocType is not installed/configured", 500)

#     # payload هي البيانات الأولية التي سنحاول إدخالها في Zakat Record
#     payload = {
#         "user": user,                          # المستخدم الدافع
#         "calculation_snapshot": snapshot_id,   # مرجع لحساب الزكاة (إن وجد)
#         "zakat_type": zakat_type,              # نوع الزكاة (قد يكون None إذا مختلط)
#         "nisab": nisab,                        # النصاب (اختياري)
#         "zakat_amount": amount,                # إجمالي الزكاة المطلوبة
#         "amount_paid": 0,                      # المدفوع الآن صفر لأن السجل Open
#         "outstanding_amount": amount,          # المتبقي = الإجمالي في البداية
#         "calculation_method": "auto",          # طريقة الحساب
#         "notes": "",                           # ملاحظات
#         "status": "Open",                      # الحالة
#         "valuation_date": nowdate(),           # تاريخ التقييم
#         "order_number": f"ZK-{frappe.generate_hash(8)}",  # رقم طلب عشوائي قصير
#     }

#     # ننقّي payload بحيث لا نمرر إلا الحقول الموجودة فعلاً في DocType
#     zr = frappe.get_doc(_filter_payload_by_meta("Zakat Record", payload))

#     # إدخال مباشر دون صلاحيات (لأن هذا API داخلي مُقيّد بمفتاح API)
#     zr.insert(ignore_permissions=True)

#     # رجع وثيقة Zakat Record
#     return zr


# def _mark_zakat_record_paid(zr_name: str, paid_amount: float):
#     # هذه الدالة تحوّل سجل الزكاة إلى Paid وتصفّر المتبقي

#     values = {
#         "amount_paid": paid_amount,     # المبلغ المدفوع
#         "outstanding_amount": 0,        # لا يوجد متبقي
#         "status": "Paid",               # الحالة Paid
#     }

#     # بعض الأنظمة تستخدم أسماء حقول مختلفة لتاريخ الدفع
#     # لذلك نجرب عدة أسماء، ونضع أول حقل موجود منها فقط
#     for f in ("paid_at", "payment_date", "applied_at"):
#         if _has_field("Zakat Record", f):
#             values[f] = now()           # وقت الدفع
#             break

#     # تحديث آمن: لا يكتب إلا الحقول الموجودة
#     _db_set("Zakat Record", zr_name, values)


# def _create_receipt(user, amount, zakat_record_id, order_ref=None):
#     # هذه الدالة تنشئ Receipt جديد وربطه بـ Zakat Record

#     if not _doctype_exists("Receipt"):
#         raise APIError("Receipt DocType is not installed/configured", 500)

#     payload = {
#         "receipt_number": f"RC-{frappe.generate_hash(10)}",  # رقم إيصال
#         "user": user,                                       # المستخدم
#         "zakat_record": zakat_record_id,                    # الربط بسجل الزكاة
#         "amount": amount,                                   # المبلغ
#         "breakdown": "[]",                                  # تفاصيل (كـ JSON نصي)
#         "created_at": now(),                                # وقت الإنشاء
#         "issued_at": now(),                                 # وقت الإصدار
#         "status": "Issued",                                 # الحالة
#         "reference": order_ref or zakat_record_id,          # مرجع خارجي للربط
#     }

#     # تنقية payload حسب meta
#     r = frappe.get_doc(_filter_payload_by_meta("Receipt", payload))
#     r.insert(ignore_permissions=True)
#     return r


# def _allocate_payment(payment_id: str, zakat_record_id: str, cart_items):
#     # هذه الدالة تنشئ قيود/سجلات توزيع مبلغ الدفع على عناصر السلة أو على سجل الزكاة
#     # الهدف: Traceability (تتبع) كل ريال دُفع لأي عنصر

#     # إذا DocType غير موجود، نتجاهل بهدوء
#     if not _doctype_exists("Payment Allocation"):
#         return

#     # تحقق من وجود حقول اختيارية لأن بعض نسخ الدوكتايب تختلف
#     has_cart_item_field = _has_field("Payment Allocation", "cart_item")
#     has_zakat_record_field = _has_field("Payment Allocation", "zakat_record")

#     # نمشي على عناصر السلة واحد واحد
#     for item in list(cart_items or []):
#         # مبلغ العنصر
#         amt = float(getattr(item, "amount", 0) or 0)

#         payload = {
#             "payment": payment_id,       # رابط إلى Payment.name
#             "amount_applied": amt,       # المبلغ المخصص لهذا العنصر
#             "created_at": now(),         # وقت
#         }

#         # إذا يوجد حقل cart_item ونستطيع الحصول على item.name نستخدمه
#         if has_cart_item_field and getattr(item, "name", None):
#             payload["cart_item"] = item.name

#         # وإلا إن وجد حقل zakat_record نربطه بسجل الزكاة
#         elif has_zakat_record_field and zakat_record_id:
#             payload["zakat_record"] = zakat_record_id

#         # إذا لا يوجد أي حقل مناسب، نتجاهل هذا العنصر لأننا لا نعرف أين نربطه
#         else:
#             continue

#         alloc = frappe.get_doc(_filter_payload_by_meta("Payment Allocation", payload))
#         alloc.insert(ignore_permissions=True)
# def _send_admin_notification(user, amount, zakat_record_id):
#     """
#     العربية: (اختياري) إرسال إشعار للإدارة. إذا لم يوجد DocType الخاص بالإشعارات فلا نفشل الدفع.
#     """
#     # هذه الدالة لا يُسمح لها بإيقاف الدفع
#     # أي خطأ فيها يجب أن يُسجّل فقط ثم نكمل
#     try:
#         # بعض الأنظمة تسمي DocType بدون مسافة وبعضها بمسافة
#         if frappe.db.exists("DocType", "AdminNotification"):
#             doctype_name = "AdminNotification"
#         elif frappe.db.exists("DocType", "Admin Notification"):
#             doctype_name = "Admin Notification"
#         else:
#             # لا يوجد DocType إشعارات -> نسجل في اللوج ونخرج
#             frappe.log_error("AdminNotification DocType not found (ignored)", "AdminNotification Missing")
#             return

#         # إنشاء سجل إشعار جديد
#         doc = frappe.new_doc(doctype_name)

#         # عنوان الإشعار
#         doc.title = "New Zakat Payment"

#         # نص الإشعار
#         doc.message = f"User {user} paid {amount} YER"

#         # بعض الأنظمة لديها notification_type
#         if hasattr(doc, "notification_type"):
#             doc.notification_type = "payment"

#         # بعض الأنظمة لديها zakat_record
#         if hasattr(doc, "zakat_record"):
#             doc.zakat_record = zakat_record_id

#         # بعض الأنظمة لديها created_at
#         if hasattr(doc, "created_at"):
#             doc.created_at = now()

#         # إدخال دون صلاحيات
#         doc.insert(ignore_permissions=True)

#     except Exception:
#         # لا توقف الدفع لأي سبب هنا
#         frappe.log_error(frappe.get_traceback(), "AdminNotification Create Failed (ignored)")
#         return

# def _find_payment_by_gateway_transaction_id(gateway_txn_id: str):
#     # تبحث عن الدفع المرتبط بمعرف معاملة بوابة الدفع
#     # وترجع: (payment_doc أو None, transaction_doc أو None)

#     if not gateway_txn_id:
#         return None, None

#     # لا فائدة إن لم توجد DocTypes
#     if not _doctype_exists("Payment Transaction") or not _doctype_exists("Payment"):
#         return None, None

#     # ابحث عن Payment Transaction حيث transaction_id = gateway_txn_id
#     txn_name = frappe.db.get_value(
#         "Payment Transaction",
#         {"transaction_id": gateway_txn_id},
#         "name"
#     )
#     if not txn_name:
#         return None, None

#     # حمّل وثيقة المعاملة
#     txn = frappe.get_doc("Payment Transaction", txn_name)

#     # استخرج رابط الدفع منها
#     payment_name = getattr(txn, "payment", None)
#     if not payment_name:
#         return None, txn

#     # تحقق أن Payment موجود فعلاً
#     if not frappe.db.exists("Payment", payment_name):
#         return None, txn

#     payment = frappe.get_doc("Payment", payment_name)
#     return payment, txn



# def _finalize_success_payment(
#     *,
#     user: str,
#     payment,
#     txn=None,
#     cart_id: str | None = None,
#     gateway_transaction_id: str | None = None,
#     gateway_payload: dict | None = None,
# ):
#     """
#     العربية: (دالة داخلية وليست Endpoint) إتمام الدفع الناجح باستخدام نفس منطق payment_confirm.
#     تقوم هذه الدالة بتحويل "نجاح الدفع" من مجرد حالة في Payment إلى آثار نظامية رسمية داخل النظام:

#     1) تحديث Payment و Payment Transaction إلى Success (إن وُجدت).
#     2) تحويل السلة Cart إلى:
#        - Zakat Record (سجل زكاة رسمي)
#        - Receipt (إيصال رسمي)
#        - Receipt PDF (إيصال PDF مرفق بشكل صارم)
#     3) إنهاء السلة القديمة (Checked Out) وإنشاء سلة جديدة (Open) حتى لا يُعاد استخدام نفس السلة.
#     4) إنشاء Allocation لتتبع توزيع مبلغ الدفع على عناصر السلة/السجل.

#     لماذا هذا مهم؟
#     - لأن بوابة الدفع قد تقول "نجح" لكن نظامك الداخلي يجب أن يُسجل ذلك بشكل محاسبي/تشغيلي واضح.
#     - ولأنك تريد منع السيناريوهات الخطرة: "دفع ناجح بدون إيصال" أو "نجاح مزدوج" أو "سلة تُعاد استخدامها".
#     """

#     # =========================================================================
#     # (A) Resolve Cart: تحديد السلة الصحيحة التي سيتم تحويلها إلى سجل زكاة
#     # =========================================================================
#     # الهدف: إيجاد cart_id بطريقة موثوقة حتى لو Payment لا يحتوي حقل cart.
#     # الاستراتيجية (من الأقوى للأضعف):
#     # 1) cart_id يأتي كوسيط مباشر من الدالة (أفضل خيار لأن المصدر صريح).
#     # 2) cart_id داخل Payment.metadata (مصدر ثانوي يعتمد على ما أرسله العميل).
#     # 3) آخر حل: سلة المستخدم المفتوحة (Open) من قاعدة البيانات (احتياطي).

#     # 1) إن كان cart_id مُرسل صراحةً نستخدمه
#     resolved_cart_id = (str(cart_id).strip() if cart_id else None)

#     # 2) إن لم يُرسل، نحاول استنتاجه من Payment.metadata
#     if not resolved_cart_id:
#         try:
#             # payment.metadata عادةً تكون JSON string محفوظة أثناء payment_create
#             # مثال محتمل: {"cart_id": "CART-0001", "device": "android", ...}
#             meta_raw = getattr(payment, "metadata", None)

#             # نحول النص إلى dict إذا كان فعلاً JSON صالح
#             meta_obj = json.loads(meta_raw) if isinstance(meta_raw, str) and meta_raw.strip() else {}

#             # نتأكد أنه dict حتى لا يحدث خطأ عند get()
#             if isinstance(meta_obj, dict):
#                 # بعض العملاء يستخدم cart_id وبعضهم cart
#                 resolved_cart_id = (meta_obj.get("cart_id") or meta_obj.get("cart") or "").strip() or None
#         except Exception:
#             # إذا كان metadata فاسد أو ليس JSON لا نفشل مباشرة، ننتقل للخيار الاحتياطي
#             resolved_cart_id = None

#     # 3) آخر حل: نأخذ سلة المستخدم المفتوحة
#     if not resolved_cart_id:
#         # هذا يفترض منطقياً أن لكل مستخدم سلة Open واحدة فقط.
#         # إن كانت عندك عدة سلال Open للمستخدم فقد تختار خطأ؛ الأفضل ضبط قاعدة بيانات/منطق النظام لمنع ذلك.
#         resolved_cart_id = frappe.db.get_value("Cart", {"user": user, "status": "Open"}, "name")

#     # إن لم نجد سلة إطلاقاً، لا نستطيع تحويل الدفع إلى زكاة
#     if not resolved_cart_id:
#         # نعمل rollback لأننا في سياق دفع وقد نكون أجرينا تغييرات جزئية لاحقاً
#         frappe.db.rollback()
#         return resp_error("No cart found to finalize", 404)

#     # =========================================================================
#     # (B) Validate + Load Cart: التحقق من سلامة cart_id ثم تحميل السلة
#     # =========================================================================
#     # _validate_docname يفحص صيغة الاسم بنمط Regex لتقليل مدخلات خبيثة أو غير متوقعة
#     resolved_cart_id = _validate_docname(resolved_cart_id, "cart_id")

#     # تحميل وثيقة السلة
#     cart = frappe.get_doc("Cart", resolved_cart_id)

#     # =========================================================================
#     # (C) Ownership check: تأكيد ملكية السلة للمستخدم
#     # =========================================================================
#     # هذا شرط أمني: لا يحق لمستخدم تأكيد/إغلاق دفع لسلة لا تخصه
#     if getattr(cart, "user", None) != user:
#         frappe.db.rollback()
#         return resp_error("Cart does not belong to user", 403)

#     # =========================================================================
#     # (D) Validate cart total: حساب الإجمالي بطريقة موثوقة
#     # =========================================================================
#     # نستخدم _validate_cart لأنها (المفروض) تحسب الإجمالي من عناصر السلة (server-side) وتتحقق من سلامة البيانات
#     total = float(_validate_cart(cart) or 0)

#     # لا معنى لإتمام دفع لسلة قيمتها 0 أو أقل
#     if total <= 0:
#         frappe.db.rollback()
#         return resp_error("Cart total must be greater than 0", 422)

#     # =========================================================================
#     # (E) Ensure cart has items: التأكد أن السلة تحتوي عناصر
#     # =========================================================================
#     cart_items = list(getattr(cart, "items", []) or [])
#     if not cart_items:
#         frappe.db.rollback()
#         return resp_error("Cart is empty", 422)

#     # =========================================================================
#     # (F) Create Zakat Record (aggregated): إنشاء سجل زكاة جديد من السلة
#     # =========================================================================
#     # المنطق هنا:
#     # - السلة قد تحتوي عدة عناصر زكاة (أنواع مختلفة، snapshots مختلفة).
#     # - النظام بعد الدفع يحتاج "كيان رسمي" واحد يمثل العملية: Zakat Record
#     #
#     # نحدد هل السلة "مختلطة" (أكثر من نوع زكاة) أم لا
#     unique_types = sorted(list({
#         (getattr(it, "zakat_type", None) or "").strip()
#         for it in cart_items if getattr(it, "zakat_type", None)
#     }))
#     is_mixed = len(unique_types) > 1

#     # نأخذ أول عنصر كمصدر snapshot_id الأساسي (إن وجد)
#     first_item = cart_items[0]
#     snapshot_id = getattr(first_item, "calculation_snapshot", None)

#     # إذا السلة ليست مختلطة، يمكننا وضع zakat_type للسجل كاملًا
#     zakat_type = None
#     if not is_mixed:
#         zakat_type = getattr(first_item, "zakat_type", None)

#     # إنشاء سجل زكاة "Open" أولاً ثم سنحوّله Paid بعد ضمان نجاح الإنشاء والتجميع
#     zakat_record = _create_zakat_record_open(
#         user=user,
#         amount=total,
#         zakat_type=zakat_type,
#         snapshot_id=snapshot_id
#     )

#     # =========================================================================
#     # (G) Fill Zakat Record items (best effort): ملء تفاصيل العناصر داخل سجل الزكاة
#     # =========================================================================
#     # لماذا "best effort"؟
#     # - لأن فشل ملء التفاصيل لا يجب أن يمنع اكتمال الدفع إن كانت الهياكل تختلف بين البيئات.
#     # - لكننا نسجل الخطأ للمراجعة.
#     try:
#         zr = frappe.get_doc("Zakat Record", zakat_record.name)

#         # إذا السلة مختلطة وتوجد خانة zakat_type في Zakat Record نضعها None
#         # حتى لا نكتب نوعًا واحدًا بينما الواقع أن الأنواع متعددة
#         if is_mixed and hasattr(zr, "zakat_type"):
#             zr.zakat_type = None

#         # لكل عنصر في السلة ننشئ صف item داخل Zakat Record.items
#         for it in cart_items:
#             sid = getattr(it, "calculation_snapshot", None)
#             item_amount = float(getattr(it, "amount", 0) or 0)

#             asset_value = None  # قيمة الأصول (إن وجدت في snapshot)

#             # raw_json: بيانات تتبع إضافية، تخزن داخل item_data كنص JSON
#             raw_json = {
#                 "cart_item_id": getattr(it, "name", None),
#                 "snapshot_id": sid,
#                 "zakat_type": getattr(it, "zakat_type", None),
#                 "amount": item_amount,
#                 "currency": getattr(it, "currency", None),
#             }

#             # إذا لدينا Calculation Snapshot نحاول جلب بياناته لإثراء التتبع
#             try:
#                 if sid and frappe.db.exists("Calculation Snapshot", sid):
#                     snap = frappe.get_doc("Calculation Snapshot", sid)
#                     snap_data = json.loads(getattr(snap, "snapshot_data", "{}") or "{}")
#                     asset_value = float(snap_data.get("total_value") or 0)
#                     raw_json["snapshot"] = snap_data
#             except Exception:
#                 # إذا فشل تحميل snapshot لا نوقف العملية
#                 pass

#             # append يضيف صف child row داخل جدول items
#             zr.append("items", {
#                 "zakat_type": getattr(it, "zakat_type", None),
#                 "description": getattr(it, "item_title", None) or "Zakat Item",
#                 "amount": item_amount,
#                 "asset_value": asset_value,
#                 "item_data": json.dumps(raw_json, ensure_ascii=False)[:_MAX_JSON],
#             })

#         # حفظ سجل الزكاة بعد إضافة العناصر
#         zr.save(ignore_permissions=True)

#     except Exception:
#         # نسجل الخطأ ولا نوقف العملية الأساسية
#         frappe.log_error(frappe.get_traceback(), "Fill Zakat Record Items Failed")

#     # =========================================================================
#     # (H) Mark Zakat Record Paid: تحويل سجل الزكاة إلى Paid
#     # =========================================================================
#     # الآن بما أننا في سياق "نجاح الدفع"، نسجل أن المبلغ دُفع بالكامل
#     _mark_zakat_record_paid(zakat_record.name, total)

#     # =========================================================================
#     # (I) Receipt + PDF (strict): إنشاء الإيصال وتوليد PDF بشكل صارم
#     # =========================================================================
#     # لماذا order_ref؟
#     # - لأن الإيصال يحتاج مرجعًا ثابتًا (رقم الطلب أو اسم السجل) للربط والتتبع
#     order_ref = getattr(zakat_record, "order_number", None) or zakat_record.name

#     # إنشاء Receipt وربطه بـ Zakat Record
#     receipt = _create_receipt(user, total, zakat_record.name, order_ref=order_ref)

#     # توليد PDF بشكل صارم: إذا لم يتم إرفاقه نعتبر العملية غير مكتملة ونفشل
#     pdf_url = _ensure_receipt_pdf_or_fail(receipt, zakat_record, user)

#     # تحديث Payment ليرتبط بالإيصال وبـ pdf_url حتى يستطيع العميل تحميله
#     _db_set("Payment", payment.name, {"receipt": receipt.name, "receipt_url": pdf_url})

#     # =========================================================================
#     # (J) Update / create Payment Transaction: تحديث أو إنشاء سجل المعاملة
#     # =========================================================================
#     # الهدف: ضمان وجود Payment Transaction مرتبطة بالدفع حتى لو كانت مفقودة (حالة نادرة).
#     # - إذا txn لم يُمرر للدالة، نحاول جلبه من Payment.transaction_id
#     # - إن لم يوجد txn نُنشئ واحدًا "Pending" ثم نحدثه إلى Success
#     if not txn and _doctype_exists("Payment Transaction"):
#         # Try load linked txn via Payment.transaction_id (Link -> PTX)
#         linked_txn_name = getattr(payment, "transaction_id", None)
#         if linked_txn_name and frappe.db.exists("Payment Transaction", linked_txn_name):
#             txn = frappe.get_doc("Payment Transaction", linked_txn_name)

#     if not txn and _doctype_exists("Payment Transaction"):
#         # Create pending PTX if missing (rare but safe)
#         txn_payload = {
#             "transaction_id": f"TXN-{frappe.generate_hash(18)}",  # معرف داخلي احتياطي
#             "payment": payment.name,                              # ربط بـ Payment
#             "amount": total,                                      # مبلغ المعاملة
#             "status": "Pending",                                  # تبدأ Pending ثم تُحوّل
#             "gateway": "Stripe",                                  # قيمة افتراضية (قد تعدلها لاحقاً)
#             "raw_response": _safe_json({"created_by_finalize": True}, fallback="{}"),
#             "created_at": now(),
#         }
#         txn = frappe.get_doc(_filter_payload_by_meta("Payment Transaction", txn_payload))
#         txn.insert(ignore_permissions=True)

#         # نربط Payment.transaction_id بهذه المعاملة
#         _db_set("Payment", payment.name, {"transaction_id": txn.name})

#     # إذا أصبح لدينا txn (سواء كانت موجودة أو أنشأناها)
#     if txn:
#         # نجهز تحديثات نجاح المعاملة
#         # raw_response يحمل payload القادم من البوابة للتتبع والتدقيق
#         txn_update = {
#             "status": "Success",
#             "raw_response": _safe_json(gateway_payload or {}, fallback="{}"),
#             "zakat_record": zakat_record.name,
#             "receipt": receipt.name,
#             "payment": payment.name,
#             "gateway": getattr(txn, "gateway", None) or "Stripe",
#         }

#         # نستخدم _db_set حتى لا نفشل لو بعض الحقول غير موجودة في DocType
#         _db_set("Payment Transaction", txn.name, txn_update)

#         # إذا كان لدينا gateway_transaction_id الحقيقي (مثل Stripe PaymentIntent)
#         # نضعه في transaction_id حتى يصبح المعرف مطابقاً للبوابة (يسهل المصالحة والتتبع)
#         if gateway_transaction_id:
#             _db_set("Payment Transaction", txn.name, {"transaction_id": gateway_transaction_id})

#     # =========================================================================
#     # (K) Allocation + Cart checkout + New cart: إنهاء السلة وإنشاء سلة جديدة
#     # =========================================================================

#     # Allocation: توزيع مبلغ الدفع على عناصر السلة/سجل الزكاة لسهولة التدقيق
#     _allocate_payment(payment.name, zakat_record.name, cart_items)

#     # إغلاق السلة القديمة: Checked Out
#     # updated_at نحدثه إن كان موجوداً في DocType
#     _db_set("Cart", cart.name, {"status": "Checked Out", "updated_at": now()})

#     # تحديث عناصر السلة Cart Item لتصبح "مدفوعة" ومربوطة بسجل الزكاة
#     # هذا يمنع إعادة استخدامها لاحقاً أو اعتبارها غير مدفوعة
#     for it in cart_items:
#         _db_set("Cart Item", it.name, {
#             "amount_paid": float(getattr(it, "amount", 0) or 0),
#             "outstanding_amount": 0,
#             "saved_as_zakat": 1,
#             "zakat_record": zakat_record.name,
#         })

#     # إشعار إداري (اختياري) - أي فشل فيه لا يجب أن يوقف الدفع
#     _send_admin_notification(user, total, zakat_record.name)

#     # إنشاء سلة جديدة Open للمستخدم حتى يبدأ عملية جديدة دون العبث بالسلة القديمة
#     new_cart = frappe.get_doc({
#         "doctype": "Cart",
#         "user": user,
#         "status": "Open",
#         "currency": cart.currency,  # نحافظ على نفس العملة
#     })

#     # إذا حقول created_at/updated_at موجودة نملؤها
#     if _has_field("Cart", "created_at"):
#         new_cart.created_at = now()
#     if _has_field("Cart", "updated_at"):
#         new_cart.updated_at = now()

#     # إدخال السلة الجديدة
#     new_cart.insert(ignore_permissions=True)

#     # =========================================================================
#     # (L) Return final info: إرجاع معلومات مهمة للعميل (Flutter)
#     # =========================================================================
#     # هذه القيم ستستخدمها Flutter لعرض:
#     # - رقم سجل الزكاة
#     # - رقم الإيصال
#     # - رابط PDF
#     # - السلة الجديدة
#     return {
#         "zakat_record_id": zakat_record.name,
#         "receipt_id": receipt.name,
#         "receipt_url": pdf_url,
#         "new_cart_id": new_cart.name,
#         "amount": total,
#     }



# @frappe.whitelist(methods=["POST"])  # ✅ Frappe: يجعل الدالة قابلة للاستدعاء عبر HTTP API (whitelisted) ويقيّدها على POST فقط
# @require_api_key                     # ✅ ديكوريتر مخصص عندك: يتحقق من API Key ثم يحدد المستخدم في frappe.local.request_user (أو يعتمد على session)
# def payment_create(cart_id=None, method="manual", idempotency_key=None, metadata=None, **kwargs):
#     """
#     العربية: إنشاء عملية دفع جديدة بشكل آمن (Payment Initiation).
#     - يقبل POST فقط
#     - يتحقق من صحة المدخلات والملكية
#     - يرفض أي باراميترات غير متوقعة
#     - يطبق Rate Limit لمنع الإساءة
#     - يطبق Idempotency لمنع التكرار عند إعادة الإرسال من التطبيق
#     """

#     try:
#         # ---------------------------------------------------------------------
#         # 1) فرض نوع الطلب (POST) كطبقة حماية إضافية
#         # ---------------------------------------------------------------------
#         # حتى لو frappe.whitelist(methods=["POST"]) موجودة،
#         # _enforce_http_method تضيف “دفاع إضافي” في وقت التشغيل (Defense in Depth)
#         _enforce_http_method({"POST"})

#         # ---------------------------------------------------------------------
#         # 2) تحديد المستخدم الحالي (بعد التحقق عبر API Key)
#         # ---------------------------------------------------------------------
#         # _get_current_user يعتمد عادةً على:
#         # - frappe.local.request_user (يضعه require_api_key)
#         # - أو frappe.session.user كحل احتياطي
#         user = _get_current_user()

#         # في Frappe المستخدم "Guest" يعني غير مسجل/غير مصادق
#         # هنا نرفض أي طلب بدون مصادقة صحيحة
#         if not user or user == "Guest":
#             return resp_error("Unauthorized: missing or invalid API credentials", 401)

#         # ---------------------------------------------------------------------
#         # 3) Rate limiting (مكافحة الإساءة / السبام / brute force)
#         # ---------------------------------------------------------------------
#         # _get_client_ip يحاول استخراج IP من headers مثل X-Forwarded-For أو X-Real-IP
#         ip = _get_client_ip()

#         # _rate_limit يستخدم frappe.cache() (عادة Redis) لعدّ الطلبات داخل نافذة زمنية
#         # المفتاح هنا مميز حسب (العملية:create + المستخدم + ip)
#         _rate_limit(f"create:{user}:{ip}", _RATE_LIMIT_MAX_CALLS_CREATE, _RATE_LIMIT_WINDOW_SEC)

#         # ---------------------------------------------------------------------
#         # 4) رفض أي باراميترات غير متوقعة (تقليل سطح الهجوم)
#         # ---------------------------------------------------------------------
#         # كثير من الهجمات تعتمد على إرسال مفاتيح إضافية للتلاعب أو إدخال حقول غير متوقعة
#         allowed_params = {"cart_id", "method", "idempotency_key", "metadata"}

#         # kwargs قد يحتوي مفاتيح يضيفها إطار العمل، لكن في هذا الكود أنت اخترت رفض أي شيء إضافي
#         if kwargs:
#             # _reject_unknown_params يتحقق من مفاتيح provided ويمنع أي مفاتيح ليست ضمن allowed_params
#             _reject_unknown_params(allowed_params, {**kwargs})

#         # ---------------------------------------------------------------------
#         # 5) التحقق من cart_id (صيغة آمنة + غير فارغ)
#         # ---------------------------------------------------------------------
#         # _validate_docname:
#         # - ينظف النص
#         # - يتحقق بالـ Regex أن الاسم آمن (حروف/أرقام وبعض الرموز فقط)
#         # الهدف: منع أسماء/مدخلات قد تسبب مشاكل أو استغلال
#         cart_id = _validate_docname(cart_id, "cart_id")

#         # ---------------------------------------------------------------------
#         # 6) التحقق من طريقة الدفع method
#         # ---------------------------------------------------------------------
#         # _clean_str: يحول القيمة إلى نص نظيف ويقصه لطول محدد
#         method = _clean_str(method, max_len=32)

#         # لو لم يرسل method نعتبرها manual
#         if not method:
#             method = "manual"

#         # _ALLOWED_PAYMENT_METHODS قائمة بيضاء (whitelist)
#         # أي قيمة خارجها ترفض مباشرة
#         if method not in _ALLOWED_PAYMENT_METHODS:
#             return resp_error("Invalid payment method", 422)

#         # ---------------------------------------------------------------------
#         # 7) التأكد أن DocType "Cart" موجود (توافق بيئات)
#         # ---------------------------------------------------------------------
#         # _doctype_exists يستخدم frappe.get_meta للتأكد أن الدوكتايب معرف في النظام
#         if not _doctype_exists("Cart"):
#             return resp_error("Cart DocType is not installed/configured", 500)

#         # ---------------------------------------------------------------------
#         # 8) تحميل السلة من قاعدة البيانات
#         # ---------------------------------------------------------------------
#         # frappe.get_doc("Cart", cart_id):
#         # - يجلب وثيقة Cart بالاسم cart_id
#         # - إذا غير موجود سيرفع frappe.DoesNotExistError
#         try:
#             cart = frappe.get_doc("Cart", cart_id)
#         except frappe.DoesNotExistError:
#             return resp_error("Cart not found", 404)

#         # ---------------------------------------------------------------------
#         # 9) التحقق من ملكية السلة (Authorization)
#         # ---------------------------------------------------------------------
#         # getattr(cart, "user", None): قراءة حقل user من السلة
#         # يجب أن يطابق user الحالي
#         if getattr(cart, "user", None) != user:
#             return resp_error("You are not allowed to access this cart", 403)

#         # ---------------------------------------------------------------------
#         # 10) حساب إجمالي السلة بطريقة موثوقة (Server-side)
#         # ---------------------------------------------------------------------
#         # _validate_cart مسؤول عن:
#         # - التأكد أن عناصر السلة صحيحة
#         # - حساب الإجمالي من بيانات السيرفر (ليس من العميل)
#         total = float(_validate_cart(cart) or 0)

#         # لا يمكن إنشاء دفع لسلة مجموعها <= 0
#         if total <= 0:
#             return resp_error("Cart total must be greater than 0", 422)

#         # ---------------------------------------------------------------------
#         # 11) التأكد من وجود DocTypes الدفع
#         # ---------------------------------------------------------------------
#         if not _doctype_exists("Payment"):
#             return resp_error("Payment DocType is not installed/configured", 500)

#         if not _doctype_exists("Payment Transaction"):
#             return resp_error("Payment Transaction DocType is not installed/configured", 500)

#         # ---------------------------------------------------------------------
#         # 12) Idempotency: منع إنشاء أكثر من Payment لنفس العملية
#         # ---------------------------------------------------------------------
#         # لماذا idempotency مهم؟
#         # - لأن Flutter قد يعيد إرسال الطلب بسبب ضعف الإنترنت/إعادة المحاولة
#         # - بدون idempotency ستنشأ Payments متعددة لنفس السلة => مشاكل كبيرة
#         #
#         # هنا:
#         # - إذا المستخدم أرسل idempotency_key نستخدمه
#         # - إن لم يرسل نضع قيمة افتراضية: f"{user}:{cart_id}"
#         idem = _clean_str(idempotency_key, max_len=200, allow_empty=True) or f"{user}:{cart_id}"

#         # ---------------------------------------------------------------------
#         # 13) إعادة استخدام Payment Pending سابق إن وجد (Idempotent behavior)
#         # ---------------------------------------------------------------------
#         # _has_field: يتأكد الحقل موجود في DocType قبل استخدامه (توافق نسخ)
#         if _has_field("Payment", "idempotency_key"):

#             # filters لبناء استعلام بحث:
#             # نبحث عن Payment لنفس المستخدم ونفس idem وحالته Pending
#             filters = {"idempotency_key": idem, "user": user, "payment_status": "Pending"}

#             # إذا Payment DocType عندك يحتوي حقل cart، نضيفه لتكون المطابقة أدق
#             if _has_field("Payment", "cart"):
#                 filters["cart"] = cart_id

#             # frappe.db.get_value:
#             # يرجع قيمة حقل واحد من أول سجل يطابق filters
#             # هنا نطلب "name" (الـ primary key في Frappe)
#             existing = frappe.db.get_value("Payment", filters, "name")

#             # إذا وجد Payment Pending سابق
#             if existing:
#                 # frappe.get_doc لجلب الوثيقة كاملة
#                 p = frappe.get_doc("Payment", existing)

#                 # transaction_id في Payment غالباً Link لدوكتايب Payment Transaction
#                 linked_txn_name = getattr(p, "transaction_id", None)

#                 gateway_txn_id = None

#                 # إذا فيه Payment Transaction مرتبط نقرأ transaction_id منه
#                 if linked_txn_name and frappe.db.exists("Payment Transaction", linked_txn_name):
#                     gateway_txn_id = frappe.db.get_value(
#                         "Payment Transaction",
#                         linked_txn_name,
#                         "transaction_id"
#                     )

#                 # resp_success: دالتك لتوحيد شكل الاستجابة JSON
#                 return resp_success(
#                     {
#                         "payment_id": p.name,  # اسم الوثيقة في Frappe هو ID الأساسي
#                         "payment_transaction_id": linked_txn_name,
#                         "transaction_id": gateway_txn_id,  # المعرف الذي سيراه Flutter
#                         "amount": getattr(p, "total_amount", None),
#                         "currency": getattr(p, "currency", None),
#                         "status": getattr(p, "payment_status", None),
#                     },
#                     "Payment already initiated",
#                 )

#         # ---------------------------------------------------------------------
#         # 14) إنشاء Payment جديد بحالة Pending
#         # ---------------------------------------------------------------------
#         # pay_payload يمثل البيانات التي سنحفظها في DocType Payment
#         pay_payload = {
#             "user": user,
#             "total_amount": total,
#             "currency": getattr(cart, "currency", None),
#             "payment_method": method,
#             "payment_status": "Pending",
#             "idempotency_key": idem,
#             # _safe_json: يحول metadata إلى JSON string صالح ويطبق حد أقصى للحجم
#             "metadata": _safe_json(metadata, fallback="{}"),
#             "created_at": now(),
#         }

#         # إذا Payment عندك يحتوي حقل cart نربطه بالسلة
#         if _has_field("Payment", "cart"):
#             pay_payload["cart"] = cart_id

#         # _filter_payload_by_meta:
#         # - يأخذ meta لدوكتايب Payment
#         # - يسمح فقط بالحقول الموجودة فعلاً
#         # هذا يمنع فشل insert بسبب حقول غير موجودة، ويمنع “حقن حقول”
#         payment = frappe.get_doc(_filter_payload_by_meta("Payment", pay_payload))

#         # insert(ignore_permissions=True):
#         # - يحفظ الوثيقة في قاعدة البيانات
#         # - يتجاوز صلاحيات المستخدم لأننا نعتمد على API Key
#         payment.insert(ignore_permissions=True)

#         # ---------------------------------------------------------------------
#         # 15) (اختياري) تعبئة Payment.payment_id إذا كان موجودًا
#         # ---------------------------------------------------------------------
#         # بعض التصاميم تجعل payment_id حقل منفصل يساوي name
#         if _has_field("Payment", "payment_id"):
#             # _db_set تحديث آمن: يكتب فقط الحقول الموجودة
#             _db_set("Payment", payment.name, {"payment_id": payment.name})

#         # ---------------------------------------------------------------------
#         # 16) إنشاء Payment Transaction (Pending) + transaction_id للبوابة
#         # ---------------------------------------------------------------------
#         # gateway_txn_id هنا معرف داخلي يبدأ بـ TXN- ويستخدم لاحقاً:
#         # - في Flutter كمرجع
#         # - في handle_payment_return كجزء من deep link
#         gateway_txn_id = f"TXN-{frappe.generate_hash(18)}"  # generate_hash يعطي سلسلة عشوائية

#         txn_payload = {
#             "transaction_id": gateway_txn_id,          # معرف المعاملة (الذي نرجعه للعميل)
#             "payment": payment.name,                   # ربط المعاملة بالدفع
#             "amount": total,
#             "status": "Pending",
#             "gateway": "SIMULATED",                    # هنا محاكاة (يمكن تغييره لـ Stripe لاحقاً)
#             "gateway_ref": gateway_txn_id,             # مرجع بوابة (قد يكون session id في بوابات حقيقية)
#             "raw_response": _safe_json({"simulated": True}, fallback="{}"),  # تخزين بيانات للتدقيق
#             "created_at": now(),
#         }

#         # إنشاء وثيقة Payment Transaction بعد تنقية الحقول
#         txn = frappe.get_doc(_filter_payload_by_meta("Payment Transaction", txn_payload))
#         txn.insert(ignore_permissions=True)

#         # ---------------------------------------------------------------------
#         # 17) ربط Payment بالـ Transaction وتخزين gateway_ref
#         # ---------------------------------------------------------------------
#         _db_set("Payment", payment.name, {
#             "transaction_id": txn.name,     # Link إلى Payment Transaction.name
#             "gateway_ref": gateway_txn_id,  # مرجع يمكن استخدامه للبحث لاحقاً
#             "payment_method": method,
#         })

#         # ---------------------------------------------------------------------
#         # 18) تثبيت التغييرات في قاعدة البيانات
#         # ---------------------------------------------------------------------
#         # commit يضمن أن Payment و Payment Transaction تم حفظهما نهائياً
#         frappe.db.commit()

#         # ---------------------------------------------------------------------
#         # 19) إرجاع استجابة نجاح للعميل (Flutter)
#         # ---------------------------------------------------------------------
#         return resp_success(
#             {
#                 "payment_id": payment.name,
#                 "payment_transaction_id": txn.name,
#                 "transaction_id": gateway_txn_id,
#                 "amount": total,
#                 "currency": getattr(cart, "currency", None),
#                 "status": "Pending",
#             },
#             "Payment initiated",
#         )

#     # -------------------------------------------------------------------------
#     # 20) معالجة الأخطاء (Exception handling)
#     # -------------------------------------------------------------------------
#     except frappe.ThrottledError:
#         # ThrottledError يأتي من _rate_limit عند تجاوز الحد
#         frappe.db.rollback()
#         return resp_error("Too many requests. Please retry later.", 429)

#     except APIError as e:
#         # APIError استثناء مخصص عندك يحمل status_code غالباً
#         frappe.db.rollback()
#         return resp_error(str(e), getattr(e, "status_code", 422))

#     except Exception as e:
#         # أي خطأ غير متوقع
#         frappe.db.rollback()

#         # _as_validation_error يحدد إن كان الخطأ من نوع أخطاء التحقق (422)
#         if _as_validation_error(e):
#             return resp_error(str(e), 422)

#         # frappe.log_error:
#         # - يسجل traceback داخل النظام
#         # - ويرجع مستند Error Log (في الغالب) يحتوي name كمرجع
#         err = frappe.log_error(frappe.get_traceback(), "Payment Create Error")
#         ref = getattr(err, "name", None) or str(err)

#         # لا نكشف تفاصيل حساسة للعميل، فقط نعطي مرجع Error ID
#         return resp_error(f"Internal server error. Error ID: {ref}", 500)




# @frappe.whitelist(methods=["POST"])  # ✅ Frappe: السماح باستدعاء الدالة عبر HTTP API وتقييدها على POST فقط
# @require_api_key                     # ✅ ديكوريتر مخصص: يتحقق من API Key ويحدد المستخدم (frappe.local.request_user)
# def payment_confirm(
#     payment_id=None,
#     transaction_id=None,      # معرّف معاملة البوابة (مثلاً Stripe PaymentIntent: pi_...)
#     status=None,              # الحالة القادمة من البوابة/التطبيق (Success/Failed/Pending...)
#     gateway_ref=None,         # مرجع إضافي من البوابة (مثل session id) - اختياري
#     cart_id=None,             # قد نحتاجه لإغلاق الدفع على سلة محددة (خصوصاً لو Payment لا يحوي cart)
#     **kwargs
# ):
#     """
#     العربية: تأكيد حالة الدفع (Payment Confirmation) بشكل متوافق مع بوابات مثل Stripe ومع اختلافات DocTypes.

#     الفكرة الأساسية:
#     - هذه الدالة لا "تنشئ" الدفع، بل تؤكد نتيجة الدفع الذي تم إنشاؤه مسبقًا عبر payment_create.
#     - تُحدّث Payment و Payment Transaction بالحالة الجديدة.
#     - إذا كانت الحالة Success: تستدعي المنطق المركزي _finalize_success_payment
#       لتحويل السلة إلى Zakat Record + Receipt + PDF ثم إغلاق السلة وإنشاء سلة جديدة.

#     لماذا نحتاجها؟
#     - لأن Flutter/بوابة الدفع قد ترسل "نجح" أو "فشل"، ونظامك يجب أن يسجل ذلك رسمياً.
#     - ولأننا نريد Idempotency: لو تكرر confirm لا ينشئ إيصالات/سجلات جديدة.
#     """

#     try:
#         # ---------------------------------------------------------------------
#         # 1) تحديد المستخدم الحالي والتحقق من أنه ليس Guest
#         # ---------------------------------------------------------------------
#         # _get_current_user يعتمد على user الذي وضعه require_api_key في frappe.local.request_user
#         user = _get_current_user()

#         # في Frappe "Guest" يعني غير مصادق => نرفض
#         if not user or user == "Guest":
#             frappe.db.rollback()  # rollback احتياطي: لو كان هناك transaction مفتوح
#             return resp_error("Unauthorized", 401)

#         # ---------------------------------------------------------------------
#         # 2) التحقق من وجود status (مطلوب)
#         # ---------------------------------------------------------------------
#         # بدون status لا يمكننا تحديث حالة الدفع أو اتخاذ قرار "نغلق الدفع أم لا"
#         if not status:
#             frappe.db.rollback()
#             return resp_error("status is required", 422)

#         # ---------------------------------------------------------------------
#         # 3) توحيد/تطبيع status (Normalize)
#         # ---------------------------------------------------------------------
#         # _normalize_status يحول قيم متعددة إلى مجموعة ثابتة:
#         # - "paid" -> "Success"
#         # - "cancelled" -> "Failed"
#         # - "processing" -> "Pending"
#         normalized_status = _normalize_status(status)

#         # ---------------------------------------------------------------------
#         # 4) Lookup Payment: العثور على Payment الصحيح بأكثر من طريقة
#         # ---------------------------------------------------------------------
#         # لماذا أكثر من طريقة؟
#         # لأن بوابات الدفع تختلف:
#         # - أحياناً Flutter يملك payment_id الداخلي ويرسله
#         # - أحياناً لدينا gateway_ref (مثلاً Stripe session id)
#         # - أحياناً لدينا transaction_id الخاص بالبوابة (pi_...) ونحتاج نبحث عبر Payment Transaction
#         payment = None
#         txn = None

#         # 4.1) الطريقة الأولى: payment_id مباشر (الأوضح والأفضل لو متوفر)
#         # frappe.db.exists("Payment", payment_id): تحقق سريع أن السجل موجود
#         if payment_id and frappe.db.exists("Payment", payment_id):
#             # frappe.get_doc: يجلب وثيقة Payment كاملة
#             payment = frappe.get_doc("Payment", payment_id)

#         # 4.2) الطريقة الثانية: gateway_ref (مرجع البوابة) يطابق Payment.gateway_ref
#         # frappe.db.get_value: يرجع اسم سجل واحد يطابق الفلاتر
#         if not payment and gateway_ref:
#             p_name = frappe.db.get_value("Payment", {"gateway_ref": gateway_ref}, "name")
#             if p_name:
#                 payment = frappe.get_doc("Payment", p_name)

#         # 4.3) الطريقة الثالثة: transaction_id (قد يكون pi_... أو TXN-...)
#         # احتمالين:
#         # (A) ربما Payment.gateway_ref == transaction_id (حسب تصميمك)
#         # (B) أو نبحث في Payment Transaction.transaction_id ثم نصل إلى Payment عبر الحقل payment
#         if not payment and transaction_id:
#             # (A) جرّب أن يكون transaction_id مخزن في Payment.gateway_ref
#             p_name = frappe.db.get_value("Payment", {"gateway_ref": transaction_id}, "name")
#             if p_name:
#                 payment = frappe.get_doc("Payment", p_name)
#             else:
#                 # (B) ابحث عن Payment Transaction تحمل هذا transaction_id
#                 ptx_name = frappe.db.get_value("Payment Transaction", {"transaction_id": transaction_id}, "name")
#                 if ptx_name:
#                     # جلب وثيقة المعاملة
#                     txn = frappe.get_doc("Payment Transaction", ptx_name)

#                     # txn.payment عادة Link إلى Payment.name
#                     p_name = getattr(txn, "payment", None)

#                     # تحقق أن Payment موجود ثم اجلبه
#                     if p_name and frappe.db.exists("Payment", p_name):
#                         payment = frappe.get_doc("Payment", p_name)

#         # إذا فشلنا في العثور على Payment بأي طريقة => لا نستطيع التأكيد
#         if not payment:
#             frappe.db.rollback()
#             return resp_error("Payment not found using given identifiers", 404)

#         # ---------------------------------------------------------------------
#         # 5) Authorization: التأكد أن Payment يخص المستخدم الحالي
#         # ---------------------------------------------------------------------
#         # _has_field يفحص وجود الحقل قبل استخدامه (للتوافق مع اختلاف DocTypes)
#         # إذا Payment عندك فيه حقل user، نتحقق من الملكية
#         if _has_field("Payment", "user") and getattr(payment, "user", None) != user:
#             frappe.db.rollback()
#             return resp_error("You are not allowed to confirm this payment", 403)

#         # ---------------------------------------------------------------------
#         # 6) Row lock (best effort): قفل صف Payment لتجنب سباق التحديث (Race Condition)
#         # ---------------------------------------------------------------------
#         # في الأنظمة المالية، قد يصل confirm مرتين متزامنًا:
#         # - من Flutter
#         # - ومن Webhook
#         # إذا لم نقفل السجل قد ننشئ إيصالين أو نغلق سلة مرتين
#         #
#         # SELECT ... FOR UPDATE:
#         # - يقفل الصف حتى نهاية المعاملة transaction
#         # - "best effort" لأن بعض قواعد البيانات/الإعدادات قد لا تسمح أو قد تفشل
#         try:
#             frappe.db.sql("SELECT name FROM `tabPayment` WHERE name=%s FOR UPDATE", (payment.name,))
#         except Exception:
#             # لو فشل القفل لا نكسر النظام، لكن نكون أقل حماية ضد السباق
#             pass

#         # ---------------------------------------------------------------------
#         # 7) Idempotency: إذا كان Payment Success ومعه receipt مسبقاً نرجع نجاح مباشرة
#         # ---------------------------------------------------------------------
#         # هذا يمنع:
#         # - إنشاء receipt جديد
#         # - إنشاء Zakat Record جديد
#         # - إغلاق سلة ثانية
#         # عند تكرار confirm بسبب إعادة الإرسال أو network retry
#         if getattr(payment, "payment_status", None) == "Success" and getattr(payment, "receipt", None):
#             frappe.db.commit()  # نثبت أي شيء (غالبًا لا يوجد تغييرات هنا، لكن لضمان الخروج clean)
#             return resp_success(
#                 {
#                     "payment_id": payment.name,
#                     "status": "Success",
#                     "receipt_id": payment.receipt,
#                     "receipt_url": getattr(payment, "receipt_url", None),
#                     "gateway_ref": getattr(payment, "gateway_ref", None),
#                     "payment_transaction_id": getattr(payment, "transaction_id", None),
#                 },
#                 "Already confirmed",
#             )

#         # ---------------------------------------------------------------------
#         # 8) Load linked Payment Transaction (إن لم تكن محملة مسبقاً)
#         # ---------------------------------------------------------------------
#         # في Payment DocType غالبًا transaction_id هو Link -> Payment Transaction.name
#         # إذا txn لم يُحدد في lookup أعلاه، نحاول تحميله من Payment.transaction_id
#         if not txn:
#             linked_txn_name = getattr(payment, "transaction_id", None)
#             if linked_txn_name and frappe.db.exists("Payment Transaction", linked_txn_name):
#                 txn = frappe.get_doc("Payment Transaction", linked_txn_name)

#         # ---------------------------------------------------------------------
#         # 9) تحديث Payment بالحالة الجديدة (دائمًا)
#         # ---------------------------------------------------------------------
#         # حتى لو الحالة Failed أو Pending، يجب أن نسجلها داخلياً
#         #
#         # resolved_gateway_ref:
#         # - نختار أول قيمة متاحة من gateway_ref أو transaction_id أو القيمة الحالية في Payment
#         # الهدف: حفظ أفضل مرجع ممكن للبحث والتتبع لاحقاً
#         resolved_gateway_ref = (gateway_ref or transaction_id or getattr(payment, "gateway_ref", None))

#         # _db_set: تحديث آمن لا يكتب إلا حقول موجودة في DocType
#         _db_set("Payment", payment.name, {
#             "payment_status": normalized_status,     # Success/Failed/Pending/Refunded
#             "gateway_ref": resolved_gateway_ref,     # مرجع بوابة/جلسة/معرف
#             "applied_at": now(),                     # وقت تطبيق التحديث (إن كان الحقل موجوداً)
#         })

#         # ---------------------------------------------------------------------
#         # 10) تحديث Payment Transaction (إن كانت موجودة/مرتبطة)
#         # ---------------------------------------------------------------------
#         # إذا txn موجودة، نحدّث status ونضع raw_response للتتبع
#         if txn:
#             _db_set("Payment Transaction", txn.name, {
#                 "status": normalized_status,
#                 "raw_response": _safe_json(
#                     {"status": normalized_status, "gateway_ref": resolved_gateway_ref},
#                     fallback="{}",
#                 ),
#             })

#         # ---------------------------------------------------------------------
#         # 11) إذا الحالة ليست Success: نتوقف بأمان
#         # ---------------------------------------------------------------------
#         # لماذا نتوقف؟
#         # - لأن finalize_success_payment يجب أن يحدث فقط عند نجاح الدفع
#         # - في حالات Failed/Pending نسجل الحالة ثم ننهي
#         if normalized_status != "Success":
#             frappe.db.commit()  # تثبيت تحديث الحالة
#             return resp_success(
#                 {
#                     "payment_id": payment.name,
#                     "status": normalized_status,
#                     "payment_transaction_id": getattr(payment, "transaction_id", None),
#                 },
#                 "Payment updated",
#             )

#         # ---------------------------------------------------------------------
#         # 12) إذا الحالة Success: نغلق الدفع عبر المنطق المركزي finalize
#         # ---------------------------------------------------------------------
#         # gateway_txn_id: أفضل معرف نرسله لمنطق finalize ليخزن كمرجع بوابة
#         gateway_txn_id = transaction_id or gateway_ref or getattr(payment, "gateway_ref", None)

#         # _finalize_success_payment:
#         # - يحوّل السلة إلى Zakat Record + Receipt + PDF (strict)
#         # - يحدث Payment/PTX إن لزم
#         # - يغلق السلة وينشئ سلة جديدة
#         final_info = _finalize_success_payment(
#             user=user,
#             payment=payment,
#             txn=txn,
#             cart_id=cart_id,
#             gateway_transaction_id=gateway_txn_id,
#             gateway_payload={"status": "Success", "gateway_txn_id": gateway_txn_id},
#         )

#         # ---------------------------------------------------------------------
#         # 13) إذا finalize رجّع resp_error (dict status=error) نمرره كما هو
#         # ---------------------------------------------------------------------
#         # لأن finalize قد يقوم بـ rollback داخليًا ويعيد رسالة واضحة
#         if isinstance(final_info, dict) and final_info.get("status") == "error":
#             return final_info

#         # ---------------------------------------------------------------------
#         # 14) ضمان أن Payment أصبح Success نهائيًا (Final safety update)
#         # ---------------------------------------------------------------------
#         # أحياناً قبل finalize سجلنا status، لكن هنا نثبت “الحالة النهائية”
#         _db_set("Payment", payment.name, {
#             "payment_status": "Success",
#             "gateway_ref": gateway_txn_id,
#             "applied_at": now(),
#         })

#         # تثبيت كل التغييرات التي تمت أثناء هذه العملية
#         frappe.db.commit()

#         # ---------------------------------------------------------------------
#         # 15) إرجاع استجابة نجاح شاملة لـ Flutter
#         # ---------------------------------------------------------------------
#         # final_info يحتوي:
#         # - zakat_record_id
#         # - receipt_id
#         # - receipt_url (PDF)
#         # - new_cart_id
#         # - amount
#         return resp_success(
#             {
#                 "payment_id": payment.name,
#                 "payment_transaction_id": getattr(payment, "transaction_id", None),
#                 "zakat_record_id": final_info.get("zakat_record_id"),
#                 "status": "Success",
#                 "receipt_id": final_info.get("receipt_id"),
#                 "receipt_url": final_info.get("receipt_url"),
#                 "transaction_id": gateway_txn_id,
#                 "new_cart_id": final_info.get("new_cart_id"),
#                 "amount": final_info.get("amount"),
#             },
#             "Payment confirmed successfully",
#         )

#     # -------------------------------------------------------------------------
#     # 16) معالجة الأخطاء
#     # -------------------------------------------------------------------------
#     except APIError as e:
#         # APIError استثناء مخصص عندك قد يحمل status_code
#         frappe.db.rollback()
#         return resp_error(str(e), getattr(e, "status_code", 422))

#     except Exception as e:
#         # أي خطأ غير متوقع
#         frappe.db.rollback()

#         # إن كان خطأ تحقق (Validation) نعيد 422 برسالة واضحة
#         if _as_validation_error(e):
#             return resp_error(str(e), 422)

#         # log_error يسجل traceback داخل Error Log
#         frappe.log_error(frappe.get_traceback(), "Payment Confirm Error")
#         return resp_error("Internal server error", 500)



# @frappe.whitelist(allow_guest=True, methods=["GET"])
# # ✅ Frappe: هذه الدالة "عامة" (Public) ويمكن استدعاؤها بدون تسجيل دخول (Guest)
# # allow_guest=True مهم لأن بوابة الدفع (أو المتصفح) قد يعيد توجيه المستخدم بدون API Key
# # methods=["GET"] يعني: هذه النقطة مصممة لتكون Redirect endpoint عبر GET فقط
# def handle_payment_return(transaction_id=None, status="Success", **kwargs):
#     """
#     العربية: نقطة رجوع/إعادة توجيه عامة (Public Redirect Endpoint) تعمل بـ GET فقط.

#     الهدف العملي:
#     - بعد أن ينتهي المستخدم من صفحة الدفع (بوابة الدفع/المتصفح)، يتم توجيهه لهذا الرابط.
#     - نحن لا ننهي الدفع هنا (لا نسجل Success نهائيًا داخل النظام)؛
#       بل نقوم فقط بعمل Redirect إلى تطبيق Flutter عبر Deep Link ثابت.
#     - التطبيق Flutter يستقبل transaction_id + status ثم يستدعي payment_confirm لتأكيد الدفع داخل السيرفر.

#     لماذا هذا التصميم؟
#     - لأن redirect في المتصفح ليس مكانًا مناسبًا لإتمام منطق مالي ثقيل.
#     - ولأننا نريد endpoint بسيط وآمن (Hardened) لا يقوم إلا بالتوجيه.
#     """

#     try:
#         # ---------------------------------------------------------------------
#         # 1) فرض نوع الطلب GET كطبقة حماية إضافية (Defense in Depth)
#         # ---------------------------------------------------------------------
#         # رغم أن whitelist يقيّد GET، إلا أن enforce هنا يزيد الصرامة أثناء التشغيل
#         _enforce_http_method({"GET"})

#         # ---------------------------------------------------------------------
#         # 2) Rate limiting حسب IP لمنع الإساءة
#         # ---------------------------------------------------------------------
#         # _get_client_ip يستخرج IP العميل من headers أو remote_addr
#         ip = _get_client_ip()

#         # _rate_limit يستخدم frappe.cache() لعدّ الزيارات لهذا endpoint
#         # لأن هذا endpoint عام allow_guest=True فهو أكثر عرضة للإساءة
#         _rate_limit(f"return:{ip}", _RATE_LIMIT_MAX_CALLS_RETURN, _RATE_LIMIT_WINDOW_SEC)

#         # ---------------------------------------------------------------------
#         # 3) دعم مفاتيح قديمة (Legacy compatibility)
#         # ---------------------------------------------------------------------
#         # بعض بوابات الدفع أو نسخ قديمة من التكامل قد ترسل المعرف باسم token أو paymentId
#         # لذلك لو transaction_id لم يصل بالاسم الجديد، نحاول التقاطه من kwargs
#         if not transaction_id:
#             transaction_id = kwargs.get("token") or kwargs.get("paymentId")

#         # إذا لا يزال غير موجود => لا يمكن التوجيه لتطبيق Flutter بشكل صحيح
#         if not transaction_id:
#             # هنا نرجع نص بسيط لأن هذا endpoint قد يُفتح في متصفح
#             return "Error: Transaction ID is missing."

#         # ---------------------------------------------------------------------
#         # 4) التحقق الصارم من transaction_id (Validation)
#         # ---------------------------------------------------------------------
#         # _validate_gateway_txn:
#         # - ينظف المدخل
#         # - يتأكد أنه يطابق Regex آمن (حروف/أرقام و - _)
#         # الهدف:
#         # - منع إدخال نصوص ضارة أو طويلة أو غير متوقعة
#         # - ضمان أن ما نضعه داخل deep link ليس قابلًا للحقن
#         tx = _validate_gateway_txn(transaction_id, "transaction_id")

#         # ---------------------------------------------------------------------
#         # 5) Normalize status ثم تقنينه ضمن حالات مسموحة
#         # ---------------------------------------------------------------------
#         # _normalize_status يوحّد القيم (paid -> Success، cancelled -> Failed، processing -> Pending)
#         st = _normalize_status(status)

#         # _ALLOWED_CONFIRM_STATUS قائمة بيضاء للحالات المسموحة فقط
#         # لو جاءت حالة غريبة (مثلاً "weird_status") نضعها Pending بدل تمرير شيء غير متوقع للتطبيق
#         if st not in _ALLOWED_CONFIRM_STATUS:
#             st = "Pending"

#         # ---------------------------------------------------------------------
#         # 6) بناء Deep Link ثابت (Fixed scheme) لمنع Open Redirect
#         # ---------------------------------------------------------------------
#         # "Open Redirect" يعني: مهاجم يمرر URL خارجي ويجبر السيرفر يعيد توجيه المستخدم له
#         # هنا نحن لا نسمح بإرسال "redirect_url" من المستخدم
#         # بل نستخدم scheme ثابت: zakat3://
#         #
#         # هذا deep link سيستقبله Flutter (إذا تم ربط scheme داخل التطبيق)
#         # ثم Flutter سينتقل لشاشة payment-callback ويقرأ query params:
#         # - transaction_id
#         # - status
#         app_deep_link = f"zakat3://payment-callback?transaction_id={tx}&status={st}"

#         # ---------------------------------------------------------------------
#         # 7) تنفيذ redirect في Frappe
#         # ---------------------------------------------------------------------
#         # frappe.local.response هو كائن الاستجابة الحالي في Frappe
#         # بوضع:
#         # - type = "redirect"
#         # - location = URL
#         # سيقوم Frappe بإرجاع HTTP redirect للعميل (المتصفح)
#         frappe.local.response["type"] = "redirect"
#         frappe.local.response["location"] = app_deep_link

#         # return بدون قيمة لأن Frappe سيتولى الرد كـ redirect
#         return

#     except frappe.ThrottledError:
#         # ---------------------------------------------------------------------
#         # 8) إذا تجاوزنا rate limit
#         # ---------------------------------------------------------------------
#         # هنا نرجع نص بسيط لأنه endpoint عام ويُفتح في متصفح
#         return "Error: Too many requests. Please retry later."

#     except Exception:
#         # ---------------------------------------------------------------------
#         # 9) أي خطأ غير متوقع
#         # ---------------------------------------------------------------------
#         # log_error يسجل stacktrace في Error Log داخل Frappe
#         frappe.log_error(frappe.get_traceback(), "handle_payment_return Error")
#         return "Error: Something went wrong."
