# import json
# import frappe
# import stripe
# from frappe.utils import get_url, now_datetime, flt

# # =========================================================
# # Stripe Integration (TEST)
# # - Stripe Checkout عادة لا يدعم YER
# # - نحن نخزن داخل النظام YER
# # - ونشحن Stripe بعملة مدعومة (USD) بتحويل تجريبي
# # =========================================================

# STRIPE_CHECKOUT_CURRENCY = "usd"

# # تحويل تجريبي فقط (غيّره كما تريد)
# # مثال: 1 USD = 2500 YER
# TEST_USD_TO_YER = 2500.0


# # ------------------------------
# # Helpers
# # ------------------------------
# def _json_dumps_safe(obj):
#     return json.dumps(obj, default=str, ensure_ascii=False)


# def _get_stripe_settings():
#     """
#     DocType عندك صار فيه أكثر من سجل
#     فنأخذ دائمًا آخر سجل معدل (الأحدث)
#     """
#     rows = frappe.get_all(
#         "Stripe Settings",
#         fields=["name", "modified"],
#         order_by="modified desc",
#         limit=1
#     )
#     if not rows:
#         frappe.throw("Stripe Settings missing in Database")

#     settings = frappe.get_doc("Stripe Settings", rows[0].name)

#     if not int(settings.is_enabled or 0):
#         frappe.throw("Stripe is disabled")

#     return settings


# def _stripe_api_key_from_settings(settings):
#     sk = settings.get_password("test_secret_key")
#     if not sk:
#         frappe.throw("Stripe Secret Key is missing in Stripe Settings")
#     return sk


# def _convert_yer_to_usd_amount(amount_yer: float) -> float:
#     """
#     تحويل تجريبي: YER -> USD
#     Stripe يحتاج مبلغ صالح (غالباً >= 0.50$)
#     نحن نثبت الحد الأدنى $1.00 لتفادي أخطاء المبالغ الصغيرة
#     """
#     yer = flt(amount_yer)
#     usd = yer / TEST_USD_TO_YER if TEST_USD_TO_YER else 0
#     if usd <= 0:
#         frappe.throw("Converted USD amount is invalid. Check TEST_USD_TO_YER.")
#     if usd < 1.0:
#         usd = 1.0
#     return float(usd)


# def _create_failed_ptx(payment_doc, raw=None):
#     """
#     إنشاء Payment Transaction فاشلة (best-effort)
#     """
#     try:
#         ptx = frappe.new_doc("Payment Transaction")
#         ptx.transaction_id = "failed_" + frappe.generate_hash(length=10)
#         ptx.status = "Failed"
#         ptx.amount = flt(payment_doc.total_amount)
#         ptx.payment = payment_doc.name
#         ptx.gateway = "Stripe"
#         if raw is not None:
#             ptx.raw_response = _json_dumps_safe(raw)
#         ptx.insert(ignore_permissions=True)
#         return ptx
#     except Exception:
#         frappe.log_error("Failed to create failed PTX", "Stripe Integration")
#         return None


# def create_zakat_record_after_payment(payment_doc):
#     """
#     إنشاء سجل زكاة مدفوع مباشرة بعد نجاح الدفع
#     مهم: كود Zakat Record لازم يسمح بإنشاء Paid وهو جديد (is_new)
#     """
#     zr = frappe.new_doc("Zakat Record")
#     zr.user = payment_doc.user
#     zr.zakat_amount = flt(payment_doc.total_amount)
#     zr.currency = payment_doc.currency

#     zr.status = "Paid"
#     zr.amount_paid = flt(payment_doc.total_amount)
#     zr.outstanding_amount = 0

#     # Required + Unique
#     zr.order_number = payment_doc.name

#     try:
#         if payment_doc.metadata:
#             meta = json.loads(payment_doc.metadata)

#             if meta.get("zakat_type"):
#                 zr.zakat_type = meta.get("zakat_type")

#             if meta.get("calculation_snapshot"):
#                 zr.calculation_snapshot = meta.get("calculation_snapshot")

#             if meta.get("price_source"):
#                 zr.price_source = meta.get("price_source")

#             if meta.get("nisab") is not None:
#                 zr.nisab = flt(meta.get("nisab"))

#             if meta.get("valuation_date"):
#                 zr.valuation_date = meta.get("valuation_date")

#             if meta.get("notes"):
#                 zr.notes = meta.get("notes")
#     except Exception:
#         pass

#     zr.insert(ignore_permissions=True)
#     return zr


# # =========================================================
# # 1) Initiate: Create Checkout Session
# # =========================================================
# @frappe.whitelist()
# def initiate_stripe_payment(amount, currency="YER", order_metadata=None):
#     """
#     amount/currency هنا داخلي (YER)
#     Stripe سيتم شحنه بالدولار USD (تحويل تجريبي)
#     Returns:
#       { payment_url, payment_id, stripe_currency, stripe_amount }
#     """
#     try:
#         user = frappe.session.user

#         settings = _get_stripe_settings()
#         stripe.api_key = _stripe_api_key_from_settings(settings)

#         amount_yer = flt(amount)
#         if amount_yer <= 0:
#             frappe.throw("Amount must be > 0")

#         # Convert to USD for Stripe
#         amount_usd = _convert_yer_to_usd_amount(amount_yer)
#         unit_amount_cents = int(round(amount_usd * 100))

#         # Create internal Payment (YER)
#         payment = frappe.new_doc("Payment")
#         payment.user = user
#         payment.total_amount = amount_yer
#         payment.currency = currency
#         payment.payment_method = "stripe"
#         payment.payment_status = "Pending"
#         payment.gateway_ref = "WAITING_STRIPE"

#         meta = order_metadata or {}
#         meta.update({
#             "internal_currency": currency,
#             "internal_amount": amount_yer,
#             "stripe_currency": STRIPE_CHECKOUT_CURRENCY,
#             "stripe_amount": amount_usd,
#             "fx_rate_usd_to_yer": TEST_USD_TO_YER,
#         })
#         payment.metadata = _json_dumps_safe(meta)

#         payment.insert(ignore_permissions=True)

#         # Stripe will inject {CHECKOUT_SESSION_ID} automatically
#         callback_base = (
#             get_url()
#             + "/api/method/zakatpro_app.api.stripe_integration.handle_stripe_return"
#             + f"?payment_id={payment.name}"
#             + "&session_id={CHECKOUT_SESSION_ID}"
#         )

#         display_title = f"Zakat Payment: {payment.name} (YER {int(round(amount_yer))})"

#         checkout_session = stripe.checkout.Session.create(
#             payment_method_types=["card"],
#             line_items=[{
#                 "price_data": {
#                     "currency": STRIPE_CHECKOUT_CURRENCY,
#                     "product_data": {"name": display_title},
#                     "unit_amount": unit_amount_cents,
#                 },
#                 "quantity": 1,
#             }],
#             mode="payment",
#             success_url=callback_base + "&result=success",
#             cancel_url=callback_base + "&result=cancel",
#             client_reference_id=payment.name,
#             metadata={"payment_id": payment.name}
#         )

#         payment.gateway_ref = checkout_session.id
#         payment.save(ignore_permissions=True)

#         return {
#             "payment_url": checkout_session.url,
#             "payment_id": payment.name,
#             "stripe_currency": STRIPE_CHECKOUT_CURRENCY,
#             "stripe_amount": amount_usd
#         }

#     except Exception as e:
#         frappe.log_error(str(e), "Stripe Initiate Error")
#         return {"error": str(e)}


# # =========================================================
# # 2) Return Handler: Verify via Stripe Session
# # =========================================================
# @frappe.whitelist(allow_guest=True)
# def handle_stripe_return(payment_id, session_id=None, result=None):
#     """
#     Finalize payment after user returns from Stripe:
#     - On cancel -> mark failed + PTX failed
#     - On success -> verify via Stripe -> create PTX + Allocation + Zakat Record
#     """
#     try:
#         if not frappe.db.exists("Payment", payment_id):
#             return "Payment ID Not Found"

#         payment = frappe.get_doc("Payment", payment_id)

#         # Idempotency
#         if (payment.payment_status or "").lower() == "success":
#             return "ALREADY PROCESSED"

#         # If user cancelled
#         if (result or "").lower() in ("cancel", "canceled", "failed"):
#             payment.payment_status = "Failed"
#             payment.save(ignore_permissions=True)
#             _create_failed_ptx(payment, raw={"result": result, "session_id": session_id})
#             return "Payment Cancelled"

#         settings = _get_stripe_settings()
#         stripe.api_key = _stripe_api_key_from_settings(settings)

#         if not session_id:
#             payment.payment_status = "Failed"
#             payment.save(ignore_permissions=True)
#             _create_failed_ptx(payment, raw={"error": "missing_session_id"})
#             return "Missing session_id"

#         # Retrieve session from Stripe
#         session = stripe.checkout.Session.retrieve(session_id)

#         # Ensure session belongs to the same payment
#         if payment.gateway_ref and session.id != payment.gateway_ref:
#             payment.payment_status = "Failed"
#             payment.save(ignore_permissions=True)
#             _create_failed_ptx(payment, raw={"error": "session_mismatch", "session_id": session.id})
#             return "Session mismatch"

#         # Verify paid
#         if session.payment_status != "paid":
#             payment.payment_status = "Failed"
#             payment.save(ignore_permissions=True)
#             _create_failed_ptx(payment, raw=session)
#             return "Payment Not Paid"

#         # Mark Payment success (internal YER)
#         payment.payment_status = "Success"
#         payment.applied_at = now_datetime()
#         payment.save(ignore_permissions=True)

#         # Create Zakat Record as Paid
#         zr = create_zakat_record_after_payment(payment)

#         # Payment Intent is best txn id
#         gateway_txn_id = session.payment_intent or ("pi_" + frappe.generate_hash(length=14))

#         # Create Payment Transaction (amount = internal YER)
#         ptx = frappe.new_doc("Payment Transaction")
#         ptx.transaction_id = str(gateway_txn_id)
#         ptx.status = "Success"
#         ptx.amount = flt(payment.total_amount)
#         ptx.gateway = "Stripe"
#         ptx.payment = payment.name
#         ptx.zakat_record = zr.name
#         ptx.raw_response = _json_dumps_safe(session)
#         ptx.insert(ignore_permissions=True)

#         # Link PTX back to Payment
#         payment.transaction_id = ptx.name
#         payment.save(ignore_permissions=True)

#         # Allocation
#         allocation = frappe.new_doc("Payment Allocation")
#         allocation.payment = payment.name
#         allocation.zakat_record = zr.name
#         allocation.amount_applied = flt(payment.total_amount)
#         allocation.insert(ignore_permissions=True)

#         return "PAYMENT SUCCESSFUL"

#     except Exception as e:
#         frappe.log_error(f"Callback Error: {str(e)}", "Stripe Integration")
#         return f"System Error: {str(e)}"







# zakatpro_app/api/stripe_integration.py

# import json
# import frappe
# import stripe
# from frappe.utils import get_url, now_datetime, flt

# # Stripe Checkout غالبًا لا يدعم YER
# STRIPE_CHECKOUT_CURRENCY = "usd"

# # تحويل تجريبي: 1 USD = 2500 YER (غيره حسب رغبتك)
# TEST_USD_TO_YER = 2500.0


# # ------------------------------
# # Helpers
# # ------------------------------
# def _json_dumps_safe(obj):
#     return json.dumps(obj, default=str, ensure_ascii=False)


# def _get_latest_stripe_settings():
#     """
#     عندك أكثر من Row في Stripe Settings (مع أنها Single).
#     ناخذ آخر واحد معدل.
#     """
#     rows = frappe.get_all(
#         "Stripe Settings",
#         fields=["name", "modified"],
#         order_by="modified desc",
#         limit=1
#     )
#     if not rows:
#         frappe.throw("Stripe Settings missing in Database")

#     s = frappe.get_doc("Stripe Settings", rows[0].name)

