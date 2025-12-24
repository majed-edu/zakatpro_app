import requests
import json

# ==========================================
# ⚙️ إعدادات الاتصال (بياناتك الحقيقية)
# ==========================================
SITE_URL = "http://172.18.104.121:8000"  # رابط السيرفر المحلي
API_KEY = "d81020ef1efc256"
API_SECRET = "3b76ab312e6d977"

# تجهيز الهوية (Header)
headers = {
    "Authorization": f"token {API_KEY}:{API_SECRET}",
    "Content-Type": "application/json",
    "Accept": "application/json"
}

# ==========================================
# 🛠️ دالة الاختبار الموحدة
# ==========================================
def run_test(name, endpoint, payload=None):
    print(f"\n📡 --- اختبار: {name} ---")
    url = f"{SITE_URL}/api/method/{endpoint}"
    
    try:
        if payload:
            response = requests.post(url, headers=headers, json=payload)
        else:
            response = requests.get(url, headers=headers)
            
        if response.status_code == 200:
            data = response.json()
            print("✅ نجح الاتصال (Status 200)")
            
            # عرض النتائج بشكل مقروء
            if "message" in data:
                msg = data["message"]
                if "zakat_amount" in msg:
                    print(f"💰 المبلغ المحسوب: {msg.get('zakat_amount'):,.2f} {msg.get('currency')}")
                    print(f"⚖️ هل بلغ النصاب؟ {msg.get('is_nisab_met')}")
                elif "types" in msg:
                    print(f"📋 تم جلب {len(msg['types'])} أنواع زكاة.")
                    print(f"   - الأول: {msg['types'][0].get('title')} (Threshold: {msg['types'][0].get('threshold')})")
            else:
                print("⚠️ الرد:", data)
        else:
            print(f"❌ فشل الطلب (Status {response.status_code})")
            print("السبب:", response.text)
            
    except Exception as e:
        print(f"🚫 خطأ في الاتصال: {e}")
        print("تأكد أن 'bench start' يعمل في تيرمينال آخر!")

# ==========================================
# 🔥 تشغيل السيناريوهات
# ==========================================

# 1. اختبار جلب الأنواع (GET Request)
run_test("جلب القائمة", "zakatpro_app.api.types.zakat_types_list")

# 2. اختبار الذهب (POST Request)
run_test("حساب الذهب (100 جرام)", "zakatpro_app.api.zakat.calculate", {
    "type": "GOLD",
    "payload": {"weight": 100}
})

# 3. اختبار الفطر (POST Request)
run_test("حساب الفطر (5 أشخاص)", "zakatpro_app.api.zakat.calculate", {
    "type": "FITR",
    "payload": {"count": 5}
})
