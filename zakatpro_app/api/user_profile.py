# import frappe
# import json
# from typing import Dict, Any
# from frappe.utils.password import check_password

# from frappe.utils import now

# from .utils import resp_error, resp_success
# from .auth_utils import require_api_key


# # --------------------------------------------------------------------
# # Helpers
# # --------------------------------------------------------------------

# def _get_current_user() -> str | None:
#     """
#     Returns authenticated user injected by require_api_key
#     """
#     user = getattr(frappe.local, "request_user", None)
#     if not user or user == "Guest":
#         return None
#     return user


# def _ensure_user_profile(user: str):
#     """
#     Ensure UserProfile exists.
#     DocType autoname = field:user  → name == user
#     """
#     if frappe.db.exists("UserProfile", user):
#         return frappe.get_doc("UserProfile", user)

#     try:
#         user_doc = frappe.get_doc("User", user)
#     except frappe.DoesNotExistError:
#         raise frappe.ValidationError(f"User not found: {user}")

#     profile = frappe.get_doc({
#         "doctype": "UserProfile",
#         "user": user,
#         "full_name": (
#             f"{user_doc.first_name or ''} {user_doc.last_name or ''}"
#         ).strip(),
#         "email": user_doc.email,
#         "phone": user_doc.mobile_no or "",
#         "email_verified": 0,
#         "phone_verified": 0,
#         "created_at": now(),
#     })

#     profile.insert(ignore_permissions=True)
#     return profile


# # --------------------------------------------------------------------
# # API: Get Profile
# # --------------------------------------------------------------------

# @frappe.whitelist(allow_guest=True)
# @require_api_key
# def user_profile_get(**kwargs):
#     """
#     Get current user's profile.
#     Auth: API Key / Secret
#     """
#     try:
#         user = _get_current_user()
#         if not user:
#             return resp_error("Unauthorized: missing or invalid API credentials", 401)

#         profile = _ensure_user_profile(user)

#         return resp_success(
#             {
#                 "user": profile.user,
#                 "full_name": profile.full_name,
#                 "email": profile.email,
#                 "phone": profile.phone,
#                 "email_verified": int(profile.email_verified),
#                 "phone_verified": int(profile.phone_verified),
#                 "created_at": profile.created_at,
#             },
#             "Profile loaded successfully"
#         )

#     except frappe.ValidationError as e:
#         return resp_error(str(e), 422)
#     except Exception:
#         err = frappe.log_error(frappe.get_traceback(), "UserProfile Get Error")
#         ref = getattr(err, "name", None) or str(err)
#         return resp_error(f"Internal server error. Error ID: {ref}", 500)


# # --------------------------------------------------------------------
# # API: Update Profile
# # --------------------------------------------------------------------

# @frappe.whitelist()
# @require_api_key
# def user_profile_update(**kwargs):
#     try:
#         # -------------------------------------------------
#         # Frappe 15: payload comes from frappe.form_dict
#         # -------------------------------------------------
#         data = frappe.form_dict or {}

#         user = _get_current_user()
#         if not user:
#             return resp_error("Unauthorized: missing or invalid API credentials", 401)

#         profile = _ensure_user_profile(user)
#         user_doc = frappe.get_doc("User", user)

#         # -----------------------------
#         # Full Name
#         # -----------------------------
#         if data.get("full_name"):
#             full_name = str(data.get("full_name")).strip()
#             if not full_name:
#                 return resp_error("full_name cannot be empty", 422)

#             profile.full_name = full_name

#             parts = full_name.split(" ", 1)
#             first_name = parts[0]
#             last_name = parts[1] if len(parts) > 1 else ""

#             frappe.db.set_value(
#                 "User",
#                 user,
#                 {
#                     "first_name": first_name,
#                     "last_name": last_name,
#                 }
#             )

#         # -----------------------------
#         # Phone
#         # -----------------------------
#         if data.get("phone"):
#             phone = str(data.get("phone")).strip()
#             profile.phone = phone

#             frappe.db.set_value(
#                 "User",
#                 user,
#                 "mobile_no",
#                 phone
#             )

#         # -----------------------------
#         # Password
#         # -----------------------------
#         if data.get("password"):
#             pwd = str(data.get("password"))
#             if len(pwd) < 6:
#                 return resp_error("Password must be at least 6 characters", 422)

#             user_doc.new_password = pwd
#             user_doc.save(ignore_permissions=True)

#         profile.save(ignore_permissions=True)
#         frappe.db.commit()

#         return resp_success({}, "Profile updated successfully")

#     except frappe.ValidationError as e:
#         return resp_error(str(e), 422)
#     except Exception:
#         err = frappe.log_error(frappe.get_traceback(), "UserProfile Update Error")
#         ref = getattr(err, "name", None) or str(err)
#         return resp_error(f"Internal server error. Error ID: {ref}", 500)


# # --------------------------------------------------------------------
# # API: Verify Email / Phone
# # --------------------------------------------------------------------

# @frappe.whitelist()
# @require_api_key
# def user_profile_verify(email_verified=None, phone_verified=None, **kwargs):
#     """
#     Mark email / phone as verified.
#     (Actual OTP logic can be added later)
#     """
#     try:
#         user = _get_current_user()
#         if not user:
#             return resp_error("Unauthorized: missing or invalid API credentials", 401)

#         profile = _ensure_user_profile(user)
#         updated = False

