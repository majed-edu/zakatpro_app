# -*- coding: utf-8 -*-
# Copyright (c) 2024, Zakat Pro and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import nowdate, get_url, cint

class GeneralNotification(Document):
    def validate(self):
        if self.title:
            self.title = self.title.strip()
        
        if not self.published_on:
            self.published_on = nowdate()

@frappe.whitelist(allow_guest=True)
def get_active_notifications(limit=20, start=0, **kwargs):
    """
    API لجلب الإشعارات النشطة.
    يستخدم **kwargs لاستقبال فلاتر إضافية (مثل type).
    """
    try:
        # 1. تحويل المدخلات الأساسية لأرقام بأمان
        limit = cint(limit)
        start = cint(start)
        user = frappe.session.user

        # 2. إعداد الفلاتر الأساسية
        filters = {
            "is_active": 1, 
            "published_on": ["<=", nowdate()]
        }

        # ---------------------------------------------------------
        # استخدام **kwargs: إضافة فلاتر ديناميكية إذا أرسلها المستخدم
        # ---------------------------------------------------------
        # مثال: إذا أرسل التطبيق ?type=Warning سيتم التصفية بناء عليه
        if kwargs.get("type"):
            filters["type"] = kwargs.get("type")
        
        # يمكنك إضافة المزيد من الفلاتر الآمنة هنا حسب الحاجة
        # if kwargs.get("some_other_field"): ...

        # 3. جلب البيانات من قاعدة البيانات
        notifications = frappe.get_all(
            "General Notification",
            fields=["name", "title", "type", "message", "image", "published_on", "creation"],
            filters=filters,
            order_by="published_on desc, creation desc",
            start=start,   # Frappe 15 syntax
            limit=limit    # Frappe 15 syntax
        )

        # إذا لم توجد نتائج، نعيد قائمة فارغة
        if not notifications:
            return {
                "status": "success",
                "count": 0,
                "data": []
            }

        # 4. منطق التحقق من القراءة (باستخدام Notification Log الافتراضي)
        read_logs = []
        if user != "Guest":
            # جمع معرفات الإشعارات التي جلبناها
            notif_names = [n.name for n in notifications]
            
            # البحث عن السجلات المقروءة لهذا المستخدم وتخص هذه الإشعارات
            read_logs = frappe.get_all(
                "Notification Log",
                filters={
                    "document_type": "General Notification", # الربط بالنوع
                    "document_name": ["in", notif_names],    # الربط بالمجموعة
                    "for_user": user,
                    "read": 1
                },
                pluck="document_name" # يعيد قائمة معرفات ['ID1', 'ID2']
            )

        # 5. معالجة البيانات وتنسيقها
        data = []
        for note in notifications:
            # معالجة رابط الصورة ليكون كاملاً
            image_url = note.get("image")
            if image_url and not image_url.startswith(("http:", "https:")):
                image_url = get_url(image_url)

            # تحديد حالة القراءة: 1 إذا كان الـ ID موجوداً في قائمة السجلات المقروءة
            is_read_status = 1 if note.name in read_logs else 0

            data.append({
                "id": str(note.name),
                "title": note.title or "",
                "type": note.type or "Info",
                "message": note.message or "",
                "image": image_url,
                "date": str(note.published_on or note.creation),
                "is_read": is_read_status # الحقل المطلوب للفرونت إند
            })

        return {
            "status": "success",
            "count": len(data),
            "data": data
        }

    except Exception as e:
        frappe.log_error("General Notification API Error", frappe.get_traceback())
        return {
            "status": "error",
            "message": "Error fetching notifications",
            "error_details": str(e)
        }

@frappe.whitelist()
def mark_as_read(notification_id=None, **kwargs):
    """
    API لتحديد الإشعار كمقروء.
    """
    try:
        user = frappe.session.user
        
        if user == "Guest":
            return {"status": "error", "message": "Login required"}

        if not notification_id:
            notification_id = kwargs.get("id") or kwargs.get("name")

        if not notification_id:
            return {"status": "error", "message": "Notification ID is missing"}

        # 1. التحقق من وجود الإشعار الأصلي
        if not frappe.db.exists("General Notification", notification_id):
            return {"status": "error", "message": "Notification not found"}

        # 2. التحقق هل يوجد سجل قراءة سابق؟
        existing_log = frappe.db.exists("Notification Log", {
            "document_type": "General Notification",
            "document_name": notification_id,
            "for_user": user
        })

        if existing_log:
            frappe.db.set_value("Notification Log", existing_log, "read", 1)
        else:
            # 3. إنشاء سجل جديد
            doc = frappe.get_doc({
                "doctype": "Notification Log",
                "subject": f"Read: {notification_id}",
                "for_user": user,
                
                # ✅ التعديل هنا: استخدام 'Alert' بدلاً من 'Info'
                "type": "Alert", 
                
                "document_type": "General Notification",
                "document_name": notification_id,
                "read": 1
            })
            doc.insert(ignore_permissions=True)

        return {"status": "success", "message": "Marked as read"}

    except Exception as e:
        frappe.log_error("Mark Read API Error", frappe.get_traceback())
        # نعيد تفاصيل الخطأ في الرد لنعرف السبب إذا فشل مجدداً
        return {
            "status": "error", 
            "message": "Failed to mark as read",
            "error_details": str(e)
        }