import frappe
import json
from typing import Dict, Any
from frappe.utils.password import check_password

from frappe.utils import now

from .utils import resp_error, resp_success
from .auth_utils import require_api_key


# --------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------

def _get_current_user() -> str | None:
    """
    Returns authenticated user injected by require_api_key
    """
    user = getattr(frappe.local, "request_user", None)
    if not user or user == "Guest":
        return None
    return user


def _ensure_user_profile(user: str):
    """
    Ensure UserProfile exists.
    DocType autoname = field:user  → name == user
    """
    if frappe.db.exists("UserProfile", user):
        return frappe.get_doc("UserProfile", user)

    try:
        user_doc = frappe.get_doc("User", user)
    except frappe.DoesNotExistError:
        raise frappe.ValidationError(f"User not found: {user}")

    profile = frappe.get_doc({
        "doctype": "UserProfile",
        "user": user,
        "full_name": (
            f"{user_doc.first_name or ''} {user_doc.last_name or ''}"
        ).strip(),
        "email": user_doc.email,
        "phone": user_doc.mobile_no or "",
        "email_verified": 0,
        "phone_verified": 0,
        "created_at": now(),
    })

    profile.insert(ignore_permissions=True)
    return profile


# --------------------------------------------------------------------
# API: Get Profile
# --------------------------------------------------------------------

@frappe.whitelist()
@require_api_key
def user_profile_get(**kwargs):
    """
    Get current user's profile.
    Auth: API Key / Secret
    """
    try:
        user = _get_current_user()
        if not user:
            return resp_error("Unauthorized: missing or invalid API credentials", 401)

        profile = _ensure_user_profile(user)

        return resp_success(
            {
                "user": profile.user,
                "full_name": profile.full_name,
                "email": profile.email,
                "phone": profile.phone,
                "email_verified": int(profile.email_verified),
                "phone_verified": int(profile.phone_verified),
                "created_at": profile.created_at,
            },
            "Profile loaded successfully"
        )

    except frappe.ValidationError as e:
        return resp_error(str(e), 422)
    except Exception:
        err = frappe.log_error(frappe.get_traceback(), "UserProfile Get Error")
        ref = getattr(err, "name", None) or str(err)
        return resp_error(f"Internal server error. Error ID: {ref}", 500)


# --------------------------------------------------------------------
# API: Update Profile
# --------------------------------------------------------------------

@frappe.whitelist()
@require_api_key
def user_profile_update(**kwargs):
    try:
        # -------------------------------------------------
        # Frappe 15: payload comes from frappe.form_dict
        # -------------------------------------------------
        data = frappe.form_dict or {}

        user = _get_current_user()
        if not user:
            return resp_error("Unauthorized: missing or invalid API credentials", 401)

        profile = _ensure_user_profile(user)
        user_doc = frappe.get_doc("User", user)

        # -----------------------------
        # Full Name
        # -----------------------------
        if data.get("full_name"):
            full_name = str(data.get("full_name")).strip()
            if not full_name:
                return resp_error("full_name cannot be empty", 422)

            profile.full_name = full_name

            parts = full_name.split(" ", 1)
            first_name = parts[0]
            last_name = parts[1] if len(parts) > 1 else ""

            frappe.db.set_value(
                "User",
                user,
                {
                    "first_name": first_name,
                    "last_name": last_name,
                }
            )

        # -----------------------------
        # Phone
        # -----------------------------
        if data.get("phone"):
            phone = str(data.get("phone")).strip()
            profile.phone = phone

            frappe.db.set_value(
                "User",
                user,
                "mobile_no",
                phone
            )

        # -----------------------------
        # Password
        # -----------------------------
        if data.get("password"):
            pwd = str(data.get("password"))
            if len(pwd) < 6:
                return resp_error("Password must be at least 6 characters", 422)

            user_doc.new_password = pwd
            user_doc.save(ignore_permissions=True)

        profile.save(ignore_permissions=True)
        frappe.db.commit()

        return resp_success({}, "Profile updated successfully")

    except frappe.ValidationError as e:
        return resp_error(str(e), 422)
    except Exception:
        err = frappe.log_error(frappe.get_traceback(), "UserProfile Update Error")
        ref = getattr(err, "name", None) or str(err)
        return resp_error(f"Internal server error. Error ID: {ref}", 500)


# --------------------------------------------------------------------
# API: Verify Email / Phone
# --------------------------------------------------------------------

@frappe.whitelist()
@require_api_key
def user_profile_verify(email_verified=None, phone_verified=None, **kwargs):
    """
    Mark email / phone as verified.
    (Actual OTP logic can be added later)
    """
    try:
        user = _get_current_user()
        if not user:
            return resp_error("Unauthorized: missing or invalid API credentials", 401)

        profile = _ensure_user_profile(user)
        updated = False

        if email_verified:
            profile.email_verified = 1
            updated = True

        if phone_verified:
            profile.phone_verified = 1
            updated = True

        if not updated:
            return resp_error("Nothing to verify", 422)

        profile.save(ignore_permissions=True)
        frappe.db.commit()

        return resp_success({}, "Verification updated successfully")

    except frappe.ValidationError as e:
        return resp_error(str(e), 422)
    except Exception:
        err = frappe.log_error(frappe.get_traceback(), "UserProfile Verify Error")
        ref = getattr(err, "name", None) or str(err)
        return resp_error(f"Internal server error. Error ID: {ref}", 500)
    
# --------------------------------------------------------------------
# API: Change Password



@frappe.whitelist()
@require_api_key
def user_password_change(**kwargs):
    try:
        data = frappe.form_dict or {}

        user = getattr(frappe.local, "request_user", None)
        if not user:
            return resp_error("Unauthorized", 401)

        current_password = str(data.get("current_password", "")).strip()
        new_password = str(data.get("new_password", "")).strip()

        if not current_password or not new_password:
            return resp_error("current_password and new_password are required", 422)

        if len(new_password) < 6:
            return resp_error("New password must be at least 6 characters", 422)

        # ✅ التحقق الصحيح من كلمة المرور الحالية (Frappe 15)
        if not check_password(user, current_password):
            return resp_error("Current password is incorrect", 403)

        # تغيير كلمة المرور
        user_doc = frappe.get_doc("User", user)
        user_doc.new_password = new_password
        user_doc.save(ignore_permissions=True)

        frappe.db.commit()

        return resp_success({}, "Password changed successfully")

    except frappe.AuthenticationError:
        return resp_error("Authentication failed", 401)
    except Exception:
        err = frappe.log_error(frappe.get_traceback(), "User Password Change Error")
        ref = getattr(err, "name", None) or str(err)
        return resp_error(f"Internal server error. Error ID: {ref}", 500)
