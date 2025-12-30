import hmac
import hashlib
import frappe


def verify_paypal_signature(signature, raw_body):
    if not signature or not raw_body:
        return False

    secret = frappe.conf.get("paypal_webhook_secret")
    if not secret:
        return False

    expected = hmac.new(
        secret.encode("utf-8"),
        raw_body.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()

    return hmac.compare_digest(signature, expected)
