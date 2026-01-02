import frappe
import requests
import json
from frappe import _
from frappe.utils import flt, cstr

@frappe.whitelist()
def chat_with_bot(message=None, **kwargs):
    try:
        # 1. التحقق من المدخلات
        if not message:
            message = kwargs.get('message') or kwargs.get('chatInput')

        if not message:
            frappe.throw(_("الرسالة مطلوبة"))

        user_message = cstr(message)
        user = frappe.session.user

        # 2. جلب الإعدادات
        settings = frappe.get_single("Zakat Bot Settings")
        
        if not settings.enabled:
            return {"error": "عذراً، البوت متوقف حالياً للصيانة."}

        n8n_url = settings.n8n_webhook_url
        if not n8n_url:
            frappe.throw(_("الرجاء إعداد رابط Webhook في إعدادات البوت أولاً"))

        # 3. جلب سعر الذهب
        gold_price, currency = get_latest_price('gold')
        
        if not gold_price:
            gold_price = settings.default_gold_price or 40000.0
            currency = "YER"

        # 4. بناء سياق الرسالة (Context Injection)
        context_prompt = f"""
        [بيانات النظام الحية]
        - سعر جرام الذهب الحالي: {gold_price} {currency}.
        - استخدم هذا السعر لحساب النصاب والزكاة بدقة.
        ----------------
        سؤال المستخدم:
        {user_message}
        """

        # 5. تجهيز البيانات لـ n8n
        payload = {
            "chatInput": context_prompt,
            "raw_message": user_message,
            "user": user,
            "metadata": {
                "currency": currency,
                "gold_price": gold_price
            }
        }

        # 6. الإرسال إلى n8n مع زيادة وقت الانتظار قليلاً للذكاء الاصطناعي
        response = requests.post(n8n_url, json=payload, timeout=60)
        
        if response.status_code != 200:
            # 👇 أضف هذين السطرين لترى السبب في الكونسول
            print("🔴 ERROR TRACEBACK:")
            traceback.print_exc()
            frappe.log_error("Zakat Bot Error", f"Status: {response.status_code}\nResponse: {response.text}")
            return {"error": "حدث خطأ في الاتصال بالخادم الذكي."}

        # 7. استخراج الرد بمرونة فائقة لمعالجة الـ List و Dict
        bot_reply = ""
        try:
            response_data = response.json()
            
            # معالجة إذا كان الرد مصفوفة (الخطأ الذي ظهر لك سابقاً)
            if isinstance(response_data, list) and len(response_data) > 0:
                response_data = response_data[0]
            
            # محاولة استخراج النص من عدة مفاتيح محتملة
            if isinstance(response_data, dict):
                bot_reply = response_data.get("output") or \
                            response_data.get("text") or \
                            response_data.get("message") or \
                            response_data.get("response")
            
            # إذا لم نجد المفاتيح، نحول كامل الرد إلى نص
            if not bot_reply:
                bot_reply = json.dumps(response_data, ensure_ascii=False)
                
        except (json.JSONDecodeError, ValueError):
            # إذا لم يكن الرد JSON أصلاً، نأخذ النص الخام
            bot_reply = response.text

        # 8. حفظ السجل في النظام
        create_chat_log(user, user_message, bot_reply)

        # 9. إرجاع الرد للواجهة
        return {
            "reply": bot_reply,
            "meta": {
                "used_gold_price": gold_price,
                "currency": currency
            }
        }

    except Exception as e:
        frappe.log_error("Zakat Chat Exception", frappe.get_traceback())
        return {"error": f"حدث خطأ غير متوقع: {str(e)}"}

def get_latest_price(asset_type):
    """ جلب السعر من DocType: Price Source """
    if not frappe.db.exists("DocType", "Price Source"):
        return None, None

    price_data = frappe.db.get_value(
        "Price Source",
        filters={"asset_type": asset_type},
        fieldname=["value", "currency"],
        order_by="effective_date desc, creation desc"
    )

    if price_data:
        return flt(price_data[0]), price_data[1]
    
    return None, None

def create_chat_log(user, message, reply):
    """ حفظ السجل في قاعدة البيانات """
    try:
        doc = frappe.get_doc({
            "doctype": "ChatbotLog",
            "user": user,
            "user_message": message,
            "bot_response": reply
        })
        doc.insert(ignore_permissions=True)
    except Exception:
        frappe.log_error("Chat Log Error", "Failed to save chat log")