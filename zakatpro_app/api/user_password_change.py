# zakatpro_app/api/user_password_change.py
import frappe
from frappe.utils.password import check_password, update_password
from .utils import resp_error, resp_success
from .auth_utils import require_api_key, generate_user_api_credentials

@frappe.whitelist(methods=["POST"], allow_guest=True)
@require_api_key
def user_password_changing(**kwargs):
    savepoint = "pwd_change_sp"
    frappe.db.savepoint(savepoint)

    try:
        data = frappe.local.form_dict or {}

        user = getattr(frappe.local, "request_user", None)
        if not user:
            frappe.db.rollback(savepoint)
            return resp_error("Unauthorized", 401)

        current_password = str(data.get("current_password", "")).strip()
        new_password = str(data.get("new_password", "")).strip()

        if not current_password or not new_password:
            frappe.db.rollback(savepoint)
            return resp_error("current_password and new_password are required", 422)

        if len(new_password) < 6:
            frappe.db.rollback(savepoint)
            return resp_error("New password must be at least 6 characters", 422)

        # تحقق كلمة المرور الحالية
        if not check_password(user, current_password):
            frappe.db.rollback(savepoint)
            return resp_error("Current password is incorrect", 403)

        # تغيير كلمة المرور بالطريقة القياسية (بدون Doc.save)
        update_password(user, new_password, logout_all_sessions=True)

        # توليد مفاتيح API جديدة وتخزينها
        api_key, api_secret = generate_user_api_credentials(user)

        frappe.db.commit()

        # مهم: رجّع التوكن الجديد للعميل فوراً
        return resp_success(
            {"api_key": api_key, "api_secret": api_secret},
            "Password changed successfully",
        )

    except Exception:
        frappe.db.rollback(savepoint)
        err = frappe.log_error(frappe.get_traceback(), "User Password Change Error")
        ref = getattr(err, "name", None) or str(err)
        return resp_error(f"Internal server error. Error ID: {ref}", 500)
