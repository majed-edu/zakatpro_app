# import frappe
# import requests
# import json
# from frappe import _
# from frappe.utils import flt, cstr

# @frappe.whitelist()
# def chat_with_bot(message=None, **kwargs):
#     try:
#         # 1. التحقق من المدخلات
#         if not message:
#             message = kwargs.get('message') or kwargs.get('chatInput')

#         if not message:
#             frappe.throw(_("الرسالة مطلوبة"))

#         user_message = cstr(message)
#         user = frappe.session.user

#         # 2. جلب الإعدادات
#         settings = frappe.get_single("Zakat Bot Settings")
        
#         if not settings.enabled:
#             return {"error": "عذراً، البوت متوقف حالياً للصيانة."}

#         n8n_url = settings.n8n_webhook_url
#         if not n8n_url:
#             frappe.throw(_("الرجاء إعداد رابط Webhook في إعدادات البوت أولاً"))

#         # 3. جلب سعر الذهب
#         gold_price, currency = get_latest_price('gold')
        
#         if not gold_price:
#             gold_price = settings.default_gold_price or 40000.0
#             currency = "YER"

#         # 4. بناء سياق الرسالة (Context Injection)
#         context_prompt = f"""
#         [بيانات النظام الحية]
#         - سعر جرام الذهب الحالي: {gold_price} {currency}.
#         - استخدم هذا السعر لحساب النصاب والزكاة بدقة.
#         ----------------
#         سؤال المستخدم:
#         {user_message}
#         """

#         # 5. تجهيز البيانات لـ n8n
#         payload = {
#             "chatInput": context_prompt,
#             "raw_message": user_message,
#             "user": user,
#             "metadata": {
#                 "currency": currency,
#                 "gold_price": gold_price
#             }
#         }

#         # 6. الإرسال إلى n8n مع زيادة وقت الانتظار قليلاً للذكاء الاصطناعي
#         response = requests.post(n8n_url, json=payload, timeout=60)
        
#         if response.status_code != 200:
#             # 👇 أضف هذين السطرين لترى السبب في الكونسول
#             print("🔴 ERROR TRACEBACK:")
#             traceback.print_exc()
#             frappe.log_error("Zakat Bot Error", f"Status: {response.status_code}\nResponse: {response.text}")
#             return {"error": "حدث خطأ في الاتصال بالخادم الذكي."}

#         # 7. استخراج الرد بمرونة فائقة لمعالجة الـ List و Dict
#         bot_reply = ""
#         try:
#             response_data = response.json()
            
#             # معالجة إذا كان الرد مصفوفة (الخطأ الذي ظهر لك سابقاً)
#             if isinstance(response_data, list) and len(response_data) > 0:
#                 response_data = response_data[0]
            
#             # محاولة استخراج النص من عدة مفاتيح محتملة
#             if isinstance(response_data, dict):
#                 bot_reply = response_data.get("output") or \
#                             response_data.get("text") or \
#                             response_data.get("message") or \
#                             response_data.get("response")
            
#             # إذا لم نجد المفاتيح، نحول كامل الرد إلى نص
#             if not bot_reply:
#                 bot_reply = json.dumps(response_data, ensure_ascii=False)
                
#         except (json.JSONDecodeError, ValueError):
#             # إذا لم يكن الرد JSON أصلاً، نأخذ النص الخام
#             bot_reply = response.text

#         # 8. حفظ السجل في النظام
#         create_chat_log(user, user_message, bot_reply)

#         # 9. إرجاع الرد للواجهة
#         return {
#             "reply": bot_reply,
#             "meta": {
#                 "used_gold_price": gold_price,
#                 "currency": currency
#             }
#         }

#     except Exception as e:
#         frappe.log_error("Zakat Chat Exception", frappe.get_traceback())
#         return {"error": f"حدث خطأ غير متوقع: {str(e)}"}

# def get_latest_price(asset_type):
#     """ جلب السعر من DocType: Price Source """
#     if not frappe.db.exists("DocType", "Price Source"):
#         return None, None

#     price_data = frappe.db.get_value(
#         "Price Source",
#         filters={"asset_type": asset_type},
#         fieldname=["value", "currency"],
#         order_by="effective_date desc, creation desc"
#     )

#     if price_data:
#         return flt(price_data[0]), price_data[1]
    
#     return None, None

# def create_chat_log(user, message, reply):
#     """ حفظ السجل في قاعدة البيانات """
#     try:
#         doc = frappe.get_doc({
#             "doctype": "ChatbotLog",
#             "user": user,
#             "user_message": message,
#             "bot_response": reply
#         })
#         doc.insert(ignore_permissions=True)
#     except Exception:
#         frappe.log_error("Chat Log Error", "Failed to save chat log")

import frappe
import requests
import json
import traceback # مهم لتتبع الأخطاء
from frappe import _
from frappe.utils import flt, cstr

