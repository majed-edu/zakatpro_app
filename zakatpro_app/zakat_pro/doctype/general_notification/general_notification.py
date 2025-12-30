# -*- coding: utf-8 -*-
# Copyright (c) 2024, Zakat Pro and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import nowdate

class GeneralNotification(Document):
	def validate(self):
		"""
		يتم تنفيذ هذه الدالة تلقائياً قبل الحفظ.
		نستخدمها لضمان صحة البيانات وتنظيفها.
		"""
		
		# 1. تنظيف العنوان (إزالة المسافات الزائدة من البداية والنهاية)
		if self.title:
			self.title = self.title.strip()

		# 2. التأكد من وجود تاريخ نشر، إذا كان فارغاً نضع تاريخ اليوم
		if not self.published_on:
			self.published_on = nowdate()

	def on_update(self):
		"""
		هنا سنقوم لاحقاً بإضافة كود إرسال الإشعار (Push Notification)
		عندما يتم حفظ الإشعار وتكون حالته 'نشط'.
		"""
		pass