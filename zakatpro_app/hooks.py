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

# doc_events = {
#     "Zakat Type": {
#         "before_save": "zakatpro_app.guard.nisab_guard.prevent_manual_change"
#     },
#     "Price Source": {
#         "on_update": "zakatpro_app.guard.nisab_guard.log_price_change"
#     }
# }

doc_events = {
    "Zakat Type": {
        "before_save": "zakatpro_app.guard.nisab_guard.prevent_manual_change"
    },
    "Price Source": {
        "before_save": "zakatpro_app.guard.nisab_guard.log_price_change"
    }
}



fixtures = [
    "Zakat Type",
    "Price Source",
    "ChatbotSettings"
]



# # عند تسجيل الدخول، اذهب إلى هذه الدالة
# on_login = "zakatpro_app.auth_admin.redirect_after_login"

# # Include layout assets on all website pages and inject sidebar via JS
# web_include_css = "/assets/zakatpro_app/css/layout.css"
# web_include_js = "/assets/zakatpro_app/js/web_sidebar_inject.js"

# عند تسجيل الدخول
on_login = "zakatpro_app.auth_admin.redirect_after_login"

# # Include assets (نتركها)
# web_include_css = "/assets/zakatpro_app/css/layout.css"
# web_include_js = "/assets/zakatpro_app/js/web_sidebar_inject.js"





# اخفاء خيارات الملف الشخصي عن الادمن
app_include_js = "/assets/zakatpro_app/js/cleanup_navbar.js"
# ----------------------------------------------------------


app_include_css = "/assets/zakatpro_app/css/zakat_theme.css"