@frappe.whitelist(allow_guest=True)
def chat_with_bot(message=None, **kwargs):
    try:
        # ---------------------------------------------------------
        # 1. التحقق من المدخلات
        # ---------------------------------------------------------
        if not message:
            message = kwargs.get('message') or kwargs.get('chatInput')

        if not message:
            frappe.throw(_("الرسالة مطلوبة"))

        user_message = cstr(message)
        user = frappe.session.user

        # ---------------------------------------------------------
        # 2. جلب الإعدادات
        # ---------------------------------------------------------
        settings = frappe.get_single("Zakat Bot Settings")
        
        if not settings.enabled:
            return {"reply": "عذراً، البوت متوقف حالياً للصيانة.", "meta": {}}

        n8n_url = settings.n8n_webhook_url
        if not n8n_url:
            frappe.throw(_("الرجاء إعداد رابط Webhook في إعدادات البوت أولاً"))

        # ---------------------------------------------------------
        # 3. جلب سعر الذهب (بطريقة موثوقة)
        # ---------------------------------------------------------
        gold_price, currency = get_latest_price('gold')
        
        # fallback: إذا لم يوجد أي سجل في النظام، نستخدم الافتراضي من الإعدادات
        if not gold_price:
            gold_price = flt(settings.default_gold_price) or 40000.0
            currency = currency or "YER" # العملة الافتراضية إذا لم تحدد

        # ---------------------------------------------------------
        # 4. بناء السياق (System Prompt Context)
        # ---------------------------------------------------------
        # ملاحظة: نرسل السعر في الـ prompt وأيضاً في الـ metadata
        context_prompt = f"""
        [معلومات النظام المحدثة]
        - سعر جرام الذهب الحالي المعتمد: {gold_price} {currency}.
        - يجب استخدام هذا السعر حصراً لأي عمليات حسابية في هذه المحادثة.
        ----------------
        رسالة المستخدم:
        {user_message}
        """

        # ---------------------------------------------------------
        # 5. تجهيز البيانات لـ n8n
        # ---------------------------------------------------------
        payload = {
            "chatInput": context_prompt, # النص الذي سيقرأه الذكاء الاصطناعي
            "raw_message": user_message, # الرسالة الأصلية (لأغراض السجل)
            "user": user,
            "metadata": {
                "currency": currency,
                "gold_price": gold_price, # إرسال السعر كرقم صريح
                "asset": "gold"
            }
        }

        # ---------------------------------------------------------
        # 6. الاتصال بـ n8n
        # ---------------------------------------------------------
        try:
            response = requests.post(n8n_url, json=payload, timeout=60)
        except requests.exceptions.Timeout:
            return {"error": "تأخر الخادم الذكي في الرد، الرجاء المحاولة مرة أخرى."}
        except requests.exceptions.ConnectionError:
            return {"error": "فشل الاتصال بخادم الذكاء الاصطناعي."}

        if response.status_code != 200:
            frappe.log_error("Zakat Bot API Error", f"Status: {response.status_code}\nContent: {response.text}")
            return {"error": "حدث خطأ أثناء معالجة الطلب في الخادم الذكي."}

        # ---------------------------------------------------------
        # 7. استخراج الرد (Parsing Logic)
        # ---------------------------------------------------------
        bot_reply = ""
        try:
            response_data = response.json()
            
            # تطبيع البيانات: التعامل مع List أو Dict
            if isinstance(response_data, list):
                if response_data:
                    response_data = response_data[0]
                else:
                    response_data = {}

            if isinstance(response_data, dict):
                # نحاول العثور على الرد في الحقول الشائعة
                bot_reply = response_data.get("output") or \
                            response_data.get("text") or \
                            response_data.get("message") or \
                            response_data.get("response") or \
                            json.dumps(response_data, ensure_ascii=False) # fallback
            else:
                bot_reply = str(response_data)

        except json.JSONDecodeError:
            bot_reply = response.text

        # تنظيف الرد من علامات التنصيص الزائدة إن وجدت
        if isinstance(bot_reply, str):
            bot_reply = bot_reply.strip()

        # ---------------------------------------------------------
        # 8. حفظ السجل وإنهاء العملية
        # ---------------------------------------------------------
        create_chat_log(user, user_message, bot_reply)

        return {
            "reply": bot_reply,
            "meta": {
                "used_gold_price": gold_price,
                "currency": currency
            }
        }

    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Zakat Chat Bot Fatal Error")
        return {"error": "حدث خطأ غير متوقع في النظام."}

# ---------------------------------------------------------
# الدالة المطورة لجلب السعر (الحل الجذري للمشكلة)
# ---------------------------------------------------------
def get_latest_price(asset_type):
    """ 
    جلب آخر سعر مسجل للأصل مع تجاهل الصلاحيات 
    لضمان عمل البوت مع جميع المستخدمين 
    """
    if not frappe.db.exists("DocType", "Price Source"):
        return None, None

    # نستخدم get_all بدلاً من get_value للتحكم الأفضل في الترتيب وتجاهل الصلاحيات
    prices = frappe.get_all(
        "Price Source",
        filters={"asset_type": asset_type},
        fields=["value", "currency"],
        order_by="effective_date desc, creation desc", # الأحدث تاريخاً، ثم الأحدث إنشاءً
        limit=1,
        ignore_permissions=True # <--- هذا هو مفتاح الحل!
    )

    if prices:
        return flt(prices[0].value), prices[0].currency
    
    return None, None

def create_chat_log(user, message, reply):
    """ حفظ السجل في قاعدة البيانات بدون توقف عند الخطأ """
    try:
        # تقصير النصوص الطويلة جداً لتجنب أخطاء قاعدة البيانات
        safe_msg = message[:1000] if message else ""
        safe_reply = reply[:4000] if reply else ""
        
        doc = frappe.get_doc({
            "doctype": "ChatbotLog",
            "user": user,
            "user_message": safe_msg,
            "bot_response": safe_reply
        })
        doc.insert(ignore_permissions=True)
    except Exception:
        # نسجل الخطأ بصمت في اللوج ولا نوقف تجربة المستخدم
        frappe.log_error("Chat Log Save Failed", frappe.get_traceback())