#         if email_verified:
#             profile.email_verified = 1
#             updated = True

#         if phone_verified:
#             profile.phone_verified = 1
#             updated = True

#         if not updated:
#             return resp_error("Nothing to verify", 422)

#         profile.save(ignore_permissions=True)
#         frappe.db.commit()

#         return resp_success({}, "Verification updated successfully")

#     except frappe.ValidationError as e:
#         return resp_error(str(e), 422)
#     except Exception:
#         err = frappe.log_error(frappe.get_traceback(), "UserProfile Verify Error")
#         ref = getattr(err, "name", None) or str(err)
#         return resp_error(f"Internal server error. Error ID: {ref}", 500)
    
# # --------------------------------------------------------------------
# # API: Change Password

import frappe
from frappe import _
from frappe.utils import cstr, now
from .utils import resp_error, resp_success
# افترض أن لديك ملف utils يحتوي على دوال الرد الموحدة

# --------------------------------------------------------------------
# 🔐 Security & Core Logic
# --------------------------------------------------------------------

def _get_authenticated_email() -> str:
    """
    Get the currently authenticated user's email safely.
    Frappe stores the unique email in `frappe.session.user`.
    """
    user_email = frappe.session.user
    
    # التحقق الصارم: هل هو ضيف؟
    if user_email == "Guest":
        frappe.throw(_("Authentication Required"), exc=frappe.AuthenticationError)
        
    return user_email

def _sync_user_profile(user_email: str):
    """
    Retrieves the UserProfile. If it doesn't exist, it creates one
    using data from the core 'User' Doctype.
    """
    # 1. المحاولة الأولى: هل البروفايل موجود؟
    # بما أننا ضبطنا autoname: field:user، فإن اسم المستند هو الإيميل نفسه
    if frappe.db.exists("UserProfile", user_email):
        return frappe.get_doc("UserProfile", user_email)

    # 2. المحاولة الثانية: الإنشاء (Sync)
    # نجلب بيانات المستخدم الأصلي من جدول User
    try:
        core_user = frappe.get_doc("User", user_email)
    except frappe.DoesNotExistError:
        frappe.throw(_("System User not found"), exc=frappe.ValidationError)

    # 3. إنشاء البروفايل الجديد
    try:
        # ملاحظة: لا نحتاج لتعيين حقل 'email' يدوياً هنا
        # لأنه سيتم جلبه تلقائياً من 'user' بفضل إعدادات (fetch_from)
        new_profile = frappe.get_doc({
            "doctype": "UserProfile",
            "user": user_email, # 👈 الربط الأساسي (الإيميل)
            "full_name": core_user.full_name,
            "phone": core_user.mobile_no or core_user.phone or "",
            "email_verified": 0, # قيم افتراضية
            "phone_verified": 0,
            "created_at": now()
        })
        
        # ignore_permissions=True لأن المستخدم قد لا يملك صلاحية إنشاء بروفايل لنفسه مباشرة
        # نحن نقوم بذلك نيابة عنه كعملية نظام
        new_profile.insert(ignore_permissions=True)
        return new_profile

    except frappe.DuplicateEntryError:
        # حماية من تضارب الطلبات المتزامنة (Race Condition)
        # إذا تم إنشاؤه في جزء من الثانية قبل هذا السطر، نعيده ببساطة
        return frappe.get_doc("UserProfile", user_email)
        
    except Exception as e:
        frappe.log_error(f"Profile Sync Error for {user_email}: {str(e)}")
        raise frappe.ValidationError(_("Could not create user profile"))

# --------------------------------------------------------------------
# 🚀 API Endpoint
# --------------------------------------------------------------------

@frappe.whitelist(methods=["GET"])
def user_profile_get():
    """
    API endpoint to fetch user profile.
    Uses Standard Frappe Session Auth (Cookies/Token).
    """
    try:
        # 1. التحقق من الهوية (الإيميل هو الهوية)
        user_email = _get_authenticated_email()

        # 2. جلب أو إنشاء البروفايل
        profile_doc = _sync_user_profile(user_email)

        # 3. تجهيز البيانات لتطبيق Flutter
        # يجب أن تتطابق المفاتيح هنا مع UserEntity.fromMap في فلاتر
        response_data = {
            # نرسل الإيميل كـ name وكـ email لضمان عمل الكود في كل الحالات
            "name": cstr(profile_doc.name),   # هذا هو الإيميل (ID)
            "user_id": cstr(profile_doc.name), # زيادة تأكيد للتطبيق
            
            "email": cstr(profile_doc.email), # سيأتي من الـ fetch
            "full_name": cstr(profile_doc.full_name),
            "phone": cstr(profile_doc.phone),
            
            # تحويل القيم البوليانية إلى 0 أو 1 أو true/false
            "email_verified": 1 if profile_doc.email_verified else 0,
            "phone_verified": 1 if profile_doc.phone_verified else 0,
            
            "creation": profile_doc.created_at
        }

        return resp_success(response_data, _("Profile loaded successfully"))

    except frappe.AuthenticationError:
        return resp_error(_("You are not logged in"), 401)
        
    except Exception as e:
        # تسجيل الخطأ الحقيقي في السيرفر
        frappe.log_error(frappe.get_traceback(), "API: user_profile_get")
        # الرد برسالة عامة للمستخدم
        return resp_error(_("Something went wrong while loading profile"), 500)