
import frappe
from frappe import _
from frappe.utils import flt, today, now
from typing import Dict, Any

@frappe.whitelist()
def get_zakat_metrics(**kwargs: Any) -> Dict[str, Any]:
    """
    API Endpoint لجلب أسعار الزكاة + القواعد الشرعية (النسب).
    """
    try:
        target_currency = kwargs.get("currency", "YER")

        # 1. جلب الأسعار كما سبق
        prices_data = frappe.get_all(
            "Price Source",
            fields=["asset_type", "value", "currency", "effective_date"],
            filters={
                "effective_date": ["<=", today()],
                "currency": target_currency
            },
            order_by="effective_date desc, creation desc"
        )

        latest_prices = {}
        processed_assets = set()

        for row in prices_data:
            asset = row.get("asset_type")
            if asset not in processed_assets:
                latest_prices[asset] = {
                    "unit_price": flt(row.get("value")),
                    "currency": row.get("currency"),
                    "last_updated": row.get("effective_date")
                }
                processed_assets.add(asset)

        # 2. حساب النصاب
        gold_price = latest_prices.get("gold", {}).get("unit_price", 0.0)
        silver_price = latest_prices.get("silver", {}).get("unit_price", 0.0)
        gold_nisab = gold_price * 85.0
        silver_nisab = silver_price * 595.0
        
        if gold_nisab > 0 and silver_nisab > 0:
            cash_nisab = min(gold_nisab, silver_nisab)
        else:
            cash_nisab = max(gold_nisab, silver_nisab)

        # 3. (الإضافة الجديدة) تعريف القواعد الشرعية الثابتة
        # نرسل هذا للمساعد الذكي ليعرف كيف يجاوب على "كم نسبة الزكاة؟"
        zakat_rules = {
            "gold": {"percentage": 2.5, "desc": "ربع العشر (2.5%)"},
            "silver": {"percentage": 2.5, "desc": "ربع العشر (2.5%)"},
            "cash": {"percentage": 2.5, "desc": "ربع العشر (2.5%)"},
            "trade": {"percentage": 2.5, "desc": "ربع العشر (2.5%)"},
            "stock": {"percentage": 2.5, "desc": "ربع العشر (2.5%) من القيمة السوقية أو زكاة الموجودات"},
            "fitr": {"desc": "صاع من قوت البلد (أو قيمته نقداً كما هو موضح في السعر)"}
        }

        return {
            "status": "success",
            "request_meta": {
                "currency": target_currency,
                "timestamp": now()
            },
            "nisab_thresholds": {
                "gold_85g_value": gold_nisab,
                "silver_595g_value": silver_nisab,
                "cash_zakat_threshold": cash_nisab,
            },
            "asset_prices": latest_prices,
            "zakat_rules": zakat_rules  # <--- هذا هو المفتاح الجديد
        }

    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Zakat Pricing API Error")
        frappe.throw(_("Error fetching zakat data: {0}").format(str(e)))


import frappe
from frappe.utils import now
from .utils import resp_error, resp_success
from .auth_utils import require_api_key

# ------------------------------------------------------------------
# 1️⃣ READ: Get Latest Price (Optimized Sorting)
# ------------------------------------------------------------------
@frappe.whitelist()
@require_api_key
def price_source_latest(asset_type="gold", **kwargs):
    """
    Get the latest price based on Effective Date first, then Creation time.
    This ensures that backdated entries are handled correctly.
    """
    try:
        # 1. تنظيف المدخلات (Input Sanitization)
        asset_type = (asset_type or "gold").strip()

        # 2. الاستعلام من قاعدة البيانات مع الترتيب الدقيق
        # الترتيب: effective_date desc (الأحدث تاريخاً) -> ثم creation desc (الأحدث إدخالاً في نفس اليوم)
        records = frappe.get_all(
            "Price Source",
            filters={"asset_type": asset_type},
            fields=["value", "currency", "provider", "effective_date", "creation"],
            order_by="effective_date desc, creation desc", # 🔥 هنا التعديل الجوهري
            limit_page_length=1
        )

        # 3. التحقق من وجود بيانات
        if not records:
            return resp_error(f"No price source found for asset: {asset_type}", 404)

        latest_record = records[0]

        # 4. تحويل القيمة الرقمية بأمان
        try:
            price_value = float(latest_record.get("value") or 0)
        except (TypeError, ValueError):
            price_value = 0.0

        # 5. إرجاع النتيجة
        return resp_success({
            "asset_type": asset_type,
            "price": price_value,
            "currency": latest_record.get("currency"),
            "provider": latest_record.get("provider"),
            "effective_date": latest_record.get("effective_date"),
            "system_created_at": latest_record.get("creation") # مفيد للتدقيق
        }, "Latest price retrieved successfully")

    except Exception:
        # تسجيل الخطأ في السجلات للعودة إليه لاحقاً
        frappe.log_error(frappe.get_traceback(), "Zakat Price Source Error")
        return resp_error("Internal server error while fetching price", 500)