#     if not int(s.is_enabled or 0):
#         frappe.throw("Stripe is disabled")

#     return s


# def _get_stripe_secret_key(s):
#     sk = s.get_password("test_secret_key")
#     if not sk:
#         frappe.throw("Stripe Secret Key is missing in Stripe Settings")
#     return sk


# def _convert_yer_to_usd_amount(y_amount_yer: float) -> float:
#     yer = flt(y_amount_yer)
#     if yer <= 0:
#         frappe.throw("Amount must be > 0")

#     usd = yer / TEST_USD_TO_YER if TEST_USD_TO_YER else 0
#     if usd <= 0:
#         frappe.throw("Converted USD amount is invalid. Check TEST_USD_TO_YER.")

#     # لتفادي مشاكل الحد الأدنى في Stripe
#     if usd < 1.0:
#         usd = 1.0

#     return float(usd)


# def _safe_load_json(s):
#     try:
#         return json.loads(s) if s else {}
#     except Exception:
#         return {}


# def _create_failed_ptx(payment_doc, raw=None):
#     try:
#         ptx = frappe.new_doc("Payment Transaction")
#         ptx.transaction_id = "failed_" + frappe.generate_hash(length=10)
#         ptx.status = "Failed"
#         ptx.amount = flt(payment_doc.total_amount)
#         ptx.payment = payment_doc.name
#         ptx.gateway = "Stripe"
#         if raw is not None:
#             ptx.raw_response = _json_dumps_safe(raw)
#         ptx.insert(ignore_permissions=True)
#         return ptx
#     except Exception:
#         frappe.log_error(frappe.get_traceback(), "Stripe: Failed PTX create")
#         return None


# def _finalize_cart_checkout(cart_id: str):
#     """
#     يغير حالة السلة إلى Checked Out
#     """
#     if not cart_id:
#         return

#     if not frappe.db.exists("Cart", cart_id):
#         return

#     cart = frappe.get_doc("Cart", cart_id)
#     cart.status = "Checked Out"
#     cart.save(ignore_permissions=True)


# def _copy_cart_items_to_zakat_record(cart_id: str, zakat_record_doc):
#     """
#     ينسخ عناصر Cart Item إلى Zakat Record Item
#     حسب doctype: zakat_record_item.json
#     """
#     if not cart_id:
#         return

#     if not frappe.db.exists("Cart", cart_id):
#         return

#     cart = frappe.get_doc("Cart", cart_id)
#     for ci in (cart.items or []):
#         # ci هو child row (Cart Item)
#         row = zakat_record_doc.append("items", {})
#         row.zakat_type = getattr(ci, "zakat_type", None) or zakat_record_doc.zakat_type
#         row.description = getattr(ci, "item_title", None) or "Zakat Item"
#         row.amount = flt(getattr(ci, "amount", 0))

#         # asset_value + item_data optional
#         row.asset_value = flt(getattr(ci, "base_amount", 0)) or 0
#         row.item_data = getattr(ci, "input_details", None) or ""


# def create_zakat_record_after_payment(payment_doc):
#     """
#     ✅ إنشاء Zakat Record مرة واحدة فقط باستخدام insert()
#     ✅ تعبئة كل الحقول قبل status=Paid
#     ✅ تعبئة items من cart_id الموجود في metadata
#     """
#     meta = _safe_load_json(payment_doc.metadata)

#     zr = frappe.new_doc("Zakat Record")
#     zr.user = payment_doc.user
#     zr.currency = payment_doc.currency or "YER"

#     zr.zakat_type = meta.get("zakat_type")
#     zr.calculation_snapshot = meta.get("calculation_snapshot")
#     zr.price_source = meta.get("price_source")

#     zr.nisab = flt(meta.get("nisab") or 0)
#     zr.valuation_date = meta.get("valuation_date")
#     zr.calculation_method = meta.get("calculation_method") or "auto"
#     zr.notes = meta.get("note") or meta.get("notes") or ""

#     zr.zakat_amount = flt(payment_doc.total_amount or 0)
#     zr.amount_paid = flt(payment_doc.total_amount or 0)
#     zr.outstanding_amount = 0

#     # required unique
#     zr.order_number = payment_doc.name

#     # انسخ عناصر السلة إلى items قبل Paid
#     cart_id = meta.get("cart_id")
#     _copy_cart_items_to_zakat_record(cart_id, zr)

#     # اجعل Paid آخر شيء قبل insert
#     zr.status = "Paid"

#     zr.insert(ignore_permissions=True)
#     return zr


# # =========================================================
# # 1) Initiate: Create Checkout Session
# # =========================================================
# @frappe.whitelist()
# def initiate_stripe_payment(amount, currency="YER", order_metadata=None):
#     """
#     amount/currency هنا INTERNAL (YER)
#     Stripe سيُحاسب USD بتحويل تجريبي
#     """
#     try:
#         user = frappe.session.user

#         settings = _get_latest_stripe_settings()
#         stripe.api_key = _get_stripe_secret_key(settings)

#         amount_yer = flt(amount)
#         amount_usd = _convert_yer_to_usd_amount(amount_yer)
#         unit_amount_cents = int(round(amount_usd * 100))

#         # 1) Payment header
#         payment = frappe.new_doc("Payment")
#         payment.user = user
#         payment.total_amount = amount_yer
#         payment.currency = currency
#         payment.payment_method = "stripe"
#         payment.payment_status = "Pending"
#         payment.gateway_ref = "WAITING_STRIPE"

#         meta = order_metadata or {}
#         meta.update({
#             "internal_currency": currency,
#             "internal_amount": amount_yer,
#             "stripe_currency": STRIPE_CHECKOUT_CURRENCY,
#             "stripe_amount": amount_usd,
#             "fx_rate_usd_to_yer": TEST_USD_TO_YER,
#         })
#         payment.metadata = _json_dumps_safe(meta)
#         payment.insert(ignore_permissions=True)

#         callback_base = (
#             get_url()
#             + "/api/method/zakatpro_app.api.stripe_integration.handle_stripe_return"
#             + f"?payment_id={payment.name}"
#             + "&session_id={CHECKOUT_SESSION_ID}"
#         )

#         display_title = f"Zakat Payment: {payment.name} (YER {int(round(amount_yer))})"

#         checkout_session = stripe.checkout.Session.create(
#             payment_method_types=["card"],
#             line_items=[{
#                 "price_data": {
#                     "currency": STRIPE_CHECKOUT_CURRENCY,
#                     "product_data": {"name": display_title},
#                     "unit_amount": unit_amount_cents,
#                 },
#                 "quantity": 1,
#             }],
#             mode="payment",
#             success_url=callback_base + "&result=success",
#             cancel_url=callback_base + "&result=cancel",
#             client_reference_id=payment.name,
#             metadata={"payment_id": payment.name},
#         )

#         payment.gateway_ref = checkout_session.id
#         payment.save(ignore_permissions=True)

#         return {
#             "payment_url": checkout_session.url,
#             "payment_id": payment.name,
#             "stripe_currency": STRIPE_CHECKOUT_CURRENCY,
#             "stripe_amount": amount_usd
#         }

#     except Exception as e:
#         frappe.log_error(frappe.get_traceback(), "Stripe Initiate Error")
#         return {"error": str(e)}


# # =========================================================
# # 2) Return Handler: Verify via Stripe Session
# # =========================================================
# @frappe.whitelist(allow_guest=True)
# def handle_stripe_return(payment_id, session_id=None, result=None):
#     try:
#         if not frappe.db.exists("Payment", payment_id):
#             return "Payment ID Not Found"

#         payment = frappe.get_doc("Payment", payment_id)

#         # idempotent
#         if (payment.payment_status or "").lower() == "success":
#             return "PAYMENT SUCCESSFUL"

#         settings = _get_latest_stripe_settings()
#         stripe.api_key = _get_stripe_secret_key(settings)

#         if not session_id:
#             payment.payment_status = "Failed"
#             payment.save(ignore_permissions=True)
#             _create_failed_ptx(payment, raw={"error": "missing_session_id"})
#             return "Missing session_id"

#         session = stripe.checkout.Session.retrieve(session_id)

#         # تأكد أن الجلسة تخص نفس الدفع
#         if payment.gateway_ref and session.id != payment.gateway_ref:
#             payment.payment_status = "Failed"
#             payment.save(ignore_permissions=True)
#             _create_failed_ptx(payment, raw={"error": "session_mismatch", "session_id": session.id})
#             return "Session mismatch"

#         if session.payment_status != "paid":
#             payment.payment_status = "Failed"
#             payment.save(ignore_permissions=True)
#             _create_failed_ptx(payment, raw=session)
#             return "Payment Not Paid"

#         # ✅ Update Payment
#         payment.payment_status = "Success"
#         payment.applied_at = now_datetime()
#         payment.save(ignore_permissions=True)

#         # ✅ Create Zakat Record (Paid) مرة واحدة فقط
#         zr = create_zakat_record_after_payment(payment)

#         # ✅ Create PTX (amount = INTERNAL YER)
#         gateway_txn_id = session.payment_intent or ("pi_" + frappe.generate_hash(length=14))

#         ptx = frappe.new_doc("Payment Transaction")
#         ptx.transaction_id = str(gateway_txn_id)
#         ptx.status = "Success"
#         ptx.amount = flt(payment.total_amount)
#         ptx.gateway = "Stripe"
#         ptx.payment = payment.name
#         ptx.zakat_record = zr.name
#         ptx.raw_response = _json_dumps_safe(session)
#         ptx.insert(ignore_permissions=True)

#         # ✅ Link PTX to Payment
#         payment.transaction_id = ptx.name
#         payment.save(ignore_permissions=True)

#         # ✅ Allocation
#         allocation = frappe.new_doc("Payment Allocation")
#         allocation.payment = payment.name
#         allocation.zakat_record = zr.name
#         allocation.amount_applied = flt(payment.total_amount)
#         allocation.created_at = now_datetime()
#         allocation.insert(ignore_permissions=True)

#         # ✅ Mark cart checked out
#         meta = _safe_load_json(payment.metadata)
#         _finalize_cart_checkout(meta.get("cart_id"))

#         return "PAYMENT SUCCESSFUL"

#     except Exception as e:
#         frappe.log_error(frappe.get_traceback(), "Stripe Integration Callback Error")
#         return f"System Error: {str(e)}"



















# apps/zakatpro_app/zakatpro_app/api/stripe_integration.py

# import json
# import frappe
# import stripe

# from urllib.parse import quote
# from frappe.utils import get_url, now_datetime, nowdate, flt


# # =========================================================
# # Stripe Integration (TEST)
# # =========================================================
# # ملاحظة العملات:
# # Stripe Checkout غالباً لا يدعم YER. لذلك:
# # - داخل نظامك: تبقى العملة YER والمبلغ YER
# # - في Stripe: نستخدم USD بمعدل تجريبي للتحويل
# STRIPE_CHECKOUT_CURRENCY = "usd"
# TEST_USD_TO_YER = 2500.0  # 1 USD = 2500 YER (اختبار)


# # =========================================================
# # Receipt PDF helpers (use unified receipt generator)
# # =========================================================
# from zakatpro_app.api.zakat_receipt import (
#     _ensure_receipt_pdf as _ensure_receipt_pdf_unified,
#     _get_receipt_pdf_attach_fieldname as _get_receipt_pdf_attach_fieldname_unified,
# )


# # ------------------------------
# # Helpers
# # ------------------------------
# def _json_dumps_safe(obj):
#     return json.dumps(obj, default=str, ensure_ascii=False)


# def _safe_json_loads(s):
#     try:
#         return json.loads(s) if s else {}
#     except Exception:
#         return {}


# def _get_stripe_settings_latest():
#     """
#     Stripe Settings قد يكون NOT Single عندك وطلع أكثر من صف.
#     نأخذ أحدث سجل (modified desc).
#     """
#     rows = frappe.get_all(
#         "Stripe Settings",
#         fields=["name", "modified"],
#         order_by="modified desc",
#         limit=1
#     )
#     if not rows:
#         frappe.throw("Stripe Settings not found")

