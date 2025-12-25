import frappe
from frappe.model.document import Document
from frappe import _

class ZakatNisabHistory(Document):
    def validate(self):
        # إذا لم يكن السجل جديداً (أي أنه موجود مسبقاً ويتم تعديله)
        if not self.is_new():
            frappe.throw(_("لا يمكن تعديل سجلات التاريخ بعد حفظها. هذه السجلات محمية للنظام."))

    def on_trash(self):
        # منع الحذف نهائياً
        frappe.throw(_("غير مسموح بحذف سجلات التاريخ لضمان سلامة التدقيق المالي."))