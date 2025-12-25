import json
import hmac
import hashlib
import requests

# --------------------------------------------------
# CONFIG
# --------------------------------------------------
WEBHOOK_URL = "http://localhost:8000/api/method/zakatpro_app.api.paypal_webhook"

PAYPAL_WEBHOOK_SECRET = "CHANGE_ME_TO_RANDOM_SECRET"

# استخدم transaction_id حقيقي من Payment Transaction
PAYLOAD = {
    "transaction_id": "TXN-94d8e686b0c34ef65e8d446b74a1cda7ef6b341fbfbd580f3c3d352e",
    "status": "Pending",   # أو FAILED
    "amount": 800000.0
}

# --------------------------------------------------
# SIGNATURE GENERATION (MUST MATCH SERVER LOGIC)
# --------------------------------------------------
raw_payload = json.dumps(
    PAYLOAD,
    sort_keys=True,
    separators=(",", ":")
)

signature = hmac.new(
    PAYPAL_WEBHOOK_SECRET.encode("utf-8"),
    raw_payload.encode("utf-8"),
    hashlib.sha256
).hexdigest()

# --------------------------------------------------
# SEND WEBHOOK
# --------------------------------------------------
headers = {
    "Content-Type": "application/json",
    "PayPal-Signature": signature
}

response = requests.post(
    WEBHOOK_URL,
    data=raw_payload,
    headers=headers,
    timeout=10
)

print("Status Code:", response.status_code)
print("Response:", response.text)
