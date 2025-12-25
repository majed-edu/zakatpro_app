import frappe
from frappe.utils import now

from zakatpro_app.security.paypal import verify_paypal_signature


@frappe.whitelist(allow_guest=True)
def paypal_webhook():
    try:
        req = frappe.request

        if req.method != "POST":
            frappe.throw("Invalid method", frappe.PermissionError)
        frappe.log_error(payload, "WEBHOOK PAYLOAD DEBUG")

        # 🔴 هذا هو المفتاح
        raw_body = req.get_data(as_text=True)
        if not raw_body:
            frappe.throw("Empty body", frappe.ValidationError)

        payload = frappe.parse_json(raw_body)

        # --------------------------------------------------
        # 1) Verify PayPal Signature (CORRECT)
        # --------------------------------------------------
        signature = req.headers.get("PayPal-Signature")
        if not verify_paypal_signature(signature, raw_body):
            frappe.throw("Invalid PayPal signature", frappe.PermissionError)

        # --------------------------------------------------
        # 2) Extract data
        # --------------------------------------------------
        txn_id = payload.get("transaction_id")
        status = payload.get("status")
        amount = float(payload.get("amount", 0))

        if not txn_id or status not in {"COMPLETED", "FAILED"}:
            frappe.throw("Invalid webhook data", frappe.ValidationError)

        txn = frappe.get_doc(
            "Payment Transaction",
            {"transaction_id": txn_id}
        )

        if txn.status != "Pending":
            return {"ok": True, "message": "Already processed"}

        payment = frappe.get_doc("Payment", txn.payment)

        if float(txn.amount) != amount or float(payment.total_amount) != amount:
            frappe.throw("Amount mismatch", frappe.PermissionError)

        if status == "COMPLETED":
            txn.status = "Completed"
            payment.payment_status = "Paid"
        else:
            txn.status = "Failed"
            payment.payment_status = "Failed"

        txn.completed_at = now()

        payment.save(ignore_permissions=True)
        txn.save(ignore_permissions=True)

        frappe.db.commit()
        return {"ok": True}
        frappe.log_error(payload, "WEBHOOK PAYLOAD DEBUG")

    except Exception:
        frappe.log_error(payload, "WEBHOOK PAYLOAD DEBUG")

        frappe.log_error(frappe.get_traceback(), "PayPal Webhook Error")
        return {"ok": False}
