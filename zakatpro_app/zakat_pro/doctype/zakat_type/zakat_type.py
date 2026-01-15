# # # # Copyright (c) 2025, mohammed alhomri and contributors
# # # # For license information, please see license.txt

# # # # import frappe
# # # from frappe.model.document import Document


# # # class ZakatType(Document):
# # # 	pass



# import frappe
# from frappe.model.document import Document
# from frappe.utils import now

# class ZakatType(Document):
#     def before_save(self):
#         # 1. التحقق من أن السجل موجود مسبقاً (وليس إنشاء جديد)
#         if not self.is_new():
#             # 2. جلب القيمة القديمة من قاعدة البيانات
#             old_val = frappe.db.get_value("Zakat Type", self.name, "threshold")
            
#             # 3. إذا تغيرت القيمة، سجل في التاريخ
#             if old_val is not None and float(old_val) != float(self.threshold or 0):
#                 self.create_history_log(old_val, self.threshold)

#     def create_history_log(self, old_v, new_v):
#         # إنشاء سجل في DocType التاريخ
#         frappe.get_doc({
#             "doctype": "ZakatNisabHistory",
#             "zakat_type": self.name,
#             "old_value": float(old_v),
#             "new_value": float(new_v),
#             "changed_by": frappe.session.user or "Administrator",
#             "changed_at": now()
#         }).insert(ignore_permissions=True)




import frappe
from frappe.model.document import Document

class ZakatType(Document):
    def before_insert(self):
        # توليد Code تلقائيًا إذا فاضي (ZT-00001...)
        if not (self.code or "").strip():
            self.code = frappe.model.naming.make_autoname("ZT-.#####").upper()

    def validate(self):
        if self.code:
            self.code = self.code.strip().upper()
        if self.asset_type:
            self.asset_type = self.asset_type.strip().lower()




