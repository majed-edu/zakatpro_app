# file: zakatpro_app/zakatpro_app/doctype/cart/cart.py
import frappe
from frappe.model.document import Document

class Cart(Document):
    """
    Cart parent document.
    - compute_totals() يحسب total_amount من sum(items.amount)
    - ويحدّث outstanding_amount لكل صف child كـ max(amount - amount_paid, 0)
    - يتم استدعاؤه في validate (قبل الحفظ).
    """

    def validate(self):
        # يمكنك هنا إضافة تحقق أمني إضافي إن لزم (مثلاً تحقق صلاحيات)
        self.compute_totals()

    def compute_totals(self):
        """Compute total for cart and outstanding for each child row (Cart Item)."""
        total = 0.0

        # defensive: if no items set total 0
        if not getattr(self, "items", None):
            self.total_amount = 0.0
            return

        for row in self.items:
            # ensure numeric: handle None / strings gracefully
            try:
                amount = float(row.amount or 0)
            except Exception:
                # لو أردت تسجيل الخطأ:
                frappe.log_error(f"Invalid amount for cart item {getattr(row,'name',None)} in cart {getattr(self,'name',None)}")
                amount = 0.0

            try:
                paid = float(row.amount_paid or 0)
            except Exception:
                frappe.log_error(f"Invalid amount_paid for cart item {getattr(row,'name',None)} in cart {getattr(self,'name',None)}")
                paid = 0.0

            # compute outstanding (never negative)
            outstanding = max(0.0, amount - paid)
            # assign back to child row (will be saved with parent)
            row.outstanding_amount = outstanding

            # accumulate total (sum of amounts)
            total += amount

        # round or format if you want specific precision, e.g. 2 decimals:
        # total = round(total, 2)
        self.total_amount = total
