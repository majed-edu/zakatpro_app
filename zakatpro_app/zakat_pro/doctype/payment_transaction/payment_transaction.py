# import frappe
# from frappe.model.document import Document


# class PaymentTransaction(Document):
#     """
#     Payment Transaction Controller
#     ------------------------------
#     قواعد صارمة:
#     - لا تعديل بعد Success
#     - لا حذف بعد Success
#     - المبلغ لا يُغيّر
#     - السجل يصبح غير قابل للمس بعد النجاح
#     """

#     # -------------------------------------------------
#     # Validation
#     # -------------------------------------------------
#     def validate(self):
#         self._validate_amount()
#         self._validate_status_lock()

#     # -------------------------------------------------
#     # Prevent update after Success
#     # -------------------------------------------------
#     def before_save(self):
#         if self.is_success_and_locked() and not self.is_new():
#             frappe.throw(
#                 "This Payment Transaction is SUCCESSFUL and cannot be modified.",
#                 frappe.PermissionError
#             )

#     # -------------------------------------------------
#     # Prevent delete after Success
#     # -------------------------------------------------
#     def on_trash(self):
#         if self.is_success_and_locked():
#             frappe.throw(
#                 "Successful Payment Transactions cannot be deleted.",
#                 frappe.PermissionError
#             )

#     # -------------------------------------------------
#     # Helpers
#     # -------------------------------------------------
#     def is_success_and_locked(self) -> bool:
#         """
#         يعتبر الدفع مقفلاً إذا كانت حالته Success
#         """
#         return (self.status or "").lower() == "success"

#     def _validate_amount(self):
#         """
#         تحقق من المبلغ
#         """
#         try:
#             self.amount = float(self.amount or 0)
#         except Exception:
#             frappe.throw("Invalid payment amount")

#         if self.amount <= 0:
#             frappe.throw("Payment amount must be greater than zero")

#     def _validate_status_lock(self):
#         """
#         منع أي تغيير في السجل بعد النجاح
#         """
#         if self.is_success_and_locked():
#             protected_fields = [
#                 "amount",
#                 "payment_method",
#                 "reference",
#                 "zakat_record",
#                 "user",
#             ]

#             for field in protected_fields:
#                 if self.has_value_changed(field):
#                     frappe.throw(
#                         f"Field '{field}' cannot be modified after payment success.",
#                         frappe.PermissionError
#                     )


import frappe
from frappe.model.document import Document
from frappe.utils import flt


class PaymentTransaction(Document):
    """
    Payment Transaction Controller
    ------------------------------
    الهدف: قفل حقول الحساسة بعد Success
    ✅ لكن لا تقفل أثناء الإنشاء (is_new)
    """

    def validate(self):
        self._validate_amount()
        self._validate_success_lock()

    def before_save(self):
        # منع تعديل السجل بعد Success (بعد إنشائه فقط)
        if self.is_success() and not self.is_new():
            frappe.throw(
                "This Payment Transaction is already SUCCESS and cannot be modified.",
                frappe.PermissionError
            )

    def on_trash(self):
        if self.is_success():
            frappe.throw(
                "Successful Payment Transactions cannot be deleted.",
                frappe.PermissionError
            )

    # ---------------- Helpers ----------------
    def is_success(self) -> bool:
        return (self.status or "").lower() == "success"

    def _validate_amount(self):
        self.amount = flt(self.amount or 0)
        if self.amount < 0:
            frappe.throw("amount cannot be negative", frappe.ValidationError)

    def _validate_success_lock(self):
        # ✅ لا تقفل أثناء إنشاء السجل
        if self.is_new():
            return

        if self.is_success():
            protected_fields = [
                "amount",
                "transaction_id",
                "payment",
                "zakat_record",
                "gateway",
            ]
            for f in protected_fields:
                if self.has_value_changed(f):
                    frappe.throw(
                        f"Field '{f}' cannot be modified after payment success.",
                        frappe.PermissionError
                    )