#     settings = frappe.get_doc("Stripe Settings", rows[0].name)

#     if not int(settings.is_enabled or 0):
#         frappe.throw("Stripe is disabled")

#     return settings


# def _get_secret_key(settings):
#     sk = None
#     try:
#         sk = settings.get_password("test_secret_key")
#     except Exception:
#         sk = getattr(settings, "test_secret_key", None)

#     if not sk:
#         frappe.throw("Stripe test_secret_key is missing in Stripe Settings")
#     return sk


# def _convert_yer_to_usd(y_amount_yer: float) -> float:
#     yer = flt(y_amount_yer)
#     if yer <= 0:
#         frappe.throw("Amount must be > 0")

#     if not TEST_USD_TO_YER or TEST_USD_TO_YER <= 0:
#         frappe.throw("TEST_USD_TO_YER invalid")

#     usd = yer / TEST_USD_TO_YER

#     # Clamp minimum for test checkout
#     if usd < 1.0:
#         usd = 1.0
#     return float(usd)


# def _db_set(doctype, name, values: dict):
#     """
#     تحديث صلب بدون save() (يتفادى Locks/Validate أحياناً)
#     """
#     for k, v in (values or {}).items():
#         frappe.db.set_value(doctype, name, k, v, update_modified=True)


# def _ensure_payment_exists(payment_id):
#     if not frappe.db.exists("Payment", payment_id):
#         frappe.throw(f"Payment not found: {payment_id}")
#     return frappe.get_doc("Payment", payment_id)


# # ------------------------------
# # Receipt strict helpers
# # ------------------------------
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
#     info = _ensure_receipt_pdf_unified(receipt_doc, zakat_doc, user)
#     pdf_url = (info or {}).get("pdf_url")

#     if not pdf_url:
#         try:
#             receipt_doc.reload()
#         except Exception:
#             pass
#         pdf_url = _get_receipt_pdf_url(receipt_doc)

#     if not pdf_url:
#         raise frappe.ValidationError("Receipt PDF was not generated/attached (pdf_file is empty).")

#     return pdf_url


# def _create_receipt(user, amount, zakat_record_id, order_ref=None):
#     if not frappe.db.exists("DocType", "Receipt"):
#         frappe.throw("Receipt DocType is not installed/configured")

#     r = frappe.new_doc("Receipt")
#     r.receipt_number = f"RC-{frappe.generate_hash(10)}"
#     r.user = user
#     r.zakat_record = zakat_record_id
#     r.amount = flt(amount)
#     r.breakdown = "[]"
#     r.created_at = now_datetime()
#     r.issued_at = now_datetime()
#     r.status = "Issued"
#     r.reference = order_ref or zakat_record_id
#     r.insert(ignore_permissions=True)
#     return r


# # ------------------------------
# # Cart + items helpers
# # ------------------------------
# def _close_cart_if_exists(cart_id: str):
#     """
#     ✅ FIX: عندك DocType اسمه Cart (tabCart / tabCart Item).
#     لا نستخدم "Zakat Cart" نهائياً.
#     """
#     if not cart_id:
#         return
#     if not frappe.db.exists("Cart", cart_id):
#         return

#     doc = frappe.get_doc("Cart", cart_id)

#     if hasattr(doc, "status"):
#         doc.status = "Checked Out"

#     if hasattr(doc, "updated_at"):
#         doc.updated_at = now_datetime()

#     doc.save(ignore_permissions=True)


# def _fill_zakat_record_items_from_cart(zr, cart_id: str):
#     """
#     يعبي جدول items داخل Zakat Record من tabCart Item
#     ✅ ويقوم بتنظيف calculation_snapshot إذا كان غير موجود (حتى لا يطيّح PDF)
#     """
#     if not cart_id:
#         return

#     rows = frappe.get_all(
#         "Cart Item",
#         filters={"parent": cart_id},
#         fields=["name", "item_title", "amount", "calculation_snapshot", "zakat_type"],
#         order_by="creation asc",
#         limit_page_length=500
#     )
#     if not rows:
#         return

#     if not hasattr(zr, "items"):
#         return

#     for r in rows:
#         child = zr.append("items", {})

#         if hasattr(child, "zakat_type"):
#             child.zakat_type = r.get("zakat_type") or getattr(zr, "zakat_type", None)

#         if hasattr(child, "description"):
#             child.description = r.get("item_title") or ""

#         if hasattr(child, "amount"):
#             child.amount = flt(r.get("amount"))

#         # ✅ التعديل هنا
#         if hasattr(child, "item_data"):
#             snap_id = r.get("calculation_snapshot")
#             if snap_id and not frappe.db.exists("Calculation Snapshot", snap_id):
#                 r["calculation_snapshot"] = None
#             child.item_data = _json_dumps_safe(r)


# def _create_payment_allocations_from_cart(payment_id, zakat_record_id, cart_id: str):
#     """
#     ✅ FIX: احترام شرط DocType:
#     Allocation must reference exactly ONE target: cart_item XOR zakat_record

#     - إذا عندنا cart_item: نخزّن cart_item فقط (ولا نخزن zakat_record)
#     - إذا ما عندنا cart_item: نخزّن zakat_record فقط
#     """
#     if not frappe.db.exists("DocType", "Payment Allocation"):
#         return

#     meta = frappe.get_meta("Payment Allocation")
#     has_cart_item = meta.has_field("cart_item")
#     has_zr = meta.has_field("zakat_record")

#     rows = frappe.get_all(
#         "Cart Item",
#         filters={"parent": cart_id},
#         fields=["name", "amount"],
#         order_by="creation asc",
#         limit_page_length=500
#     )

#     # الحالة 1: عندك cart items والدوكتايب يدعم cart_item
#     if rows and has_cart_item:
#         for r in rows:
#             alloc = frappe.new_doc("Payment Allocation")
#             alloc.payment = payment_id
#             alloc.cart_item = r["name"]          # ✅ target = cart_item فقط
#             alloc.amount_applied = flt(r.get("amount") or 0)
#             if hasattr(alloc, "created_at"):
#                 alloc.created_at = now_datetime()
#             alloc.insert(ignore_permissions=True)

#         return

#     # الحالة 2: fallback (لا يوجد cart_item) -> target = zakat_record فقط
#     if has_zr and zakat_record_id:
#         alloc = frappe.new_doc("Payment Allocation")
#         alloc.payment = payment_id
#         alloc.zakat_record = zakat_record_id   # ✅ target = zakat_record فقط
#         alloc.amount_applied = flt(
#             frappe.db.get_value("Payment", payment_id, "total_amount") or 0
#         )
#         if hasattr(alloc, "created_at"):
#             alloc.created_at = now_datetime()
#         alloc.insert(ignore_permissions=True)


# # ------------------------------
# # Zakat Record helpers
# # ------------------------------
# def _create_zakat_record_paid(payment_doc):
#     """
#     ينشئ Zakat Record مباشرة Paid.
#     """
#     meta = _safe_json_loads(getattr(payment_doc, "metadata", None))

#     zr = frappe.new_doc("Zakat Record")
#     zr.user = payment_doc.user
#     zr.currency = payment_doc.currency or "YER"

#     zr.zakat_type = meta.get("zakat_type") or None
#     zr.calculation_snapshot = meta.get("calculation_snapshot") or None

#     if meta.get("nisab") is not None:
#         try:
#             zr.nisab = flt(meta.get("nisab"))
#         except Exception:
#             pass

#     if hasattr(zr, "valuation_date"):
#         zr.valuation_date = meta.get("valuation_date") or nowdate()

#     if hasattr(zr, "calculation_method"):
#         zr.calculation_method = meta.get("calculation_method") or "auto"

#     if meta.get("note"):
#         zr.notes = meta.get("note")

#     amount_yer = flt(payment_doc.total_amount)

#     zr.zakat_amount = amount_yer
#     zr.amount_paid = amount_yer
#     zr.outstanding_amount = 0
#     zr.status = "Paid"

#     zr.order_number = payment_doc.name

#     cart_id = meta.get("cart_id")
#     _fill_zakat_record_items_from_cart(zr, cart_id)

#     zr.insert(ignore_permissions=True)
#     return zr


# # ------------------------------
# # URL builder (no hosts / no host_name changes needed)
# # ------------------------------
# def _infer_base_url_from_request():
#     r = getattr(frappe.local, "request", None)
#     if not r:
#         return None

#     host = (
#         r.headers.get("X-Forwarded-Host")
#         or r.headers.get("Host")
#         or r.environ.get("HTTP_HOST")
#     )

#     scheme = (
#         r.headers.get("X-Forwarded-Proto")
#         or r.environ.get("wsgi.url_scheme")
#         or "http"
#     )

#     if host:
#         return f"{scheme}://{host}"
#     return None


# def _build_callback_url(payment_name: str, meta: dict):
#     """
#     base_url priority:
#     1) order_metadata.base_url
#     2) request Host header
#     3) get_url() fallback
#     """
#     base_url = (meta or {}).get("base_url")
#     if base_url:
#         base_url = str(base_url).strip().rstrip("/")
#     else:
#         base_url = (_infer_base_url_from_request() or get_url()).rstrip("/")

#     callback = (
#         base_url
#         + "/api/method/zakatpro_app.api.stripe_integration.handle_stripe_return"
#         + f"?payment_id={quote(payment_name)}"
#         + "&session_id={CHECKOUT_SESSION_ID}"
#     )
#     return callback


# # =========================================================
# # 1) Initiate Checkout Session
# # =========================================================
# @frappe.whitelist()
# def initiate_stripe_payment(amount, currency="YER", order_metadata=None):
#     """
#     ينشئ Payment (Pending) + Stripe Checkout Session

#     ✅ نصيحة: مرّر base_url داخل order_metadata لتفادي مشكلة تغيّر IP:
#       "base_url": "http://172.17.xx.xx:8000"
#     """
#     try:
#         user = frappe.session.user

#         settings = _get_stripe_settings_latest()
#         stripe.api_key = _get_secret_key(settings)

#         amount_yer = flt(amount)
#         if amount_yer <= 0:
#             frappe.throw("Amount must be > 0")

#         amount_usd = _convert_yer_to_usd(amount_yer)
#         unit_amount_cents = int(round(amount_usd * 100))

#         meta = order_metadata or {}
#         meta.update({
#             "internal_currency": currency,
#             "internal_amount": float(amount_yer),
#             "stripe_currency": STRIPE_CHECKOUT_CURRENCY,
#             "stripe_amount": float(amount_usd),
#             "fx_rate_usd_to_yer": float(TEST_USD_TO_YER),
#         })

#         # Create Payment
#         payment = frappe.new_doc("Payment")
#         payment.user = user
#         payment.total_amount = amount_yer
#         payment.currency = currency
#         payment.payment_method = "stripe"
#         payment.payment_status = "Pending"
#         payment.gateway_ref = "WAITING_STRIPE"
#         payment.metadata = _json_dumps_safe(meta)
#         payment.insert(ignore_permissions=True)

#         callback = _build_callback_url(payment.name, meta)

#         display_title = f"Zakat Payment: {payment.name} (YER {int(round(amount_yer))})"

#         session = stripe.checkout.Session.create(
#             payment_method_types=["card"],
#             line_items=[{
#                 "price_data": {
#                     "currency": STRIPE_CHECKOUT_CURRENCY,
#                     "product_data": {"name": display_title},
#                     "unit_amount": unit_amount_cents,
#                 },
#                 "quantity": 1,
#             }],
#             mode="payment",
#             success_url=callback + "&result=success",
#             cancel_url=callback + "&result=cancel",
#             client_reference_id=payment.name,
#             metadata={"payment_id": payment.name}
#         )

#         _db_set("Payment", payment.name, {"gateway_ref": session.id})
#         frappe.db.commit()

