import frappe
import hashlib
import uuid
import random
from datetime import timedelta

from frappe.utils import now_datetime
from frappe.utils.password import update_password
from frappe.utils.data import escape_html

from .utils import resp_error, resp_success


# --------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------

def _hash_token(token: str) -> str:
    """Hash token securely using SHA256"""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _generate_otp(length: int = 4) -> str:
    """Generate numeric OTP (Frappe 15 compatible)"""
    length = length if length and length > 0 else 4
    min_val = 10 ** (length - 1)
    max_val = (10 ** length) - 1
    return str(random.randint(min_val, max_val))


def _add_minutes(base_dt, minutes: int):
    """Add minutes to datetime (Frappe 15 compatible)"""
    return base_dt + timedelta(minutes=minutes)


# ====================================================================
# 1️⃣ Forgot Password – Request OTP (Guest)
# ====================================================================

@frappe.whitelist(allow_guest=True)
def auth_forgot_password_request(**kwargs):
    try:
        data = frappe.form_dict or kwargs or {}
        email = str(data.get("email", "")).strip().lower()

        if not email:
            return resp_error("Email is required", 422)

        user = frappe.db.get_value("User", {"email": email}, "name")

        # 🔐 Do not reveal whether user exists
        if not user:
            return resp_success(
                {},
                "If the email exists, a verification code has been sent"
            )

        otp = _generate_otp(4)
        otp_hash = _hash_token(otp)

        # Invalidate previous unused tokens
        frappe.db.sql(
            """
            UPDATE `tabPasswordResetToken`
            SET used = 1
            WHERE email = %s AND used = 0
            """,
            (email,)
        )

        frappe.get_doc({
            "doctype": "PasswordResetToken",
            "user": user,
            "email": email,
            "token_hash": otp_hash,
            "expires_at": _add_minutes(now_datetime(), 10),
            "used": 0,
        }).insert(ignore_permissions=True)

        frappe.sendmail(
            recipients=[email],
            subject="Password Reset Code",
            message=f"""
                <p>Your password reset code is:</p>
                <h2>{escape_html(otp)}</h2>
                <p>This code will expire in 10 minutes.</p>
            """
        )

        frappe.db.commit()

        return resp_success(
            {},
            "If the email exists, a verification code has been sent"
        )

    except Exception:
        err = frappe.log_error(
            frappe.get_traceback(),
            "Forgot Password Request Error"
        )
        ref = getattr(err, "name", None) or str(err)
        return resp_error(
            f"Internal server error. Error ID: {ref}",
            500
        )


# ====================================================================
# 2️⃣ Verify OTP – Return Reset Token (Guest)
# ====================================================================

@frappe.whitelist(allow_guest=True)
def auth_forgot_password_verify(**kwargs):
    try:
        data = frappe.form_dict or kwargs or {}

        email = str(data.get("email", "")).strip().lower()
        code = str(data.get("code", "")).strip()

        if not email or not code:
            return resp_error("Email and code are required", 422)

        token_hash = _hash_token(code)

        row = frappe.db.get_row(
            """
            SELECT name, user, expires_at, used
            FROM `tabPasswordResetToken`
            WHERE email = %s AND token_hash = %s
            ORDER BY creation DESC
            LIMIT 1
            """,
            (email, token_hash),
            as_dict=True
        )

        if not row:
            return resp_error("Invalid verification code", 401)

        if int(row.used) == 1:
            return resp_error("Verification code already used", 401)

        if now_datetime() > row.expires_at:
            return resp_error("Verification code expired", 401)

        # Mark OTP as used
        frappe.db.set_value("PasswordResetToken", row.name, "used", 1)

        reset_token = str(uuid.uuid4())
        reset_token_hash = _hash_token(reset_token)

        frappe.get_doc({
            "doctype": "PasswordResetToken",
            "user": row.user,
            "email": email,
            "token_hash": reset_token_hash,
            "expires_at": _add_minutes(now_datetime(), 15),
            "used": 0,
        }).insert(ignore_permissions=True)

        frappe.db.commit()

        return resp_success(
            {"reset_token": reset_token},
            "Verification successful"
        )

    except Exception:
        err = frappe.log_error(
            frappe.get_traceback(),
            "Forgot Password Verify Error"
        )
        ref = getattr(err, "name", None) or str(err)
        return resp_error(
            f"Internal server error. Error ID: {ref}",
            500
        )


# ====================================================================
# 3️⃣ Reset Password – Forgot Password Flow (Guest)
# ====================================================================

@frappe.whitelist(allow_guest=True)
def auth_reset_password(**kwargs):
    try:
        data = frappe.form_dict or kwargs or {}

        reset_token = str(data.get("reset_token", "")).strip()
        new_password = str(data.get("new_password", "")).strip()

        if not reset_token or not new_password:
            return resp_error(
                "reset_token and new_password are required",
                422
            )

        if len(new_password) < 6:
            return resp_error(
                "Password must be at least 6 characters",
                422
            )

        token_hash = _hash_token(reset_token)

        row = frappe.db.get_row(
            """
            SELECT name, user, expires_at, used
            FROM `tabPasswordResetToken`
            WHERE token_hash = %s
            ORDER BY creation DESC
            LIMIT 1
            """,
            (token_hash,),
            as_dict=True
        )

        if not row:
            return resp_error("Invalid reset token", 401)

        if int(row.used) == 1:
            return resp_error("Reset token already used", 401)

        if now_datetime() > row.expires_at:
            return resp_error("Reset token expired", 401)

        # ✅ Official Frappe 15 password update
        update_password(row.user, new_password)

        frappe.db.set_value("PasswordResetToken", row.name, "used", 1)

        # Invalidate all other tokens for this user
        frappe.db.sql(
            """
            UPDATE `tabPasswordResetToken`
            SET used = 1
            WHERE user = %s
            """,
            (row.user,)
        )

        frappe.db.commit()

        return resp_success(
            {},
            "Password reset successfully. Please login again."
        )

    except Exception:
        err = frappe.log_error(
            frappe.get_traceback(),
            "Reset Password Error"
        )
        ref = getattr(err, "name", None) or str(err)
        return resp_error(
            f"Internal server error. Error ID: {ref}",
            500
        )
