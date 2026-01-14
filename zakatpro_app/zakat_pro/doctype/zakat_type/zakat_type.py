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
#  "actions": [],
#  "allow_rename": 1,
#  "autoname": "field:code",
#  "creation": "2025-12-24 07:05:40.325565",
#  "doctype": "DocType",
#  "engine": "InnoDB",
#  "field_order": [
#   "code",
#   "title",
#   "is_active",
#   "section_break_config",
#   "asset_type",
#   "calculation_mode",
#   "unit",
#   "column_break_1",
#   "threshold",
#   "zakat_rate",
#   "initial_price",
#   "section_break_schema",
#   "input_schema",
#   "description",
#   "created_by"
#  ],
#  "fields": [
#   {
#    "columns": 2,
#    "description": "Unique Identifier (e.g. GOLD, FITR, CROPS_RAIN)",
#    "fieldname": "code",
#    "fieldtype": "Data",
#    "in_list_view": 1,
#    "label": "Code",
#    "reqd": 1,
#    "unique": 1
#   },
#   {
#    "columns": 3,
#    "fieldname": "title",
#    "fieldtype": "Data",
#    "in_list_view": 1,
#    "label": "Title",
#    "reqd": 1
#   },
#   {
#    "columns": 1,
#    "default": "1",
#    "fieldname": "is_active",
#    "fieldtype": "Check",
#    "in_list_view": 1,
#    "label": "Active"
#   },
#   {
#    "fieldname": "section_break_config",
#    "fieldtype": "Section Break",
#    "label": "Configuration"
#   },
#   {
#    "fieldname": "asset_type",
#    "fieldtype": "Select",
#    "label": "Asset Type",
#    "options": "cash\ngold\nsilver\ntrade\nlivestock\nfitr\ncrops\nhoney\nminerals\nstock",
#    "reqd": 1
#   },
#   {
#    "default": "fixed_rate",
#    "fieldname": "calculation_mode",
#    "fieldtype": "Select",
#    "label": "Calculation Mode",
#    "options": "fixed_rate\nweight_based\namount_based\ncount_based\nlivestock_table\ncustom_logic",
#    "reqd": 1
#   },
#   {
#    "default": "Gram",
#    "fieldname": "unit",
#    "fieldtype": "Data",
#    "label": "Unit"
#   },
#   {
#    "fieldname": "column_break_1",
#    "fieldtype": "Column Break"
#   },
#   {
#    "columns": 1,
#    "default": "0",
#    "fieldname": "threshold",
#    "fieldtype": "Float",
#    "in_list_view": 1,
#    "label": "Nisab",
#    "reqd": 1
#   },
#   {
#    "bold": 1,
#    "description": "Enter the current price here. The system will auto-create a Price Source record.",
#    "fieldname": "initial_price",
#    "fieldtype": "Float",
#    "label": "Current Market Price"
#   },
#   {
#    "columns": 1,
#    "default": "0.025",
#    "fieldname": "zakat_rate",
#    "fieldtype": "Float",
#    "in_list_view": 1,
#    "label": "Rate",
#    "reqd": 1
#   },
#   {
#    "fieldname": "section_break_schema",
#    "fieldtype": "Section Break",
#    "label": "App Configuration"
#   },
#   {
#    "default": "[]",
#    "fieldname": "input_schema",
#    "fieldtype": "Code",
#    "label": "Input Schema (JSON)",
#    "options": "JSON"
#   },
#   {
#    "fieldname": "description",
#    "fieldtype": "Text",
#    "label": "Description"
#   },
#   {
#    "fieldname": "created_by",
#    "fieldtype": "Link",
#    "label": "Created By",
#    "options": "User",
#    "read_only": 1
#   }
#  ],
#  "links": [],
#  "modified": "2025-12-24 23:13:22.457514",
#  "modified_by": "Administrator",
#  "module": "Zakat Pro",
#  "name": "Zakat Type",
#  "naming_rule": "By fieldname",
#  "owner": "Administrator",
#  "permissions": [
#   {
#    "create": 1,
#    "delete": 1,
#    "read": 1,
#    "role": "System Manager",
#    "write": 1
#   },
#   {
#    "create": 1,
#    "read": 1,
#    "role": "Administrator",
#    "write": 1
#   },
#   {
#    "create": 1,
#    "delete": 1,
#    "email": 1,
#    "export": 1,
#    "print": 1,
#    "read": 1,
#    "report": 1,
#    "role": "Zakat Admin",
#    "share": 1,
#    "write": 1
#   }
#  ],
#  "row_format": "Dynamic",
#  "sort_field": "modified",
#  "sort_order": "DESC",
#  "states": []
# }