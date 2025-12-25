# import frappe
# import json
# from frappe.model.document import Document
# from frappe.utils import now_date

# class ZakatType(Document):
#     def validate(self):
#         # 1. توليد الكود تلقائياً إذا كان فارغاً
#         if self.asset_type and not self.code:
#             self.code = self.asset_type.upper() # honey -> HONEY

#         # 2. تطبيق القوانين الصارمة
#         self.apply_hardcoded_rules()

#     def on_update(self):
#         # إنشاء السعر
#         self.create_price_source_if_provided()

#     def apply_hardcoded_rules(self):
#         if not self.asset_type:
#             return

#         # القوانين الثابتة
#         rules = {
#             'gold':   {'mode': 'weight_based', 'unit': 'Gram', 'label': 'الوزن (جرام)', 'field': 'weight', 'type': 'Float'},
#             'silver': {'mode': 'weight_based', 'unit': 'Gram', 'label': 'الوزن (جرام)', 'field': 'weight', 'type': 'Float'},
#             'honey':  {'mode': 'weight_based', 'unit': 'Kg',   'label': 'الوزن (كيلو)', 'field': 'weight', 'type': 'Float'},
#             'crops':  {'mode': 'weight_based', 'unit': 'Kg',   'label': 'الوزن (كيلو)', 'field': 'weight', 'type': 'Float'},
#             'fitr':   {'mode': 'count_based',  'unit': 'Person', 'label': 'عدد الأفراد', 'field': 'count',  'type': 'Int'},
#             'cash':   {'mode': 'fixed_rate',   'unit': 'Currency', 'label': 'المبلغ المالي', 'field': 'amount', 'type': 'Float'},
#             'trade':  {'mode': 'fixed_rate',   'unit': 'Currency', 'label': 'قيمة البضاعة', 'field': 'amount', 'type': 'Float'},
#             'stock':  {'mode': 'fixed_rate',   'unit': 'Currency', 'label': 'قيمة الأسهم',  'field': 'amount', 'type': 'Float'},
#         }

#         rule = rules.get(self.asset_type.lower())

#         if rule:
#             self.calculation_mode = rule['mode']
#             self.unit = rule['unit']
            
#             # JSON (نتركه للحفظ فقط ولا يهمنا عرضه)
#             schema_data = [{
#                 "name": rule['field'],
#                 "label": rule['label'],
#                 "type": rule['type'],
#                 "reqd": 1
#             }]
#             self.input_schema = json.dumps(schema_data, ensure_ascii=False)

#     def create_price_source_if_provided(self):
#         if hasattr(self, 'initial_price') and self.initial_price and self.initial_price > 0:
#             frappe.get_doc({
#                 "doctype": "Price Source",
#                 "asset_type": self.asset_type,
#                 "value": self.initial_price,
#                 "currency": frappe.db.get_default("currency") or "YER",
#                 "provider": f"Setup: {self.title}",
#                 "effective_date": now_date()
#             }).insert(ignore_permissions=True)
            
#             frappe.db.set_value(self.doctype, self.name, "initial_price", 0)


# import frappe
# import json
# from frappe.model.document import Document
# from frappe.utils import now_date

# class ZakatType(Document):
#     def validate(self):
#         print("\n\n🔥 STARTING VALIDATE FUNCTION... 🔥") # رسالة ستظهر في التيرمينال
        
#         # 1. توليد الكود
#         if self.asset_type and not self.code:
#             self.code = self.asset_type.upper()
#             print(f"👉 Generated Code: {self.code}")

#         # 2. تطبيق القوانين
#         self.apply_hardcoded_rules()
#         print("✅ Rules Applied Successfully!")

#     def on_update(self):
#         self.create_price_source_if_provided()

#     def apply_hardcoded_rules(self):
#         if not self.asset_type:
#             return

#         print(f"👉 Asset Type Selected: {self.asset_type}") 

#         rules = {
#             'gold':   {'mode': 'weight_based', 'unit': 'Gram', 'label': 'الوزن (جرام)', 'field': 'weight', 'type': 'Float'},
#             'silver': {'mode': 'weight_based', 'unit': 'Gram', 'label': 'الوزن (جرام)', 'field': 'weight', 'type': 'Float'},
#             'honey':  {'mode': 'weight_based', 'unit': 'Kg',   'label': 'الوزن (كيلو)', 'field': 'weight', 'type': 'Float'},
#             'crops':  {'mode': 'weight_based', 'unit': 'Kg',   'label': 'الوزن (كيلو)', 'field': 'weight', 'type': 'Float'},
#             'fitr':   {'mode': 'count_based',  'unit': 'Person', 'label': 'عدد الأفراد', 'field': 'count',  'type': 'Int'},
#             'cash':   {'mode': 'fixed_rate',   'unit': 'Currency', 'label': 'المبلغ المالي', 'field': 'amount', 'type': 'Float'},
#         }

#         rule = rules.get(self.asset_type.lower())

#         if rule:
#             self.calculation_mode = rule['mode']
#             self.unit = rule['unit']
            
#             schema_data = [{"name": rule['field'], "label": rule['label'], "type": rule['type'], "reqd": 1}]
#             self.input_schema = json.dumps(schema_data, ensure_ascii=False)
            
#             print(f"👉 Mode set to: {self.calculation_mode}")

#     def create_price_source_if_provided(self):
#         if hasattr(self, 'initial_price') and self.initial_price and self.initial_price > 0:
#             frappe.get_doc({
#                 "doctype": "Price Source",
#                 "asset_type": self.asset_type,
#                 "value": self.initial_price,
#                 "currency": frappe.db.get_default("currency") or "YER",
#                 "provider": f"Setup: {self.title}",
#                 "effective_date": now_date()
#             }).insert(ignore_permissions=True)
#             frappe.db.set_value(self.doctype, self.name, "initial_price", 0)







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