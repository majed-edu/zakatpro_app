# Copyright (c) 2025, mohammed alhomri and contributors
# For license information, please see license.txt

# import frappe
from frappe.model.document import Document


class PriceSource(Document):
	pass






# {
#  "doctype": "DocType",
#  "name": "Price Source",
#  "module": "Zakat Pro",
#  "custom": 1,
#  "autoname": "format:PRC-{asset_type}-{#####}",
#  "title_field": "provider",
#  "field_order": [
#   "asset_type",
#   "provider",
#   "value",
#   "currency",
#   "effective_date",
#   "created_at"
#  ],
#  "fields": [
#   {
#    "fieldname": "asset_type",
#    "fieldtype": "Select",
#    "label": "Asset Type",
#    "options": "cash\ngold\nsilver\ntrade\nlivestock\nfitr\ncrops\nhoney\nminerals\nstock",
#    "reqd": 1,
#    "in_list_view": 1,
#    "columns": 2
#   },
#   {
#    "fieldname": "provider",
#    "fieldtype": "Data",
#    "label": "Provider",
#    "default": "Manual Entry",
#    "in_list_view": 0
#   },
#   {
#    "fieldname": "value",
#    "fieldtype": "Float",
#    "label": "Value",
#    "reqd": 1,
#    "in_list_view": 1,
#    "columns": 2
#   },
#   {
#    "fieldname": "currency",
#    "fieldtype": "Link",
#    "label": "Currency",
#    "options": "Currency",
#    "default": "YER",
#    "reqd": 1,
#    "in_list_view": 1,
#    "columns": 1
#   },
#   {
#    "fieldname": "effective_date",
#    "fieldtype": "Date",
#    "label": "Effective Date",
#    "default": "Today",
#    "reqd": 1,
#    "in_list_view": 1,
#    "columns": 2
#   },
#   {
#    "fieldname": "created_at",
#    "fieldtype": "Datetime",
#    "label": "Created At",
#    "read_only": 1
#   }
#  ],
#  "permissions": [
#   {
#    "role": "System Manager", "read": 1, "write": 1, "create": 1, "delete": 1
#   },
#   {
#    "role": "Administrator", "read": 1, "write": 1, "create": 1
#   }
#  ]
# }