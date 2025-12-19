# Copyright (c) 2025, mohammed alhomri and contributors
# For license information, please see license.txt

# import frappe

# payment_allocation.py
from frappe.model.document import Document
import frappe

class PaymentAllocation(Document):
    def validate(self):
        has_cart = bool(self.cart_item)
        has_zakat = bool(self.zakat_record)
        if (not has_cart and not has_zakat) or (has_cart and has_zakat):
            frappe.throw("Allocation must reference exactly one target: cart_item XOR zakat_record.")
        if self.amount_applied <= 0:
            frappe.throw("amount_applied must be > 0")