#         return {
#             "payment_url": session.url,
#             "payment_id": payment.name,
#             "stripe_currency": STRIPE_CHECKOUT_CURRENCY,
#             "stripe_amount": amount_usd
#         }

#     except Exception:
#         frappe.db.rollback()
#         frappe.log_error(frappe.get_traceback(), "Stripe Initiate Error")
#         return {"error": "Stripe initiate failed. Check error log."}


# # =========================================================
# # 2) Return Handler (Finalize)
# # =========================================================
# @frappe.whitelist(allow_guest=True)
# def handle_stripe_return(payment_id, session_id=None, result=None):
#     """
#     تأكيد دفع Stripe ثم إنشاء:
#     - Payment => Success
#     - Zakat Record => Paid
#     - Payment Transaction
#     - Receipt + PDF (NON-BLOCKING)
#     - Payment Allocation (per cart item)
#     - Close Cart
#     """
#     try:
#         settings = _get_stripe_settings_latest()
#         stripe.api_key = _get_secret_key(settings)

#         payment = _ensure_payment_exists(payment_id)
#         meta = _safe_json_loads(getattr(payment, "metadata", None))
#         cart_id = meta.get("cart_id")

#         # Idempotency: إذا سبق تمت المعالجة
#         existing_ptx = frappe.get_all(
#             "Payment Transaction",
#             filters={"payment": payment_id, "status": "Success"},
#             fields=["name", "zakat_record", "transaction_id"],
#             limit=1
#         )
#         if existing_ptx:
#             _close_cart_if_exists(cart_id)
#             frappe.db.commit()
#             return {"message": "PAYMENT SUCCESSFUL"}

#         if not session_id:
#             _db_set("Payment", payment_id, {"payment_status": "Failed"})
#             frappe.db.commit()
#             return {"message": "Missing session_id"}

#         session = stripe.checkout.Session.retrieve(session_id)

#         # تأكد الـ session هو نفسه المخزن
#         if payment.gateway_ref and session.id != payment.gateway_ref:
#             _db_set("Payment", payment_id, {"payment_status": "Failed"})
#             frappe.db.commit()
#             return {"message": "Session mismatch"}

#         if session.payment_status != "paid":
#             _db_set("Payment", payment_id, {"payment_status": "Failed"})
#             frappe.db.commit()
#             return {"message": "Payment Not Paid"}

#         # 1) Update Payment => Success
#         _db_set("Payment", payment_id, {
#             "payment_status": "Success",
#             "applied_at": now_datetime(),
#         })

#         # 2) Create Zakat Record Paid
#         zr = _create_zakat_record_paid(payment)

#         # 3) Create Payment Transaction
#         gateway_txn_id = session.payment_intent or ("pi_" + frappe.generate_hash(length=14))

#         ptx = frappe.new_doc("Payment Transaction")
#         ptx.transaction_id = str(gateway_txn_id)
#         ptx.status = "Success"
#         ptx.amount = flt(payment.total_amount)
#         ptx.gateway = "Stripe"
#         ptx.payment = payment_id
#         ptx.zakat_record = zr.name
#         ptx.raw_response = _json_dumps_safe(session)
#         ptx.insert(ignore_permissions=True)

#         # Link PTX back to Payment
#         _db_set("Payment", payment_id, {"transaction_id": ptx.name})

#         # 4) Create Receipt + PDF (NON-BLOCKING) and link it
#         receipt = _create_receipt(payment.user, flt(payment.total_amount), zr.name, order_ref=payment.name)

#         pdf_url = None
#         try:
#             pdf_url = _ensure_receipt_pdf_or_fail(receipt, zr, payment.user)
#         except Exception as e:
#             frappe.log_error(
#                 frappe.get_traceback(),
#                 f"Receipt PDF failed (non-blocking) for {receipt.name}: {e}"
#             )
#             pdf_url = None

#         _db_set("Payment", payment_id, {
#             "receipt": receipt.name,
#             "receipt_url": pdf_url or "",
#         })

#         # Link receipt to PTX if field exists
#         if frappe.get_meta("Payment Transaction").has_field("receipt"):
#             _db_set("Payment Transaction", ptx.name, {"receipt": receipt.name})

#         # 5) Allocation per cart item (fix cart_item empty)
#         _create_payment_allocations_from_cart(payment_id, zr.name, cart_id)

#         # 6) Close Cart
#         _close_cart_if_exists(cart_id)

#         frappe.db.commit()
#         return {"message": "PAYMENT SUCCESSFUL"}

#     except Exception:
#         frappe.db.rollback()
#         frappe.log_error(frappe.get_traceback(), "Stripe Integration Callback Error")
#         return {"message": "System Error: callback failed. Check error log."}


# apps/zakatpro_app/zakatpro_app/api/stripe_integration.py

# import json
# import frappe
# import stripe

# from urllib.parse import quote
# from frappe.utils import get_url, now_datetime, nowdate, flt
# from zakatpro_app.api.auth_utils import require_api_key
# from zakatpro_app.api.cart import _validate_cart
# from zakatpro_app.api.payment import _filter_payload_by_meta, _db_set, _safe_json  # reuse your hardened helpers


# # =========================================================
# # Stripe Integration (TEST)
# # =========================================================
# STRIPE_CHECKOUT_CURRENCY = "usd"
# TEST_USD_TO_YER = 2500.0  # 1 USD = 2500 YER (اختبار)


# # =========================================================
# # Receipt PDF helpers (use unified receipt generator)
# # =========================================================
# from zakatpro_app.api.zakat_receipt import (
#     _ensure_receipt_pdf as _ensure_receipt_pdf_unified,
#     _get_receipt_pdf_attach_fieldname as _get_receipt_pdf_attach_fieldname_unified,
# )


# # ------------------------------
# # Helpers
# # ------------------------------
# def _json_dumps_safe(obj):
#     return json.dumps(obj, default=str, ensure_ascii=False)


# def _safe_json_loads(s):
#     try:
#         return json.loads(s) if s else {}
#     except Exception:
#         return {}


# def _has_field(doctype: str, fieldname: str) -> bool:
#     try:
#         return frappe.get_meta(doctype).has_field(fieldname)
#     except Exception:
#         return False


# def _get_stripe_settings_latest():
#     """
#     Stripe Settings قد يكون NOT Single عندك وطلع أكثر من صف.
#     نأخذ أحدث سجل (modified desc).
#     """
#     rows = frappe.get_all(
#         "Stripe Settings",
#         fields=["name", "modified"],
#         order_by="modified desc",
#         limit=1
#     )
#     if not rows:
#         frappe.throw("Stripe Settings not found")

#     settings = frappe.get_doc("Stripe Settings", rows[0].name)

#     if not int(settings.is_enabled or 0):
#         frappe.throw("Stripe is disabled")

#     return settings


# def _get_secret_key(settings):
#     sk = None
#     try:
#         sk = settings.get_password("test_secret_key")
#     except Exception:
#         sk = getattr(settings, "test_secret_key", None)

#     if not sk:
#         frappe.throw("Stripe test_secret_key is missing in Stripe Settings")
#     return sk


# def _convert_yer_to_usd(y_amount_yer: float) -> float:
#     yer = flt(y_amount_yer)
#     if yer <= 0:
#         frappe.throw("Amount must be > 0")

#     if not TEST_USD_TO_YER or TEST_USD_TO_YER <= 0:
#         frappe.throw("TEST_USD_TO_YER invalid")

#     usd = yer / TEST_USD_TO_YER

#     # Clamp minimum for test checkout
#     if usd < 1.0:
#         usd = 1.0
#     return float(usd)


# def _db_set(doctype, name, values: dict):
#     """
#     تحديث بدون save()، لكن فقط للحقول الموجودة فعلاً (أكثر أماناً).
#     """
#     for k, v in (values or {}).items():
#         if _has_field(doctype, k):
#             frappe.db.set_value(doctype, name, k, v, update_modified=True)


# def _ensure_payment_exists(payment_id):
#     if not frappe.db.exists("Payment", payment_id):
#         frappe.throw(f"Payment not found: {payment_id}")
#     return frappe.get_doc("Payment", payment_id)


# # ------------------------------
# # Receipt strict helpers
# # ------------------------------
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
#     info = _ensure_receipt_pdf_unified(receipt_doc, zakat_doc, user)
#     pdf_url = (info or {}).get("pdf_url")

#     if not pdf_url:
#         try:
#             receipt_doc.reload()
#         except Exception:
#             pass
#         pdf_url = _get_receipt_pdf_url(receipt_doc)

#     if not pdf_url:
#         raise frappe.ValidationError("Receipt PDF was not generated/attached (pdf_file is empty).")

#     return pdf_url


# def _create_receipt(user, amount, zakat_record_id, order_ref=None):
#     if not frappe.db.exists("DocType", "Receipt"):
#         frappe.throw("Receipt DocType is not installed/configured")

#     r = frappe.new_doc("Receipt")
#     r.receipt_number = f"RC-{frappe.generate_hash(10)}"
#     r.user = user
#     r.zakat_record = zakat_record_id
#     r.amount = flt(amount)
#     r.breakdown = "[]"
#     r.created_at = now_datetime()
#     r.issued_at = now_datetime()
#     r.status = "Issued"
#     r.reference = order_ref or zakat_record_id
#     r.insert(ignore_permissions=True)
#     return r


# # ------------------------------
# # Cart + items helpers
# # ------------------------------
# def _close_cart_if_exists(cart_id: str):
#     if not cart_id:
#         return
#     if not frappe.db.exists("Cart", cart_id):
#         return

#     doc = frappe.get_doc("Cart", cart_id)

#     if hasattr(doc, "status"):
#         doc.status = "Checked Out"

#     if hasattr(doc, "updated_at"):
#         doc.updated_at = now_datetime()

#     doc.save(ignore_permissions=True)


# def _fill_zakat_record_items_from_cart(zr, cart_id: str):
#     if not cart_id:
#         return

#     rows = frappe.get_all(
#         "Cart Item",
#         filters={"parent": cart_id},
#         fields=["name", "item_title", "amount", "calculation_snapshot", "zakat_type"],
#         order_by="creation asc",
#         limit_page_length=500
#     )
#     if not rows:
#         return

#     if not hasattr(zr, "items"):
#         return

#     for r in rows:
#         child = zr.append("items", {})

#         if hasattr(child, "zakat_type"):
#             child.zakat_type = r.get("zakat_type") or getattr(zr, "zakat_type", None)

#         if hasattr(child, "description"):
#             child.description = r.get("item_title") or ""

#         if hasattr(child, "amount"):
#             child.amount = flt(r.get("amount"))

#         if hasattr(child, "item_data"):
#             snap_id = r.get("calculation_snapshot")
#             if snap_id and not frappe.db.exists("Calculation Snapshot", snap_id):
#                 r["calculation_snapshot"] = None
#             child.item_data = _json_dumps_safe(r)


# def _create_payment_allocations_from_cart(payment_id, zakat_record_id, cart_id: str):
#     if not frappe.db.exists("DocType", "Payment Allocation"):
#         return

#     meta = frappe.get_meta("Payment Allocation")
#     has_cart_item = meta.has_field("cart_item")
#     has_zr = meta.has_field("zakat_record")

#     rows = frappe.get_all(
#         "Cart Item",
#         filters={"parent": cart_id},
#         fields=["name", "amount"],
#         order_by="creation asc",
#         limit_page_length=500
#     )

#     if rows and has_cart_item:
#         for r in rows:
#             alloc = frappe.new_doc("Payment Allocation")
#             alloc.payment = payment_id
#             alloc.cart_item = r["name"]
#             alloc.amount_applied = flt(r.get("amount") or 0)
#             if hasattr(alloc, "created_at"):
#                 alloc.created_at = now_datetime()
#             alloc.insert(ignore_permissions=True)
#         return

