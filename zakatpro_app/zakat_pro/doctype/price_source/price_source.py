# Copyright (c) 2025, mohammed alhomri and contributors
# For license information, please see license.txt

# import frappe
from frappe.model.document import Document


class PriceSource(Document):
	pass
# {
#   "doctype": "DocType",
#   "name": "Price Source",
#   "module": "Zakat Pro",
#   "custom": 1,

#   "field_order": [
#     "asset_type",
#     "provider",
#     "value",
#     "currency",
#     "effective_date",
#     "created_at"
#   ],

#   "fields": [
#     {
#       "fieldname": "asset_type",
#       "fieldtype": "Select",
#       "label": "Asset Type",
#       "options": "cash\ngold\nsilver",
#       "reqd": 1
#     },
#     {
#       "fieldname": "provider",
#       "fieldtype": "Data",
#       "label": "Provider"
#     },
#     {
#       "fieldname": "value",
#       "fieldtype": "Float",
#       "label": "Value",
#       "reqd": 1
#     },
#     {
#       "fieldname": "currency",
#       "fieldtype": "Link",
#       "label": "Currency",
#       "options": "Currency",
#       "reqd": 1
#     },
#     {
#       "fieldname": "effective_date",
#       "fieldtype": "Date",
#       "label": "Effective Date",
#       "reqd": 1
#     },
#     {
#       "fieldname": "created_at",
#       "fieldtype": "Datetime",
#       "label": "Created At",
#       "read_only": 1
#     }
#   ]
# }
