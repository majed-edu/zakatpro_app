# jwt_utils.py
import jwt, time, datetime, frappe
from jwt import ExpiredSignatureError, InvalidTokenError

def _get_settings():
    cfg = frappe.get_site_config() or {}
    secret = cfg.get("jwt_secret") or frappe.conf.get("jwt_secret") or "change-me"
    access_minutes = int(cfg.get("jwt_access_exp_minutes") or frappe.conf.get("jwt_access_exp_minutes") or 15)
    refresh_days = int(cfg.get("jwt_refresh_exp_days") or frappe.conf.get("jwt_refresh_exp_days") or 30)
    return secret, access_minutes, refresh_days

def create_access_token(user):
    secret, access_minutes, _ = _get_settings()
    now = datetime.datetime.utcnow()
    exp = now + datetime.timedelta(minutes=access_minutes)
    payload = {"sub": str(user), "iat": int(now.timestamp()), "exp": int(exp.timestamp()), "type": "access"}
    token = jwt.encode(payload, secret, algorithm="HS256")
    if isinstance(token, bytes): token = token.decode("utf-8")
    return token, int(exp.timestamp())

def create_refresh_token(user):
    secret, _, refresh_days = _get_settings()
    now = datetime.datetime.utcnow()
    exp = now + datetime.timedelta(days=refresh_days)
    # include random nonce to avoid predictability
    payload = {"sub": str(user), "iat": int(now.timestamp()), "exp": int(exp.timestamp()), "type": "refresh", "nonce": frappe.generate_hash(length=32)}
    token = jwt.encode(payload, secret, algorithm="HS256")
    if isinstance(token, bytes): token = token.decode("utf-8")
    return token, int(exp.timestamp())

def decode_token(token):
    secret, _, _ = _get_settings()
    try:
        data = jwt.decode(token, secret, algorithms=["HS256"])
        return data
    except ExpiredSignatureError:
        raise frappe.PermissionError("Token expired")
    except InvalidTokenError:
        raise frappe.PermissionError("Invalid token")