# ------------------------------------------------------------------
# 2️⃣ WRITE: Update Price (للأدمن والاختبار - تحديث السعر)
# ------------------------------------------------------------------
@frappe.whitelist()
@require_api_key
def update_price(asset_type, value, currency="YER", provider="Manual Update", **kwargs):
    """
    API to update asset price.
    Creates a new record for history tracking instead of overwriting.
    """
    try:
        if not asset_type:
            return resp_error("asset_type is required", 422)

        try:
            val = float(value)
        except (TypeError, ValueError):
            return resp_error("Value must be a valid number", 422)

        if val <= 0:
            return resp_error("Value must be greater than 0", 422)

        # إنشاء مستند جديد (New Doc) لحفظ تاريخ الأسعار
        new_price = frappe.get_doc({
            "doctype": "Price Source",
            "asset_type": asset_type,
            "value": val,
            "currency": currency,
            "provider": provider,
            "effective_date": now()
        })
        
        # تجاهل الصلاحيات لأن المستخدم (أو الـ API) قد لا يملك صلاحية إنشاء مباشرة
        new_price.insert(ignore_permissions=True)
        frappe.db.commit()

        return resp_success({
            "asset_type": asset_type,
            "new_price": val,
            "currency": currency,
            "created_at": new_price.creation
        }, "Price updated successfully")

    except Exception:
        frappe.log_error(frappe.get_traceback(), "Update Price Error")
        return resp_error("Internal server error", 500)

# ------------------------------------------------------------------
# 3️⃣ SCHEDULED TASK: Fetch Daily Gold Price (مهمة مجدولة
# هذا الكود يتم تشغيله تلقائياً عبر Frappe Scheduler
@frappe.whitelist()
def fetch_daily_gold_price():
    """
    مهمة مجدولة تجلب سعر الذهب العالمي وتخزنه في النظام
    """
    try:
        # 1. إعداد الرابط (مثال لموقع مجاني، قد تحتاج لمفتاح API خاص بك)
        # هذا مثال، يجب عليك الاشتراك في موقع مثل 'goldapi.io' أو غيره
        api_key = "YOUR_API_KEY_HERE"
        symbol = "XAU" # رمز الذهب
        curr = "USD"
        
        # رابط افتراضي للتوضيح (يجب تغييره لمزود خدمة حقيقي)
        url = f"https://www.goldapi.io/api/{symbol}/{curr}"
        headers = {"x-access-token": api_key}
        
        # 2. الاتصال بالإنترنت
        # response = requests.get(url, headers=headers)
        # data = response.json()
        
        # --- (محاكاة للبيانات القادمة لغرض الشرح) ---
        # لنفترض أن السعر العالمي للأونصة اليوم هو 2000 دولار
        # الأونصة = 31.1035 جرام
        # سعر الجرام = 2000 / 31.1035 = 64.30 دولار
        simulated_price_per_gram_usd = 64.30 
        
        # 3. إذا كانت عملة النظام يمني، نحول السعر (أو نجلبه باليمني مباشرة إذا المصدر يدعم)
        exchange_rate = 530.0 # سعر صرف الدولار مقابل الريال (يجب جلبه من النظام أيضاً)
        price_in_yer = simulated_price_per_gram_usd * exchange_rate
        
        # 4. الحفظ باستخدام دالتك الرائعة
        # نستدعي دالتك الموجودة سابقاً لتسجيل السعر
        frappe.call('path.to.your.module.update_price', 
            asset_type='gold',
            value=price_in_yer,
            currency='YER',
            provider='Auto API (GoldAPI)'
        )
        
        return "Updated Successfully"

    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Gold Auto Update Failed")