#     if has_zr and zakat_record_id:
#         alloc = frappe.new_doc("Payment Allocation")
#         alloc.payment = payment_id
#         alloc.zakat_record = zakat_record_id
#         alloc.amount_applied = flt(
#             frappe.db.get_value("Payment", payment_id, "total_amount") or 0
#         )
#         if hasattr(alloc, "created_at"):
#             alloc.created_at = now_datetime()
#         alloc.insert(ignore_permissions=True)


# # ------------------------------
# # Zakat Record helpers
# # ------------------------------
# def _create_zakat_record_paid(payment_doc):
#     meta = _safe_json_loads(getattr(payment_doc, "metadata", None))

#     zr = frappe.new_doc("Zakat Record")
#     zr.user = payment_doc.user
#     zr.currency = payment_doc.currency or "YER"

#     zr.zakat_type = meta.get("zakat_type") or None
#     zr.calculation_snapshot = meta.get("calculation_snapshot") or None

#     if meta.get("nisab") is not None:
#         try:
#             zr.nisab = flt(meta.get("nisab"))
#         except Exception:
#             pass

#     if hasattr(zr, "valuation_date"):
#         zr.valuation_date = meta.get("valuation_date") or nowdate()

#     if hasattr(zr, "calculation_method"):
#         zr.calculation_method = meta.get("calculation_method") or "auto"

#     if meta.get("note"):
#         zr.notes = meta.get("note")

#     amount_yer = flt(payment_doc.total_amount)

#     zr.zakat_amount = amount_yer
#     zr.amount_paid = amount_yer
#     zr.outstanding_amount = 0
#     zr.status = "Paid"

#     zr.order_number = payment_doc.name

#     cart_id = meta.get("cart_id") or meta.get("cart")
#     _fill_zakat_record_items_from_cart(zr, cart_id)

#     zr.insert(ignore_permissions=True)
#     return zr


# # ------------------------------
# # URL builder
# # ------------------------------
# def _infer_base_url_from_request():
#     r = getattr(frappe.local, "request", None)
#     if not r:
#         return None

#     host = (
#         r.headers.get("X-Forwarded-Host")
#         or r.headers.get("Host")
#         or r.environ.get("HTTP_HOST")
#     )

#     scheme = (
#         r.headers.get("X-Forwarded-Proto")
#         or r.environ.get("wsgi.url_scheme")
#         or "http"
#     )

#     if host:
#         return f"{scheme}://{host}"
#     return None


# def _build_callback_url(payment_name: str, meta: dict):
#     base_url = (meta or {}).get("base_url")
#     if base_url:
#         base_url = str(base_url).strip().rstrip("/")
#     else:
#         base_url = (_infer_base_url_from_request() or get_url()).rstrip("/")

#     callback = (
#         base_url
#         + "/api/method/zakatpro_app.api.stripe_integration.handle_stripe_return"
#         + f"?payment_id={quote(payment_name)}"
#         + "&session_id={CHECKOUT_SESSION_ID}"
#     )
#     return callback


# # =========================================================
# # 1) Initiate Checkout Session
# # =========================================================

# @frappe.whitelist()
# @require_api_key
# def initiate_stripe_payment(amount, currency="YER", order_metadata=None, **kwargs):
#     """
#     Creates Payment (Pending) + Stripe Checkout Session
#     IMPORTANT: Payment.cart is mandatory in your system.
#     """
#     try:
#         # ✅ Use API token user (NOT frappe.session.user)
#         user = getattr(frappe.local, "request_user", None)
#         if not user or user == "Guest":
#             frappe.throw("Unauthorized: missing or invalid API credentials")

#         settings = _get_stripe_settings_latest()
#         stripe.api_key = _get_secret_key(settings)

#         amount_yer = flt(amount)
#         if amount_yer <= 0:
#             frappe.throw("Amount must be > 0")

#         amount_usd = _convert_yer_to_usd(amount_yer)
#         unit_amount_cents = int(round(amount_usd * 100))

#         # ✅ order_metadata may arrive as string in Frappe
#         meta = order_metadata or {}
#         if isinstance(meta, str):
#             meta = meta.strip()
#             meta = json.loads(meta) if meta else {}
#         if not isinstance(meta, dict):
#             frappe.throw("order_metadata must be a JSON object")

#         # ✅ Payment.cart is mandatory -> must be set
#         cart_id = (meta.get("cart_id") or meta.get("cart") or "").strip()
#         if not cart_id:
#             frappe.throw("cart_id is required (Payment.cart is mandatory)")

#         if not frappe.db.exists("Cart", cart_id):
#             frappe.throw(f"Cart not found: {cart_id}")

#         # normalize meta
#         meta["cart_id"] = cart_id
#         meta.update({
#             "internal_currency": currency,
#             "internal_amount": float(amount_yer),
#             "stripe_currency": STRIPE_CHECKOUT_CURRENCY,
#             "stripe_amount": float(amount_usd),
#             "fx_rate_usd_to_yer": float(TEST_USD_TO_YER),
#         })

#         # ✅ Create Payment
#         payment = frappe.new_doc("Payment")
#         payment.user = user
#         payment.total_amount = amount_yer
#         payment.currency = currency
#         payment.payment_method = "stripe"
#         payment.payment_status = "Pending"
#         payment.gateway_ref = "WAITING_STRIPE"
#         payment.metadata = _json_dumps_safe(meta)

#         # ✅ This is the field causing your error
#         if _has_field("Payment", "cart"):
#             payment.cart = cart_id

#         payment.insert(ignore_permissions=True)

#         callback = _build_callback_url(payment.name, meta)

#         display_title = f"Zakat Payment: {payment.name} (YER {int(round(amount_yer))})"

#         session = stripe.checkout.Session.create(
#             payment_method_types=["card"],
#             line_items=[{
#                 "price_data": {
#                     "currency": STRIPE_CHECKOUT_CURRENCY,
#                     "product_data": {"name": display_title},
#                     "unit_amount": unit_amount_cents,
#                 },
#                 "quantity": 1,
#             }],
#             mode="payment",
#             success_url=callback + "&result=success",
#             cancel_url=callback + "&result=cancel",
#             client_reference_id=payment.name,
#             metadata={"payment_id": payment.name}
#         )

#         _db_set("Payment", payment.name, {"gateway_ref": session.id})
#         frappe.db.commit()

#         return {
#             "payment_url": session.url,
#             "payment_id": payment.name,
#             "stripe_currency": STRIPE_CHECKOUT_CURRENCY,
#             "stripe_amount": amount_usd
#         }

#     except Exception:
#         frappe.db.rollback()
#         frappe.log_error(frappe.get_traceback(), "Stripe Initiate Error")
#         return {"error": "Stripe initiate failed. Check error log."}



# # =========================================================
# # 2) Return Handler (Finalize)
# # =========================================================
# from zakatpro_app.api.payment import _finalize_success_payment

# @frappe.whitelist(allow_guest=True, methods=["GET"])
# def handle_stripe_return(payment_id, session_id=None, result=None):
#     try:
#         settings = _get_stripe_settings_latest()
#         stripe.api_key = _get_secret_key(settings)

#         payment = _ensure_payment_exists(payment_id)
#         user = getattr(payment, "user", None)
#         if not user:
#             frappe.throw("Payment user missing")

#         meta = _safe_json_loads(getattr(payment, "metadata", None))

#         # Idempotency: if already finalized
#         if getattr(payment, "payment_status", None) == "Success" and getattr(payment, "receipt", None):
#             frappe.db.commit()
#             return {"message": "PAYMENT SUCCESSFUL"}

#         if not session_id:
#             _db_set("Payment", payment_id, {"payment_status": "Failed"})
#             frappe.db.commit()
#             return {"message": "Missing session_id"}

#         # Verify session
#         session = stripe.checkout.Session.retrieve(session_id)

#         # Strong binding: session.metadata.payment_id must match
#         sid_payment_id = None
#         try:
#             sid_payment_id = (getattr(session, "metadata", {}) or {}).get("payment_id")
#         except Exception:
#             sid_payment_id = None

#         if sid_payment_id and str(sid_payment_id) != str(payment_id):
#             _db_set("Payment", payment_id, {"payment_status": "Failed"})
#             frappe.db.commit()
#             return {"message": "Session does not belong to this payment"}

#         # Optional: verify against stored session id in metadata
#         stored_session_id = (meta.get("stripe_session_id") or "").strip()
#         if stored_session_id and stored_session_id != session.id:
#             _db_set("Payment", payment_id, {"payment_status": "Failed"})
#             frappe.db.commit()
#             return {"message": "Session mismatch"}

#         if session.payment_status != "paid":
#             _db_set("Payment", payment_id, {"payment_status": "Failed"})
#             frappe.db.commit()
#             return {"message": "Payment Not Paid"}

#         gateway_txn_id = session.payment_intent or ("pi_" + frappe.generate_hash(length=14))

#         # Mark payment as success (early)
#         _db_set("Payment", payment_id, {
#             "payment_status": "Success",
#             "gateway_ref": str(gateway_txn_id),
#             "applied_at": now_datetime(),
#         })

#         # FINALIZE using shared core (Option A)
#         cart_id = (meta.get("cart_id") or meta.get("cart") or "").strip() or None

#         final_info = _finalize_success_payment(
#             user=user,
#             payment=payment,
#             txn=None,
#             cart_id=cart_id,
#             gateway_transaction_id=str(gateway_txn_id),
#             gateway_payload=_safe_json_loads(_json_dumps_safe(session)),
#         )

#         frappe.db.commit()
#         return {"message": "PAYMENT SUCCESSFUL", "data": final_info}

#     except Exception:
#         frappe.db.rollback()
#         frappe.log_error(frappe.get_traceback(), "Stripe Integration Callback Error")
#         return {"message": "System Error: callback failed. Check error log."}



# apps/zakatpro_app/zakatpro_app/api/stripe_integration.py
# -----------------------------------------------------------------------------
# Stripe Checkout integration (HARDENED, unified-finalize)
# - Creates internal Payment (+ optional Payment Transaction) in Pending
# - Creates Stripe Checkout Session
# - Handles Stripe redirect return (GET, allow_guest) with strong binding checks
# - Finalizes via unified core: zakatpro_app.api.payment._finalize_success_payment
#
# Notes (design):
# - We do NOT “trust” query params alone. We retrieve session from Stripe.
# - We bind: session.id + session.metadata.payment_id + stored session id (gateway_ref / metadata)
# - We avoid shadowing helpers (no duplicate _db_set here).
# -----------------------------------------------------------------------------
# apps/zakatpro_app/zakatpro_app/api/stripe_integration.py
# -----------------------------------------------------------------------------
# Stripe Integration (HARDENED, cart_id-only initiation)
# - Initiate: POST (auth) -> creates internal Payment (Pending) + Stripe Checkout Session
# - Return:   GET (public) -> verifies Stripe Session -> finalizes via unified core
#
# Design goals:
# 1) Client NEVER sends final amount; server calculates total from Cart (anti-tampering).
# 2) Strong binding between Stripe Session and internal Payment (metadata.payment_id).
# 3) Version-safe: does NOT depend on frappe.ThrottledError (may not exist in your Frappe).
# 4) Defensive input validation + safe URL building (no open redirect).
# 5) Integrates with your unified flow via _finalize_success_payment (single source of truth).
# -----------------------------------------------------------------------------

from __future__ import annotations

import json
import re
from urllib.parse import quote

import frappe
import stripe
from frappe.utils import get_url, now_datetime, flt

from zakatpro_app.api.auth_utils import require_api_key
from zakatpro_app.api.cart import _validate_cart
from zakatpro_app.api.utils import APIError, resp_error, resp_success

# Reuse hardened helpers from unified payment module (payment.py)
from zakatpro_app.api.payment import (
    _enforce_http_method,
    _get_client_ip,
    _rate_limit,
    _validate_docname,
    _doctype_exists,
    _has_field,
    _filter_payload_by_meta,
    _db_set,
    _safe_json,
    _finalize_success_payment,
)



_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

