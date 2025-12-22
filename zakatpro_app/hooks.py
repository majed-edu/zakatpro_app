app_name = "zakatpro_app"
app_title = "Zakat Pro"
app_publisher = "mohammed alhomri"
app_description = "my project and friends"
app_email = "mohammed@gmail.com"
app_license = "mit"

# ----------------------------------------------------------
# DOCTYPE MODULE OVERRIDES
# ----------------------------------------------------------
'''
ملف hooks.py هو الذي:
يعرف التطبيق.
يربط الجداول بملفات الكود.
يفعل نظام الحماية (Guard).
يضمن انتقال الإعدادات المهمة بين الأجهزة.
'''

override_doctype_module = {
    "Zakat Record": "zakatpro_app.zakat_pro",
    "Cart": "zakatpro_app.zakat_pro",
    "Cart Item": "zakatpro_app.zakat_pro",
    "Payment": "zakatpro_app.zakat_pro",
    "Payment Allocation": "zakatpro_app.zakat_pro",
    "Payment Transaction": "zakatpro_app.zakat_pro",
    "Receipt": "zakatpro_app.zakat_pro",
    "UserProfile": "zakatpro_app.zakat_pro",
    "Zakat Type": "zakatpro_app.zakat_pro",
    "Price Source": "zakatpro_app.zakat_pro",
    "ChatbotLog": "zakatpro_app.zakat_pro",
    "ZakatNisabHistory": "zakatpro_app.zakat_pro",
    "AdminNotification": "zakatpro_app.zakat_pro"
}
doc_events = {
    "Zakat Type": {
        "before_save": "zakatpro_app.guard.nisab_guard.prevent_manual_change"
    }
}
fixtures = [
    "Zakat Type",
    "Price Source",
    "ChatbotSettings"
]


# new 
# app_include_js = "/assets/zakatpro_app/js/redirect.js"
# app_include_css = [
#     "/assets/zakatpro_app/css/hide_welcome_workspace.css"
# ]
# app_include_js = "/assets/zakatpro_app/js/hide_welcome.js"
# # app_include_js = "/assets/zakatpro_app/js/force_redirect.js"
# app_include_js = [
#     "/assets/zakatpro_app/js/force_redirect.js"
# ]


# توجيه الصفحة الرئيسية حسب الدور
# role_home_page = {
#     "Zakat Admin": "/app/page3",   # 👈 أضفنا /app/ قبل اسم الصفحة
#     "System Manager": "/app/home"
# }


# role_home_page = {
#     "Zakat Admin": "/dashboard"
# }

# تشغيل دالة التوجيه عند بدء الجلسة
# on_session_creation = "zakatpro_app.redirect.on_login"


# app_include_js = "/assets/zakatpro_app/js/bouncer.js"

redirect_after_login = "zakatpro_app.auth_admin.redirect_after_login"
app_include_js = ["assets/zakatpro_app/js/custom_desk.js"]