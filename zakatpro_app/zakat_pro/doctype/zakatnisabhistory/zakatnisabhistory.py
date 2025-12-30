# # Copyright (c) 2025, mohammed alhomri and contributors
# # For license information, please see license.txt

# # import frappe
# from frappe.model.document import Document


# class ZakatNisabHistory(Document):
# 	pass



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






# {
#  "actions": [],
#  "autoname": "format:{change_type}-{zakat_type}-{changed_at}",
#  "creation": "2025-12-25 00:01:04.274514",
#  "doctype": "DocType",
#  "engine": "InnoDB",
#  "field_order": [
#   "zakat_type",
#   "change_type",
#   "old_value",
#   "new_value",
#   "changed_by",
#   "changed_at"
#  ],
#  "fields": [
#   {
#    "fieldname": "zakat_type",
#    "fieldtype": "Data",
#    "in_list_view": 1,
#    "label": "Zakat Type / Source",
#    "read_only": 1,
#    "reqd": 1
#   },
#   {
#    "fieldname": "change_type",
#    "fieldtype": "Select",
#    "in_list_view": 1,
#    "label": "Change Type",
#    "options": "Nisab\nPrice",
#    "read_only": 1,
#    "reqd": 1
#   },
#   {
#    "fieldname": "old_value",
#    "fieldtype": "Currency",
#    "in_list_view": 1,
#    "label": "Old Value",
#    "read_only": 1,
#    "reqd": 1
#   },
#   {
#    "fieldname": "new_value",
#    "fieldtype": "Currency",
#    "in_list_view": 1,
#    "label": "New Value",
#    "read_only": 1,
#    "reqd": 1
#   },
#   {
#    "fieldname": "changed_by",
#    "fieldtype": "Link",
#    "label": "By",
#    "options": "User",
#    "read_only": 1
#   },
#   {
#    "default": "Now",
#    "fieldname": "changed_at",
#    "fieldtype": "Datetime",
#    "in_list_view": 1,
#    "label": "Date",
#    "read_only": 1
#   }
#  ],
#  "links": [],
#  "modified": "2025-12-25 00:40:00.000000",
#  "modified_by": "Administrator",
#  "module": "Zakat Pro",
#  "name": "ZakatNisabHistory",
#  "naming_rule": "Expression",
#  "owner": "Administrator",
#  "permissions": [
#   {
#    "create": 0,
#    "delete": 0,
#    "read": 1,
#    "role": "System Manager",
#    "write": 0,
#    "report": 1,
#    "export": 1
#   }
#  ],
#  "row_format": "Dynamic",
#  "sort_field": "changed_at",
#  "sort_order": "DESC",
#  "states": []
# }