def _get_trusted_email_for_checkout(user_id: str | None) -> str | None:
    """
    Returns a trusted email for the authenticated user.
    SECURITY: never read email from request payload/metadata.
    Source of truth: Frappe User DocType (enabled users only).
    """
    uid = (user_id or "").strip()
    if not uid or uid == "Guest":
        return None

    # If uid is User docname
    if frappe.db.exists("User", uid):
        doc = frappe.get_doc("User", uid)
    else:
        # If uid is not a docname, try resolve by email field (in case your auth uses email as id)
        name = frappe.db.get_value("User", {"email": uid}, "name")
        doc = frappe.get_doc("User", name) if name and frappe.db.exists("User", name) else None

    if not doc:
        return None

    # enabled check
    if int(getattr(doc, "enabled", 1) or 0) != 1:
        return None

    email = (getattr(doc, "email", None) or getattr(doc, "name", None) or "").strip().lower()
    if not email or not _EMAIL_RE.match(email):
        return None

    return email



# =============================================================================
# Stripe Integration (TEST)
# =============================================================================
STRIPE_CHECKOUT_CURRENCY = "usd"

# Test FX rate: 1 USD = 2500 YER (اختبار)
TEST_USD_TO_YER = 2500.0

# =============================================================================
# Conservative validation (reduce injection risk)
# =============================================================================
# Stripe session id examples: cs_test_..., cs_live_...
# Stripe payment_intent examples: pi_...
# We keep an allowlist of characters; no spaces; no newlines; no special symbols.
_STRIPE_ID_RE = re.compile(r"^[A-Za-z0-9_]+$")


# =============================================================================
# Local utilities (kept inside this file for robustness)
# =============================================================================
def _safe_json_loads(v) -> dict:
    """Parse JSON safely; return {} on failure."""
    try:
        if isinstance(v, str) and v.strip():
            obj = json.loads(v)
            return obj if isinstance(obj, dict) else {}
        if isinstance(v, dict):
            return v
    except Exception:
        pass
    return {}


def _json_dumps_safe(obj) -> str:
    """Serialize JSON safely (no failure propagation)."""
    try:
        return json.dumps(obj, ensure_ascii=False, default=str)
    except Exception:
        return "{}"


def _looks_like_rate_limit(exc: Exception) -> bool:
    """
    Version-safe detection of rate-limit exceptions.
    - Your unified _rate_limit may raise a project-local error, ValidationError, or other.
    - We avoid importing a class that might not exist.
    """
    name = exc.__class__.__name__.lower()
    msg = str(exc).lower()
    if "toomanyrequests" in name:
        return True
    if "thrott" in name:  # throttled/throttling
        return True
    if "too many request" in msg:
        return True
    return False


def _reject_unknown_params_safe(allowed: set, provided: dict):
    """
    العربية: رفض أي باراميترات غير متوقعة لتقليل مساحة الهجوم.
    ملاحظة: Frappe يضيف مفاتيح داخلية تلقائيًا مثل cmd؛ لذلك نتجاهلها.
    """
    framework_keys = {
        "cmd",
        "_",
        "doctype",
        "name",
        "doc",
        "data",
        "ignore_permissions",
        "run_method",
        "csrf_token",
    }

    provided = dict(provided or {})
    for k in list(provided.keys()):
        if k in framework_keys:
            provided.pop(k, None)

    unknown = [k for k in provided.keys() if k not in (allowed or set())]
    if unknown:
        raise frappe.ValidationError(f"Unknown parameters: {', '.join(sorted(unknown)[:10])}")


def _validate_stripe_id(value: str, field: str) -> str:
    """Validate Stripe IDs conservatively to prevent log/header injection and weird payloads."""
    s = (str(value or "").strip())[:255]
    if not s:
        raise frappe.ValidationError(f"{field} is required")
    if "\n" in s or "\r" in s:
        raise frappe.ValidationError(f"Invalid {field}")
    if not _STRIPE_ID_RE.match(s):
        raise frappe.ValidationError(f"Invalid {field}")
    return s


def _infer_base_url_from_request() -> str | None:
    """Best-effort base URL from request headers (reverse-proxy aware)."""
    r = getattr(frappe.local, "request", None)
    if not r:
        return None

    host = (
        r.headers.get("X-Forwarded-Host")
        or r.headers.get("Host")
        or r.environ.get("HTTP_HOST")
    )
    scheme = (
        r.headers.get("X-Forwarded-Proto")
        or r.environ.get("wsgi.url_scheme")
        or "http"
    )
    if host:
        return f"{scheme}://{host}"
    return None


def _safe_base_url(candidate: str | None) -> str | None:
    """
    Prevent open-redirect / injection via base_url in metadata.
    Policy:
      - allow only http/https
      - must match current host (derived from request or get_url)
    """
    if not candidate:
        return None

    c = str(candidate).strip().rstrip("/")
    if not c:
        return None

    low = c.lower()
    if "javascript:" in low or "\n" in c or "\r" in c or "@" in c:
        return None
    if not (low.startswith("http://") or low.startswith("https://")):
        return None

    current = (_infer_base_url_from_request() or get_url()).rstrip("/")
    try:
        cur_host = current.split("://", 1)[1].split("/", 1)[0].lower()
        c_host = c.split("://", 1)[1].split("/", 1)[0].lower()
        if c_host != cur_host:
            return None
    except Exception:
        return None

    return c


def _build_callback_url(payment_name: str, meta: dict) -> str:
    """
    Build callback URL for Stripe redirect.
    Uses base_url only if it passes host-binding checks.
    """
    base_url = _safe_base_url((meta or {}).get("base_url"))
    if not base_url:
        base_url = (_infer_base_url_from_request() or get_url()).rstrip("/")

    return (
        base_url
        + "/api/method/zakatpro_app.api.stripe_integration.handle_stripe_return"
        + f"?payment_id={quote(payment_name)}"
        + "&session_id={CHECKOUT_SESSION_ID}"
    )


def _get_stripe_settings_latest():
    """
    Stripe Settings قد يكون ليس Single وفيه أكثر من سجل.
    نأخذ أحدث سجل (modified desc).
    """
    if not frappe.db.exists("DocType", "Stripe Settings"):
        raise APIError("Stripe Settings DocType is not installed/configured", 500)

    rows = frappe.get_all(
        "Stripe Settings",
        fields=["name", "modified"],
        order_by="modified desc",
        limit=1,
    )
    if not rows:
        raise APIError("Stripe Settings not found", 500)

    settings = frappe.get_doc("Stripe Settings", rows[0].name)
    if not int(getattr(settings, "is_enabled", 0) or 0):
        raise APIError("Stripe is disabled", 503)

    return settings


def _get_secret_key(settings) -> str:
    """Read Stripe secret key safely (supports Password field)."""
    sk = None
    try:
        sk = settings.get_password("test_secret_key")
    except Exception:
        sk = getattr(settings, "test_secret_key", None)

    if not sk:
        raise APIError("Stripe test_secret_key is missing in Stripe Settings", 500)
    return sk


def _convert_yer_to_usd(amount_yer: float) -> float:
    """Test conversion with clamp."""
    yer = float(flt(amount_yer))
    if yer <= 0:
        raise APIError("Amount must be > 0", 422)

    if not TEST_USD_TO_YER or float(TEST_USD_TO_YER) <= 0:
        raise APIError("TEST_USD_TO_YER invalid", 500)

    usd = yer / float(TEST_USD_TO_YER)
    if usd < 1.0:
        usd = 1.0  # Stripe Checkout often needs >= 1 unit in test flows
    return float(usd)


def _ensure_payment(payment_id: str):
    """Load Payment doc safely."""
    if not payment_id:
        raise APIError("payment_id is required", 422)

    # payment_id is a DocName -> reuse hardened regex validation
    pid = _validate_docname(payment_id, "payment_id")

    if not _doctype_exists("Payment"):
        raise APIError("Payment DocType is not installed/configured", 500)

    if not frappe.db.exists("Payment", pid):
        raise APIError("Payment not found", 404)

    return frappe.get_doc("Payment", pid)


def _maybe_create_ptx_pending(payment_doc, *, amount_yer: float, session_id: str):
    """
    Optional: create Payment Transaction Pending linked to Payment.
    Safe: if DocType/fields missing, do nothing.
    """
    try:
        if not _doctype_exists("Payment Transaction"):
            return

        # If already linked, do nothing
        linked = getattr(payment_doc, "transaction_id", None)
        if linked and frappe.db.exists("Payment Transaction", linked):
            return

        txn_payload = {
            "transaction_id": session_id,  # temporary (session id); later can be replaced with pi_...
            "payment": payment_doc.name,
            "amount": float(amount_yer),
            "status": "Pending",
            "gateway": "Stripe",
            "raw_response": _safe_json({"stripe_session_id": session_id}, fallback="{}"),
            "created_at": now_datetime(),
        }

        txn = frappe.get_doc(_filter_payload_by_meta("Payment Transaction", txn_payload))
        txn.insert(ignore_permissions=True)

        # Link PTX back to Payment if field exists
        if _has_field("Payment", "transaction_id"):
            _db_set("Payment", payment_doc.name, {"transaction_id": txn.name})

    except Exception:
        # Best-effort only; never break initiation because PTX creation failed
        frappe.log_error(frappe.get_traceback(), "Stripe PTX Pending Create Failed (ignored)")


