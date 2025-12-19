import frappe
from frappe.model.document import Document


class ZakatRecord(Document):
    """
    Zakat Record Controller
    -----------------------
    قواعد صارمة:
    - لا يُسمح بالتعديل أو الحذف بعد الدفع (Paid)
    - لا يُسمح بقيم سالبة
    - المبالغ تُحسب تلقائياً
    - حماية شرعية وبيانية كاملة
    """

    # -------------------------------------------------
    # Validation (قبل الحفظ)
    # -------------------------------------------------
    def validate(self):
        self._validate_amounts()
        
        self._validate_paid_lock()

    # -------------------------------------------------
    # Prevent update after Paid
    # -------------------------------------------------
    def before_save(self):
        if self.is_paid_and_locked() and not self.is_new():
            frappe.throw(
                "This Zakat Record is already PAID and cannot be modified.",
                frappe.PermissionError
            )
        self._compute_outstanding()
    # -------------------------------------------------
    # Prevent delete after Paid
    # -------------------------------------------------
    def on_trash(self):
        if self.is_paid_and_locked():
            frappe.throw(
                "Paid Zakat Records cannot be deleted.",
                frappe.PermissionError
            )

    # -------------------------------------------------
    # Helpers
    # -------------------------------------------------
    def is_paid_and_locked(self) -> bool:
        """
        يعتبر السجل مقفلاً شرعياً إذا كانت حالته Paid
        """
        return (self.status or "").lower() == "paid"

    def _validate_amounts(self):
        """
        تحقق من صحة القيم المالية
        """
        self.zakat_amount = float(self.zakat_amount or 0)
        self.amount_paid = float(self.amount_paid or 0)

        if self.zakat_amount < 0:
            frappe.throw("zakat_amount cannot be negative")

        if self.amount_paid < 0:
            frappe.throw("amount_paid cannot be negative")

        if self.amount_paid > self.zakat_amount:
            frappe.throw(
                "amount_paid cannot exceed zakat_amount",
                frappe.ValidationError
            )

    def _compute_outstanding(self):
        """
        حساب المتبقي تلقائياً
        """
        self.outstanding_amount = round(
            self.zakat_amount - self.amount_paid,
            2
        )

        # تحديث الحالة بناءً على القيم (بدون تعقيد جزئي)
        if self.zakat_amount == 0:
            self.status = "Open"
        elif self.outstanding_amount == 0:
            self.status = "Paid"
        else:
            self.status = "Open"

    def _validate_paid_lock(self):
        """
        منع أي محاولة للتلاعب بسجل مدفوع
        """
        if self.is_paid_and_locked():
            # منع أي تغيير في المبلغ أو النوع أو النصاب
            protected_fields = [
                "zakat_amount",
                "nisab",
                "zakat_type",
                "user",
                "calculation_snapshot",
            ]

            for field in protected_fields:
                if self.has_value_changed(field):
                    frappe.throw(
                        f"Field '{field}' cannot be modified after payment.",
                        frappe.PermissionError
                    )
