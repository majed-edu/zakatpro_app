# # Copyright (c) 2025, mohammed alhomri and contributors
# # For license information, please see license.txt

# # import frappe
# from frappe.model.document import Document


# class ZakatType(Document):
# 	pass



import frappe
from frappe.model.document import Document
from frappe.utils import now

class ZakatType(Document):
    def before_save(self):
        # 1. التحقق من أن السجل موجود مسبقاً (وليس إنشاء جديد)
        if not self.is_new():
            # 2. جلب القيمة القديمة من قاعدة البيانات
            old_val = frappe.db.get_value("Zakat Type", self.name, "threshold")
            
            # 3. إذا تغيرت القيمة، سجل في التاريخ
            if old_val is not None and float(old_val) != float(self.threshold or 0):
                self.create_history_log(old_val, self.threshold)

    def create_history_log(self, old_v, new_v):
        # إنشاء سجل في DocType التاريخ
        frappe.get_doc({
            "doctype": "ZakatNisabHistory",
            "zakat_type": self.name,
            "old_value": float(old_v),
            "new_value": float(new_v),
            "changed_by": frappe.session.user or "Administrator",
            "changed_at": now()
        }).insert(ignore_permissions=True)










# {
#   "doctype": "DocType",
#   "name": "Zakat Type",
#   "module": "Zakat Pro",
#   "custom": 1,

#   "allow_rename": 1,
#   "read_only": 0,

#   "field_order": [
#     "code",
#     "title",
#     "asset_type",
#     "calculation_mode",
#     "description",
#     "is_active",
#     "input_schema",
#     "created_by"
#   ],

#   "fields": [
#     {
#       "fieldname": "code",
#       "fieldtype": "Data",
#       "label": "Code",
#       "unique": 1,
#       "reqd": 1
#     },
#     {
#       "fieldname": "title",
#       "fieldtype": "Data",
#       "label": "Title",
#       "reqd": 1
#     },
#     {
#       "fieldname": "asset_type",
#       "fieldtype": "Select",
#       "label": "Asset Type",
#       "options": "cash\ngold\nsilver\ntrade\nlivestock",
#       "reqd": 1
#     },
#     {
#       "fieldname": "calculation_mode",
#       "fieldtype": "Select",
#       "label": "Calculation Mode",
#       "options": "fixed_rate\nprogressive\ncustom",
#       "default": "fixed_rate",
#       "reqd": 1
#     },
#     {
#       "fieldname": "description",
#       "fieldtype": "Text",
#       "label": "Description"
#     },
#     {
#       "fieldname": "is_active",
#       "fieldtype": "Check",
#       "label": "Active",
#       "default": "1"
#     },
#     {
#       "fieldname": "input_schema",
#       "fieldtype": "Long Text",
#       "label": "Input Schema (JSON)",
#       "default": "[]",
#       "description": "JSON Array describing calculator inputs. Example: [{\"name\":\"weight\",\"type\":\"number\",\"label\":\"Weight (g)\",\"required\":true}]"
#     },
#     {
#       "fieldname": "created_by",
#       "fieldtype": "Link",
#       "label": "Created By",
#       "options": "User",
#       "read_only": 1
#     }
#   ],

#   "permissions": [
#     {
#       "role": "System Manager",
#       "read": 1,
#       "write": 1,
#       "create": 1,
#       "delete": 1
#     },
#     {
#       "role": "Administrator",
#       "read": 1,
#       "write": 1,
#       "create": 1
#     },
#     {
#       "role": "Accounts User",
#       "read": 1
#     }
#   ]
# }