# =============================================================================
# 1) Initiate Stripe Checkout Session (HARDENED) - cart_id only
# =============================================================================
@frappe.whitelist(methods=["POST"])
@require_api_key
def initiate_stripe_payment(cart_id=None, order_metadata=None, idempotency_key=None, **kwargs):
    """
    Hardened Stripe initiation (cart_id-only):

    - POST only
    - Requires API key user
    - Validates cart ownership + total (server-side)
    - Creates internal Payment (Pending) and Stripe Checkout Session
    - Strong binding: session.metadata.payment_id == Payment.name
    - Stores stripe_session_id + stripe_session_url in Payment.metadata
    - Idempotent: reuses existing Pending Payment when idempotency_key matches (if field exists)

    Inputs:
      - cart_id: required (preferred); may fallback to order_metadata.cart_id/cart
      - order_metadata: optional dict/JSON string (may include base_url, note, zakat_type, calculation_snapshot...)
      - idempotency_key: optional
    """
    try:
        _enforce_http_method({"POST"})

        # Authenticated user (set by require_api_key wrapper)
        user = getattr(frappe.local, "request_user", None) or frappe.session.user
        if not user or user == "Guest":
            return resp_error("Unauthorized: missing or invalid API credentials", 401)

        # Rate limit by user+ip (abuse protection)
        ip = _get_client_ip()
        _rate_limit(f"stripe:init:{user}:{ip}", max_calls=20, window_sec=30)

        # Reject unknown params (reduce attack surface)
        allowed_params = {"cart_id", "order_metadata", "idempotency_key"}
        if kwargs:
            _reject_unknown_params_safe(allowed_params, {**kwargs})

        # Parse metadata (optional)
        meta = order_metadata or {}
        if isinstance(meta, str):
            s = meta.strip()
            meta = json.loads(s) if s else {}
        if not isinstance(meta, dict):
            return resp_error("order_metadata must be a JSON object", 422)

        # Resolve cart_id (param preferred)
        raw_cart_id = (str(cart_id or "").strip() or str(meta.get("cart_id") or meta.get("cart") or "").strip())
        if not raw_cart_id:
            return resp_error("cart_id is required", 422)

        cart_name = _validate_docname(raw_cart_id, "cart_id")

        # Load cart + ownership
        if not _doctype_exists("Cart"):
            return resp_error("Cart DocType is not installed/configured", 500)
        if not frappe.db.exists("Cart", cart_name):
            return resp_error("Cart not found", 404)

        cart = frappe.get_doc("Cart", cart_name)
        if getattr(cart, "user", None) != user:
            return resp_error("You are not allowed to access this cart", 403)

        # Server-side total (authoritative, anti-tampering)
        total_yer = float(_validate_cart(cart) or 0)
        if total_yer <= 0:
            return resp_error("Cart total must be greater than 0", 422)

        # Stripe settings
        settings = _get_stripe_settings_latest()
        stripe.api_key = _get_secret_key(settings)

        # Convert to USD for Stripe (test)
        amount_usd = _convert_yer_to_usd(total_yer)
        unit_amount_cents = int(round(amount_usd * 100))

        # Normalize metadata stored in Payment.metadata
        meta = dict(meta)  # defensive copy
        meta["cart_id"] = cart_name
        meta.update({
            "internal_currency": getattr(cart, "currency", None) or "YER",
            "internal_amount": float(total_yer),
            "stripe_currency": STRIPE_CHECKOUT_CURRENCY,
            "stripe_amount": float(amount_usd),
            "fx_rate_usd_to_yer": float(TEST_USD_TO_YER),
        })

        # Idempotency: reuse existing pending Payment if supported by your Payment DocType
        idem = (str(idempotency_key or "").strip()[:200]) or f"{user}:stripe:{cart_name}"

        existing_payment_name = None
        if _doctype_exists("Payment") and _has_field("Payment", "idempotency_key"):
            filters = {"idempotency_key": idem, "user": user, "payment_status": "Pending"}
            if _has_field("Payment", "cart"):
                filters["cart"] = cart_name
            existing_payment_name = frappe.db.get_value("Payment", filters, "name")

        if existing_payment_name:
            payment = frappe.get_doc("Payment", existing_payment_name)
            existing_meta = _safe_json_loads(getattr(payment, "metadata", None))
            existing_session_id = (
                (getattr(payment, "gateway_ref", None) or "")
                or (existing_meta.get("stripe_session_id") or "")
            ).strip()
            existing_url = (existing_meta.get("stripe_session_url") or "").strip()

            if existing_session_id and existing_url:
                frappe.db.commit()
                return resp_success(
                    {
                        "payment_id": payment.name,
                        "cart_id": cart_name,
                        "payment_url": existing_url,
                        "stripe_session_id": existing_session_id,
                        "stripe_currency": STRIPE_CHECKOUT_CURRENCY,
                        "stripe_amount": float(amount_usd),
                        "status": "Pending",
                    },
                    "Stripe payment already initiated",
                )

        # Create Payment Pending
        if not _doctype_exists("Payment"):
            return resp_error("Payment DocType is not installed/configured", 500)

        pay_payload = {
            "user": user,
            "total_amount": flt(total_yer),
            "currency": getattr(cart, "currency", None) or "YER",
            "payment_method": "stripe",
            "payment_status": "Pending",
            # gateway_ref initially holds session id later; keep placeholder now
            "gateway_ref": "WAITING_STRIPE",
            "idempotency_key": idem,
            "metadata": _safe_json(meta, fallback="{}"),
            "created_at": now_datetime(),
        }
        if _has_field("Payment", "cart"):
            pay_payload["cart"] = cart_name

        payment = frappe.get_doc(_filter_payload_by_meta("Payment", pay_payload))
        payment.insert(ignore_permissions=True)

        # Build callback URL (safe base_url)
        callback = _build_callback_url(payment.name, meta)

        # Build display name without leaking amounts in Stripe line item name
        display_title = f"Zakat Payment: {payment.name}"

        trusted_email = _get_trusted_email_for_checkout(user)

        # Create Stripe Checkout Session (strong binding)
        session = stripe.checkout.Session.create(
            payment_method_types=["card"],
            line_items=[{
                "price_data": {
                    "currency": STRIPE_CHECKOUT_CURRENCY,
                    "product_data": {"name": display_title},
                    "unit_amount": unit_amount_cents,
                },
                "quantity": 1,
            }],
            mode="payment",
            success_url=callback + "&result=success",
            cancel_url=callback + "&result=cancel",
            client_reference_id=payment.name,
            metadata={"payment_id": payment.name},
            customer_email=trusted_email,  # Strong binding
        )

        session_id = _validate_stripe_id(getattr(session, "id", None), "session_id")
        session_url = (getattr(session, "url", None) or "").strip()

        # Store session id in Payment.gateway_ref
        _db_set("Payment", payment.name, {"gateway_ref": session_id})

        # Persist session details in metadata (redundant audit-safe storage)
        meta2 = _safe_json_loads(getattr(payment, "metadata", None))
        if isinstance(meta2, dict):
            meta2["stripe_session_id"] = session_id
            if session_url:
                meta2["stripe_session_url"] = session_url
            _db_set("Payment", payment.name, {"metadata": _safe_json(meta2, fallback="{}")})

        # Optional: create PTX Pending (best-effort)
        _maybe_create_ptx_pending(payment, amount_yer=total_yer, session_id=session_id)

        frappe.db.commit()

        return resp_success(
            {
                "payment_id": payment.name,
                "cart_id": cart_name,
                "payment_url": session_url,
                "stripe_session_id": session_id,
                "stripe_currency": STRIPE_CHECKOUT_CURRENCY,
                "stripe_amount": float(amount_usd),
                "status": "Pending",
            },
            "Stripe payment initiated",
        )

    except APIError as e:
        frappe.db.rollback()
        return resp_error(str(e), getattr(e, "status_code", 422))
    except Exception as e:
        frappe.db.rollback()

        # Rate limit (version-safe)
        if _looks_like_rate_limit(e):
            return resp_error("Too many requests. Please retry later.", 429)

        # Validation errors -> 422
        if "ValidationError" in e.__class__.__name__ or "MandatoryError" in e.__class__.__name__:
            return resp_error(str(e), 422)

        frappe.log_error(frappe.get_traceback(), "Stripe Initiate Error")
        return resp_error("Stripe initiate failed. Check error log.", 500)


# =============================================================================
# 2) Stripe Return Handler (GET, allow_guest) -> VERIFY -> FINALIZE
# =============================================================================

# =============================================================================
# 2) Stripe Return Handler (GET, allow_guest) -> VERIFY -> FINALIZE (HARDENED)
# =============================================================================
@frappe.whitelist(allow_guest=True, methods=["GET"])
def handle_stripe_return(payment_id=None, session_id=None, result=None, **kwargs):
    """
    Public return endpoint (GET only). Security goals:
    - Enforce GET only
    - Rate-limit by IP (public endpoint)
    - Strict input validation + reject unexpected params (reduce attack surface)
    - Verify Stripe session authenticity and bind it strongly to our internal Payment:
        * session.id matches provided session_id
        * session.metadata.payment_id == Payment.name  (strong binding)
        * (optional) session.client_reference_id == Payment.name
        * (optional) stored session id in Payment.metadata matches
        * payment_status == "paid"
        * (best-effort) amount_total matches expected cents (derived from Payment.total_amount)
        * (best-effort) livemode matches secret key type (sk_test vs sk_live)
    - Finalize via unified core: _finalize_success_payment (single source of truth)
    - Never fabricate gateway transaction IDs (no fake payment_intent)
    """
    try:
        _enforce_http_method({"GET"})

        # ---------------------------
        # Rate limit (public endpoint)
        # ---------------------------
        ip = _get_client_ip()
        _rate_limit(f"stripe:return:{ip}", max_calls=60, window_sec=30)

        # ---------------------------------
        # Normalize/accept legacy param keys
        # ---------------------------------
        # payment_id
        if not payment_id:
            payment_id = kwargs.get("payment_id") or kwargs.get("paymentId") or kwargs.get("pid")

        # session_id
        if not session_id:
            session_id = (
                kwargs.get("session_id")
                or kwargs.get("sessionId")
                or kwargs.get("token")
                or kwargs.get("session")
            )

        # result (success/cancel)
        if result is None:
            result = kwargs.get("result") or kwargs.get("status")

        # ------------------------------------------------
        # Reject unexpected params (tighten public surface)
        # ------------------------------------------------
        # Note: Frappe injects framework keys (cmd, etc.). We ignore those.
        allowed_params = {"payment_id", "paymentId", "pid", "session_id", "sessionId", "token", "session", "result", "status"}
        provided = dict(kwargs or {})
        framework_keys = {
            "cmd",
            "_",
            "doctype",
            "name",
            "doc",
            "data",
            "ignore_permissions",
            "run_method",
            "csrf_token",
        }
        for k in list(provided.keys()):
            if k in framework_keys:
                provided.pop(k, None)
        unknown = [k for k in provided.keys() if k not in allowed_params]
        if unknown:
            frappe.local.response["http_status_code"] = 400
            return {"message": "Bad Request: unknown parameters."}

        # ---------------------------
        # Basic input validation
        # ---------------------------
        if not payment_id:
            frappe.local.response["http_status_code"] = 400
            return {"message": "Error: payment_id is missing."}

        # payment_id is an internal DocName
        pid = _validate_docname(payment_id, "payment_id")
        payment = _ensure_payment(pid)

        # Idempotency: already finalized
        if getattr(payment, "payment_status", None) == "Success" and getattr(payment, "receipt", None):
            frappe.db.commit()
            return {"message": "PAYMENT SUCCESSFUL"}

        # If user canceled explicitly, mark as Failed (or Cancelled if your schema supports it)
        if str(result or "").lower() in ("cancel", "canceled", "cancelled"):
            _db_set("Payment", payment.name, {"payment_status": "Failed", "applied_at": now_datetime()})
            frappe.db.commit()
            return {"message": "Payment cancelled"}

        if not session_id:
            _db_set("Payment", payment.name, {"payment_status": "Failed", "applied_at": now_datetime()})
            frappe.db.commit()
            frappe.local.response["http_status_code"] = 400
            return {"message": "Missing session_id"}

        sid = _validate_stripe_id(session_id, "session_id")

        # ---------------------------
        # Stripe settings + key
        # ---------------------------
        settings = _get_stripe_settings_latest()
        secret_key = _get_secret_key(settings)
        stripe.api_key = secret_key

        # Expected livemode: infer from key prefix
        expected_livemode = None
        if isinstance(secret_key, str):
            if secret_key.startswith("sk_live"):
                expected_livemode = True
            elif secret_key.startswith("sk_test"):
                expected_livemode = False

        # ---------------------------
        # Retrieve Checkout Session
        # ---------------------------
        # Expand payment_intent so we can reliably read it.
        session = stripe.checkout.Session.retrieve(
            sid,
            expand=["payment_intent"],
        )

        actual_sid = _validate_stripe_id(getattr(session, "id", None), "session.id")
        if actual_sid != sid:
            _db_set("Payment", payment.name, {"payment_status": "Failed", "applied_at": now_datetime()})
            frappe.db.commit()
            frappe.local.response["http_status_code"] = 400
            return {"message": "Session mismatch"}

        # ---------------------------
        # Strong binding checks
        # ---------------------------
        # 1) metadata.payment_id must match our Payment.name
        sid_payment_id = None
        try:
            sid_payment_id = (getattr(session, "metadata", {}) or {}).get("payment_id")
        except Exception:
            sid_payment_id = None

        if not sid_payment_id or str(sid_payment_id) != str(payment.name):
            _db_set("Payment", payment.name, {"payment_status": "Failed", "applied_at": now_datetime()})
            frappe.db.commit()
            frappe.local.response["http_status_code"] = 403
            return {"message": "Session does not belong to this payment"}

        # 2) Optional: client_reference_id should match (defense in depth)
        try:
            cref = getattr(session, "client_reference_id", None)
            if cref and str(cref) != str(payment.name):
                _db_set("Payment", payment.name, {"payment_status": "Failed", "applied_at": now_datetime()})
                frappe.db.commit()
                frappe.local.response["http_status_code"] = 403
                return {"message": "Client reference mismatch"}
        except Exception:
            pass

        # 3) Optional: compare with stored stripe_session_id in Payment.metadata if present
        meta = _safe_json_loads(getattr(payment, "metadata", None))
        stored_session_id = (meta.get("stripe_session_id") or "").strip()
        if stored_session_id and stored_session_id != actual_sid:
            _db_set("Payment", payment.name, {"payment_status": "Failed", "applied_at": now_datetime()})
            frappe.db.commit()
            frappe.local.response["http_status_code"] = 403
            return {"message": "Stored session does not match this return"}

        # 4) Optional: livemode consistency check (test vs live)
        try:
            livemode = getattr(session, "livemode", None)
            if isinstance(expected_livemode, bool) and isinstance(livemode, bool) and livemode != expected_livemode:
                _db_set("Payment", payment.name, {"payment_status": "Failed", "applied_at": now_datetime()})
                frappe.db.commit()
                frappe.local.response["http_status_code"] = 403
                return {"message": "Live/Test mode mismatch"}
        except Exception:
            pass

        # ---------------------------
        # Paid verification
        # ---------------------------
        if (getattr(session, "payment_status", None) or "").lower() != "paid":
            # Do not finalize unless Stripe says it's paid.
            _db_set("Payment", payment.name, {"payment_status": "Failed", "applied_at": now_datetime()})
            frappe.db.commit()
            frappe.local.response["http_status_code"] = 402
            return {"message": "Payment Not Paid"}

        # Ensure we have a real gateway transaction id (payment_intent)
        pi_obj = getattr(session, "payment_intent", None)
        pi_id = None
        try:
            # payment_intent may be expanded object or string id
            if isinstance(pi_obj, str):
                pi_id = pi_obj
            else:
                pi_id = getattr(pi_obj, "id", None)
        except Exception:
            pi_id = None

        if not pi_id:
            # Do NOT fabricate a transaction id.
            _db_set("Payment", payment.name, {"payment_status": "Failed", "applied_at": now_datetime()})
            frappe.db.commit()
            frappe.local.response["http_status_code"] = 500
            return {"message": "Missing payment_intent (cannot finalize securely)"}

        gateway_txn_id = _validate_stripe_id(pi_id, "payment_intent")

        # ---------------------------
        # Best-effort amount binding
        # ---------------------------
        try:
            expected_usd = _convert_yer_to_usd(float(getattr(payment, "total_amount", 0) or 0))
            expected_cents = int(round(expected_usd * 100))
            amount_total = getattr(session, "amount_total", None)

            # If Stripe provides amount_total, enforce exact match (defense in depth).
            if isinstance(amount_total, int) and amount_total > 0 and expected_cents > 0:
                if amount_total != expected_cents:
                    _db_set("Payment", payment.name, {"payment_status": "Failed", "applied_at": now_datetime()})
                    frappe.db.commit()
                    frappe.local.response["http_status_code"] = 403
                    return {"message": "Amount mismatch"}
        except Exception:
            # If conversion or amount_total unavailable, do not hard-fail.
            pass

        # ---------------------------
        # Load linked Payment Transaction (optional)
        # ---------------------------
        txn = None
        linked_txn_name = getattr(payment, "transaction_id", None)
        if linked_txn_name and frappe.db.exists("Payment Transaction", linked_txn_name):
            txn = frappe.get_doc("Payment Transaction", linked_txn_name)

        # Resolve cart_id (prefer Payment.metadata)
        cart_id = (meta.get("cart_id") or meta.get("cart") or "").strip() or None

        # ---------------------------
        # Finalize via unified core
        # ---------------------------
        # Note: gateway_payload stores Stripe session snapshot for audit.
        final_info = _finalize_success_payment(
            user=getattr(payment, "user", None),
            payment=payment,
            txn=txn,
            cart_id=cart_id,
            gateway_transaction_id=str(gateway_txn_id),
            gateway_payload=_safe_json_loads(_json_dumps_safe(session)),
        )

        # If unified core returns an error dict, propagate it (do not falsely mark success)
        if isinstance(final_info, dict) and final_info.get("status") == "error":
            frappe.db.commit()
            frappe.local.response["http_status_code"] = int(final_info.get("code") or 422)
            return final_info

        # Mark final success on Payment (single point of truth)
        _db_set("Payment", payment.name, {
            "payment_status": "Success",
            "gateway_ref": str(gateway_txn_id),
            "applied_at": now_datetime(),
        })

        # Persist audit metadata (session + payment_intent)
        meta2 = _safe_json_loads(getattr(payment, "metadata", None))
        if isinstance(meta2, dict):
            meta2["stripe_session_id"] = actual_sid
            meta2["stripe_payment_intent"] = str(gateway_txn_id)
            _db_set("Payment", payment.name, {"metadata": _safe_json(meta2, fallback="{}")})

        frappe.db.commit()
        return {"message": "PAYMENT SUCCESSFUL", "data": final_info}

    except Exception as e:
        frappe.db.rollback()

        # Rate limit (version-safe)
        if _looks_like_rate_limit(e):
            frappe.local.response["http_status_code"] = 429
            return {"message": "Error: Too many requests. Please retry later."}

        # Log full traceback server-side, return generic message externally
        frappe.log_error(frappe.get_traceback(), "Stripe Return Error")
        frappe.local.response["http_status_code"] = 500
        return {"message": "System Error: callback failed. Check error log."}


