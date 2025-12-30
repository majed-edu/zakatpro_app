# import frappe
# from frappe.utils import get_request_site_address


# def prevent_manual_change(doc, method):
#     """
#     Block and log any direct modification attempt of nisab_value.
#     All changes must go through official API.
#     """

#     # Allow creation
#     if doc.is_new():
#         return

#     old = doc.get_doc_before_save()
#     if not old:
#         return

#     # Detect tampering
#     if old.nisab_value != doc.nisab_value:
#         _log_tamper_attempt(
#             zakat_type=doc.name,
#             old_value=old.nisab_value,
#             new_value=doc.nisab_value
#         )

#         raise frappe.PermissionError(
#             "Direct modification of Nisab is not allowed. Use official API."
#         )


# def _log_tamper_attempt(zakat_type, old_value, new_value):
#     """
#     Log tampering attempt in Error Log for audit & security review.
#     """

#     user = frappe.session.user
#     ip = frappe.local.request_ip or "unknown"

#     message = (
#         f"TAMPER ATTEMPT DETECTED\n"
#         f"DocType: Zakat Type\n"
#         f"Zakat Type: {zakat_type}\n"
#         f"User: {user}\n"
#         f"IP: {ip}\n"
#         f"Old Value: {old_value}\n"
#         f"New Value: {new_value}"
#     )

#     frappe.log_error(
#         title="Zakat Nisab Tamper Attempt",
#         message=message
#     )








import frappe
from frappe.utils import now, add_to_date

def prevent_manual_change(doc, method=None):
    # استخدام doc.get_doc_before_save() لجلب البيانات قبل التعديل بدقة
    old_doc = doc.get_doc_before_save()
    if old_doc:
        old_val = float(old_doc.threshold or 0)
        new_val = float(doc.threshold or 0)
        
        if old_val != new_val:
            log_to_history(doc.name, "Nisab", old_val, new_val)

def log_price_change(doc, method=None):
    # مقارنة السعر (value) قبل الحفظ وبعد التعديل
    old_doc = doc.get_doc_before_save()
    if old_doc:
        old_val = float(old_doc.value or 0)
        new_val = float(doc.value or 0)
        
        if old_val != new_val:
            log_to_history(f"{doc.asset_type} ({doc.name})", "Price", old_val, new_val)

def log_to_history(zakat_type, change_type, old_val, new_val):
    # منع التكرار: التأكد أننا لم نضف سجلاً مطاباً في آخر 5 ثوانٍ
    last_record_time = add_to_date(now(), seconds=-5)
    
    exists = frappe.db.exists("ZakatNisabHistory", {
        "zakat_type": zakat_type,
        "change_type": change_type,
        "creation": [">", last_record_time],
        "old_value": old_val,
        "new_value": new_val
    })
    
    if not exists:
        new_log = frappe.new_doc("ZakatNisabHistory")
        new_log.zakat_type = zakat_type
        new_log.change_type = change_type
        new_log.old_value = old_val
        new_log.new_value = new_val
        new_log.changed_by = frappe.session.user
        new_log.changed_at = now()
        new_log.insert(ignore_permissions=True)