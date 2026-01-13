import frappe
from frappe.model.document import Document
from frappe.utils import flt

class PriceSource(Document):
    def after_save(self):
        """
        يعمل هذا الكود تلقائياً بعد حفظ السعر
        """
        self.update_bot_settings()

    def update_bot_settings(self):
        # تنفيذ الكود فقط إذا كان الأصل هو الذهب
        if self.asset_type == 'gold':
            
            # جلب أحدث سعر للذهب بناء على التاريخ (لتفادي الأخطاء إذا قمت بتعديل سجل قديم)
            latest_price_data = frappe.db.get_value(
                "Price Source", 
                {"asset_type": "gold"}, 
                "value", 
                order_by="effective_date desc, creation desc"
            )
            
            if latest_price_data:
                latest_price = flt(latest_price_data)
                
                # جلب إعدادات البوت
                settings = frappe.get_single("Zakat Bot Settings")
                
                # مقارنة السعر لتجنب الحفظ المتكرر بلا داع
                if flt(settings.default_gold_price) != latest_price:
                    settings.default_gold_price = latest_price
                    settings.save(ignore_permissions=True)
                    frappe.msgprint(f"✅ تم تحديث إعدادات البوت إلى السعر الجديد: {latest_price}")