# @frappe.whitelist(allow_guest=True, methods=["GET"])
# def handle_stripe_return(payment_id=None, session_id=None, result=None, **kwargs):
#     """
#     Public return endpoint (GET only). Hardened:
#     - GET only
#     - Rate limit by IP (public)
#     - Validate inputs (payment_id, session_id)
#     - Retrieve Stripe session and verify:
#         (1) session.metadata.payment_id == payment_id
#         (2) session.id matches stored session id if available
#         (3) session.payment_status == "paid"
#         (4) (optional) session amount matches expected cents (best-effort)
#     - If paid: finalize via unified core _finalize_success_payment
#     """
#     try:
#         _enforce_http_method({"GET"})

#         # Rate limit by IP (public endpoint)
#         ip = _get_client_ip()
#         _rate_limit(f"stripe:return:{ip}", max_calls=60, window_sec=30)

#         # Accept legacy param keys if present
#         if not payment_id:
#             payment_id = kwargs.get("payment_id") or kwargs.get("paymentId")
#         if not session_id:
#             session_id = kwargs.get("session_id") or kwargs.get("sessionId") or kwargs.get("token")

#         if not payment_id:
#             return {"message": "Error: payment_id is missing."}

#         payment = _ensure_payment(payment_id)
#         user = getattr(payment, "user", None)
#         if not user:
#             return {"message": "Error: Payment user missing."}

#         # Idempotency: already finalized
#         if getattr(payment, "payment_status", None) == "Success" and getattr(payment, "receipt", None):
#             frappe.db.commit()
#             return {"message": "PAYMENT SUCCESSFUL"}

#         # If user canceled in UX, mark as Failed and stop.
#         if str(result or "").lower() in ("cancel", "canceled", "cancelled"):
#             _db_set("Payment", payment.name, {"payment_status": "Failed", "applied_at": now_datetime()})
#             frappe.db.commit()
#             return {"message": "Payment cancelled"}

#         if not session_id:
#             _db_set("Payment", payment.name, {"payment_status": "Failed", "applied_at": now_datetime()})
#             frappe.db.commit()
#             return {"message": "Missing session_id"}

#         sid = _validate_stripe_id(session_id, "session_id")

#         # Stripe init
#         settings = _get_stripe_settings_latest()
#         stripe.api_key = _get_secret_key(settings)

#         # Retrieve session from Stripe (source of truth)
#         session = stripe.checkout.Session.retrieve(sid)

#         actual_sid = _validate_stripe_id(getattr(session, "id", None), "session.id")
#         if actual_sid != sid:
#             _db_set("Payment", payment.name, {"payment_status": "Failed", "applied_at": now_datetime()})
#             frappe.db.commit()
#             return {"message": "Session mismatch"}

#         # Strong binding: session.metadata.payment_id must match our Payment.name
#         sid_payment_id = None
#         try:
#             sid_payment_id = (getattr(session, "metadata", {}) or {}).get("payment_id")
#         except Exception:
#             sid_payment_id = None

#         if sid_payment_id and str(sid_payment_id) != str(payment.name):
#             _db_set("Payment", payment.name, {"payment_status": "Failed", "applied_at": now_datetime()})
#             frappe.db.commit()
#             return {"message": "Session does not belong to this payment"}

#         # Compare with stored session id (when available)
#         meta = _safe_json_loads(getattr(payment, "metadata", None))
#         stored_session_id = (meta.get("stripe_session_id") or "").strip()
#         if stored_session_id and stored_session_id != actual_sid:
#             _db_set("Payment", payment.name, {"payment_status": "Failed", "applied_at": now_datetime()})
#             frappe.db.commit()
#             return {"message": "Stored session does not match this return"}

#         # Verify paid
#          # <-- intentional typo to prevent accidental paste usage
           
#         # IMPORTANT: fix above line to the correct check:
#         if (getattr(session, "payment_status", None) or "").lower() != "paid":
#             _db_set("Payment", payment.name, {"payment_status": "Failed", "applied_at": now_datetime()})
#             frappe.db.commit()
#             return {"message": "Payment Not Paid"}

#         # Optional amount binding (best-effort):
#         # Compare Stripe amount_total (cents) with expected cents derived from Payment.total_amount.
#         try:
#             expected_usd = _convert_yer_to_usd(float(getattr(payment, "total_amount", 0) or 0))
#             expected_cents = int(round(expected_usd * 100))
#             amount_total = getattr(session, "amount_total", None)
#             if isinstance(amount_total, int) and amount_total > 0 and expected_cents > 0:
#                 if amount_total != expected_cents:
#                     _db_set("Payment", payment.name, {"payment_status": "Failed", "applied_at": now_datetime()})
#                     frappe.db.commit()
#                     return {"message": "Amount mismatch"}
#         except Exception:
#             # If Stripe doesn't provide amount_total in some cases or conversion fails, don't hard-fail.
#             pass

#         # Determine gateway transaction id (prefer payment_intent)
#         pi = getattr(session, "payment_intent", None)
#         gateway_txn_id = _validate_stripe_id(pi or ("pi_" + frappe.generate_hash(length=14)), "payment_intent")

#         # Load linked PTX if exists
#         txn = None
#         linked_txn_name = getattr(payment, "transaction_id", None)
#         if linked_txn_name and frappe.db.exists("Payment Transaction", linked_txn_name):
#             txn = frappe.get_doc("Payment Transaction", linked_txn_name)

#         # Resolve cart_id (prefer Payment.metadata)
#         cart_id = (meta.get("cart_id") or meta.get("cart") or "").strip() or None

#         # Finalize via unified core (single source of truth)
#         final_info = _finalize_success_payment(
#             user=user,
#             payment=payment,
#             txn=txn,
#             cart_id=cart_id,
#             gateway_transaction_id=str(gateway_txn_id),
#             gateway_payload=_safe_json_loads(_json_dumps_safe(session)),
#         )

#         # If unified core returns a resp_error dict, propagate it
#         if isinstance(final_info, dict) and final_info.get("status") == "error":
#             return final_info

#         # Mark final success on Payment
#         _db_set("Payment", payment.name, {
#             "payment_status": "Success",
#             "gateway_ref": str(gateway_txn_id),
#             "applied_at": now_datetime(),
#         })

#         # Persist audit metadata
#         meta2 = _safe_json_loads(getattr(payment, "metadata", None))
#         if isinstance(meta2, dict):
#             meta2["stripe_session_id"] = actual_sid
#             meta2["stripe_payment_intent"] = str(gateway_txn_id)
#             _db_set("Payment", payment.name, {"metadata": _safe_json(meta2, fallback="{}")})

#         frappe.db.commit()
#         return {"message": "PAYMENT SUCCESSFUL", "data": final_info}

#     except Exception as e:
#         frappe.db.rollback()

#         # Rate limit (version-safe)
#         if _looks_like_rate_limit(e):
#             return {"message": "Error: Too many requests. Please retry later."}

#         frappe.log_error(frappe.get_traceback(), "Stripe Return Error")
#         return {"message": "System Error: callback failed. Check error log."}
