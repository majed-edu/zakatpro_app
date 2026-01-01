# # import frappe
# # import json
# # from frappe.utils import now, today

# # from .utils import resp_error, resp_success
# # from .auth_utils import require_api_key


# # # ------------------------------------------------------------------
# # # Helpers (SAFE – NO BUSINESS LOGIC)
# # # ------------------------------------------------------------------
# # def get_default_currency():
# #     """
# #     Resolve system default currency.
# #     """
# #     return frappe.db.get_default("currency") or "YE"

# # def resolve_zakat_type(code: str):
# #     """
# #     Resolve Zakat Type by code only.
# #     شرعًا: لا اجتهاد، النوع يجب أن يكون معرفًا صراحة.
# #     """
# #     if not code:
# #         return None

# #     return frappe.db.get_value(
# #         "Zakat Type",
# #         {"code": code.strip().lower()},
# #         "name"
# #     )


# # def get_latest_gold_price():
# #     record = frappe.get_all(
# #         "Price Source",
# #         filters={"asset_type": "gold"},
# #         fields=["value", "currency"],
# #         order_by="effective_date desc",
# #         limit_page_length=1
# #     )

# #     if not record:
# #         return None, None

# #     try:
# #         price = float(record[0].get("value"))
# #         currency = record[0].get("currency") or get_default_currency()
# #         return (price if price > 0 else None), currency
# #     except (TypeError, ValueError):
# #         return None, None


# # # ------------------------------------------------------------------
# # # Zakat Calculator (SINGLE SOURCE OF TRUTH)
# # # ------------------------------------------------------------------

# # @frappe.whitelist()
# # @require_api_key
# # def calculate(type=None, payload=None, **kwargs):
# #     """
# #     Central Zakat Calculator.
# #     - الحساب الشرعي الوحيد في النظام
# #     - يمنع أي تلاعب لاحق
# #     """

# #     try:
# #         # -------------------------------------------------
# #         # Authenticated User (API Key)
# #         # -------------------------------------------------
# #         user = getattr(frappe.local, "request_user", None)
# #         if not user:
# #             return resp_error("Unauthorized", 401)

# #         # -------------------------------------------------
# #         # Parse payload safely
# #         # -------------------------------------------------
# #         if isinstance(payload, str):
# #             try:
# #                 payload = json.loads(payload)
# #             except Exception:
# #                 return resp_error("Invalid payload JSON", 422)

# #         payload = payload or {}
# #         ztype = (type or payload.get("type") or "").strip().lower()

# #         if not ztype:
# #             return resp_error("Zakat type is required", 422)

# #         # -------------------------------------------------
# #         # Resolve Zakat Type (MANDATORY)
# #         # -------------------------------------------------
# #         zakat_type_name = resolve_zakat_type(ztype)
# #         if not zakat_type_name:
# #             return resp_error(
# #                 f"Zakat Type '{ztype}' is not configured in the system.",
# #                 422
# #             )

# #         # -------------------------------------------------
# #         # Resolve GOLD price (MANDATORY)
# #         # -------------------------------------------------
# #         gold_price, currency = get_latest_gold_price()
# #         if gold_price is None:
# #             return resp_error(
# #                 "Gold price source is missing. Zakat calculation is blocked.",
# #                 422
# #             )

# #         # -------------------------------------------------
# #         # STRICT SHARIA CALCULATION
# #         # -------------------------------------------------
# #         inner = payload  # ✅ التصحيح النهائي (لا payload داخل payload)

# #         # ===== GOLD =====
# #         if ztype == "gold":
# #             try:
# #                 weight = float(inner.get("weight", 0))
# #             except (TypeError, ValueError):
# #                 return resp_error("Invalid gold weight", 422)

# #             if weight <= 0:
# #                 return resp_error("Gold weight must be greater than zero", 422)

# #             total_value = weight * gold_price
# #             nisab = 85 * gold_price
# #             zakat_amount = (
# #                 0 if total_value < nisab
# #                 else round(total_value * 0.025, 2)
# #             )

# #         # ===== CASH =====
# #         elif ztype == "cash":
# #             try:
# #                 amount = float(inner.get("amount", 0))
# #             except (TypeError, ValueError):
# #                 return resp_error("Invalid cash amount", 422)

# #             if amount <= 0:
# #                 return resp_error("Cash amount must be greater than zero", 422)

# #             nisab = 85 * gold_price  # ✔ فقط للمقارنة
# #             zakat_amount = (
# #                 0 if amount < nisab
# #                 else round(amount * 0.025, 2)
# #             )

# #         else:
# #             return resp_error(f"Unsupported zakat type: {ztype}", 422)

# #         # -------------------------------------------------
# #         # Create Calculation Snapshot (AUDIT – NO CHANGE)
# #         # -------------------------------------------------
# #         snapshot_payload = {
# #             "type": ztype,
# #             "payload": inner,
# #             "gold_price_used": gold_price,
# #             "nisab": nisab,
# #             "zakat_amount": zakat_amount,
# #             "currency": currency,
            
# #         }

# #         snapshot = frappe.get_doc({
# #             "doctype": "Calculation Snapshot",
# #             "user": user,
# #             "source": "api",
# #             "snapshot_data": json.dumps(snapshot_payload),
# #             "created_at": now(),
# #         })
# #         snapshot.insert(ignore_permissions=True)

# #         # -------------------------------------------------
# #         # Create Zakat Record (ACCOUNTING ONLY)
# #         # -------------------------------------------------
# #         zakat_record = frappe.get_doc({
# #             "doctype": "Zakat Record",
# #             "user": user,
# #             "calculation_snapshot": snapshot.name,
# #             "zakat_type": zakat_type_name,
# #             "nisab": nisab,
# #             "zakat_amount": zakat_amount,
# #             "currency": currency,
# #             "amount_paid": 0,
# #             "status": "Open",
# #             "notes": "Auto-generated via Zakat Calculator API",
# #             "valuation_date": today(),
            
# #             "order_number": f"ZAKAT-{frappe.generate_hash(length=10).upper()}",
# #         })
# #         zakat_record.insert(ignore_permissions=True)

# #         frappe.db.commit()

# #         # -------------------------------------------------
# #         # Response
# #         # -------------------------------------------------
# #         return resp_success({
# #             "snapshot_id": snapshot.name,
# #             "zakat_record_id": zakat_record.name,
# #             "order_number": zakat_record.order_number,
# #             "zakat_type": ztype,
# #             "nisab": nisab,
# #             "zakat_amount": zakat_amount,
# #             "currency": currency,
# #             "gold_price_used": gold_price,
# #             "status": zakat_record.status,
# #         })

# #     except Exception:
# #         # آخر خط دفاع — لا انهيار للنظام
# #         frappe.log_error(
# #             frappe.get_traceback(),
# #             "Zakat Calculator Fatal Error"
# #         )
# #         return resp_error("Internal server error", 500)














# import frappe
# import json
# from frappe.utils import now, today
# from .utils import resp_error, resp_success
# from .auth_utils import require_api_key

# # ------------------------------------------------------------------
# # 1. Helpers (أدوات مساعدة)
# # ------------------------------------------------------------------

# def get_default_currency():
#     return frappe.db.get_default("currency") or "YER"

# def get_latest_price(asset_type):
#     """
#     دالة ذكية تجلب السعر لأي نوع (ذهب، فضة، فطر، عسل...)
#     """
#     # النقد والأسهم والتجارة لا يحتاجون لسعر تحويل (العملة هي الأساس)
#     if not asset_type or asset_type in ['cash', 'trade', 'stock', 'minerals']:
#         return 1.0, get_default_currency()

#     # البحث عن آخر سعر في قاعدة البيانات
#     record = frappe.get_all(
#         "Price Source",
#         filters={"asset_type": asset_type},
#         fields=["value", "currency"],
#         order_by="creation desc", # الأحدث
#         limit_page_length=1
#     )
    
#     if not record:
#         return None, None
        
#     price = float(record[0].get("value") or 0)
#     currency = record[0].get("currency") or get_default_currency()
#     return price, currency

# # ------------------------------------------------------------------
# # 2. Zakat Calculator Engine (المحرك الذكي)
# # ------------------------------------------------------------------

# @frappe.whitelist()
# @require_api_key
# def calculate(type=None, payload=None, **kwargs):
#     """
#     Central Zakat Calculator.
#     يحسب الزكاة بناءً على القواعد المخزنة في قاعدة البيانات (Zakat Type)
#     """
#     try:
#         # -------------------------------------------------
#         # A. Authentication & Input Parsing
#         # -------------------------------------------------
#         user = getattr(frappe.local, "request_user", None)
#         if not user:
#             return resp_error("Unauthorized", 401)

#         if isinstance(payload, str):
#             try:
#                 payload = json.loads(payload)
#             except:
#                 return resp_error("Invalid JSON payload", 422)
        
#         payload = payload or {}
#         # استقبال كود النوع (مثلاً: GOLD, FITR, CASH, HONEY)
#         code = (type or payload.get("type") or "").strip()

#         if not code:
#             return resp_error("Zakat type code is required", 422)

#         # -------------------------------------------------
#         # B. Get Rules form DB (جلب القوانين من القاعدة)
#         # -------------------------------------------------
#         zakat_type_doc = frappe.db.get_value("Zakat Type", 
#             {"code": code}, 
#             ["name", "title", "asset_type", "calculation_mode", "threshold", "zakat_rate"], 
#             as_dict=True
#         )

#         if not zakat_type_doc:
#             return resp_error(f"Zakat Type '{code}' not found", 404)

#         # -------------------------------------------------
#         # C. Get Market Price (جلب السعر الحالي)
#         # -------------------------------------------------
#         price, currency = get_latest_price(zakat_type_doc.asset_type)
        
#         if price is None:
#              return resp_error(f"Price source missing for asset: {zakat_type_doc.asset_type}", 422)

#         # -------------------------------------------------
#         # D. The Calculation Logic (المعادلات)
#         # -------------------------------------------------
#         mode = zakat_type_doc.calculation_mode
#         threshold = float(zakat_type_doc.threshold or 0)   # النصاب من القاعدة
#         rate = float(zakat_type_doc.zakat_rate or 0)       # النسبة من القاعدة
        
#         zakat_amount = 0.0
#         nisab_value = 0.0
#         total_value = 0.0
        
#         # === 1. محرك الوزن (Weight Based) ===
#         # يستخدم لـ: الذهب، الفضة، العسل، الزروع
#         if mode == 'weight_based':
#             weight = float(payload.get("weight", 0))
#             if weight < 0: return resp_error("Weight cannot be negative", 422)

#             total_value = weight * price  # الوزن * سعر الجرام/الكيلو
#             nisab_value = threshold * price # النصاب * سعر الجرام
            
#             if weight >= threshold:
#                 zakat_amount = total_value * rate

#         # === 2. محرك النسبة الثابتة (Fixed Rate) ===
#         # يستخدم لـ: المال، التجارة، الأسهم، المعادن
#         elif mode == 'fixed_rate':
#             amount = float(payload.get("amount", 0))
#             if amount < 0: return resp_error("Amount cannot be negative", 422)
            
#             total_value = amount
            
#             # 🔥 تعديل مهم: ربط نصاب المال والتجارة والأسهم بسعر الذهب 🔥
#             if zakat_type_doc.asset_type in ['cash', 'trade', 'stock']:
#                 gold_price, _ = get_latest_price('gold')
#                 # نصاب المال = قيمة 85 جرام ذهب
#                 nisab_value = 85.0 * (gold_price or 0)
#             else:
#                 # للمعادن وغيرها، النصاب هو القيمة المحددة في القاعدة (غالباً 0)
#                 nisab_value = threshold * price 

#             if total_value >= nisab_value:
#                 zakat_amount = total_value * rate

#         # === 3. محرك العدد (Count Based) ===
#         # يستخدم لـ: زكاة الفطر
#         elif mode == 'count_based':
#             count = float(payload.get("count", 0)) 
#             if count < 0: return resp_error("Count cannot be negative", 422)

#             total_value = count * price 
#             nisab_value = 0 
            
#             zakat_amount = total_value

#         # === 4. محرك الجداول (Livestock) ===
#         # يستخدم لـ: الأنعام (حالياً يرجع صفر)
#         elif mode == 'livestock_table':
#             # مستقبلاً يمكن إضافة منطق الشرائح هنا
#             zakat_amount = 0 
#             total_value = float(payload.get("count", 0))
            
#         else:
#             return resp_error(f"Calculation mode '{mode}' is not implemented yet", 501)


#         # -------------------------------------------------
#         # E. Create Records (الحفظ والأرشفة)
#         # -------------------------------------------------
        
#         snapshot_payload = {
#             "type": code,
#             "inputs": payload,
#             "price_used": price,
#             "threshold_used": threshold,
#             "rate_used": rate,
#             "nisab_value": nisab_value,
#             "total_value": total_value,
#             "mode": mode
#         }

#         snapshot = frappe.get_doc({
#             "doctype": "Calculation Snapshot",
#             "user": user,
#             "source": "api",
#             "snapshot_data": json.dumps(snapshot_payload),
#             "created_at": now(),
#         })
#         snapshot.insert(ignore_permissions=True)

#         final_amount = round(zakat_amount, 2)
        
#         zakat_record = frappe.get_doc({
#             "doctype": "Zakat Record",
#             "user": user,
#             "calculation_snapshot": snapshot.name,
#             "zakat_type": zakat_type_doc.name,
#             "nisab": nisab_value,
#             "zakat_amount": final_amount,
#             "currency": currency,
#             "amount_paid": 0,
#             "status": "Open",
#             "notes": f"Auto-calc: {mode}",
#             "valuation_date": today(),
#             "order_number": f"ZAKAT-{frappe.generate_hash(length=10).upper()}",
#         })
#         zakat_record.insert(ignore_permissions=True)

#         frappe.db.commit()

#         # -------------------------------------------------
#         # F. Response
#         # -------------------------------------------------
#         return resp_success({
#             "snapshot_id": snapshot.name,
#             "zakat_record_id": zakat_record.name,
#             "order_number": zakat_record.order_number,
#             "zakat_type": code,
#             "nisab": nisab_value,
#             "zakat_amount": final_amount,
#             "currency": currency,
#             "price_used": price,
#             "status": zakat_record.status,
#             "is_nisab_met": (total_value >= nisab_value)
#         })

#     except Exception:
#         frappe.log_error(frappe.get_traceback(), "Zakat Calculator Error")
#         return resp_error("Internal server error", 500)
# # ------------------------------------------------------------------





# import frappe
# import json
# from frappe.utils import now, today, flt

# # تأكد أن هذه الملفات موجودة عندك بنفس المسار، وإلا عدلها
# from .utils import resp_error, resp_success
# from .auth_utils import require_api_key

# # ------------------------------------------------------------------
# # 1. Helpers (أدوات مساعدة)
# # ------------------------------------------------------------------

# def get_default_currency():
#     return frappe.db.get_default("currency") or "YER"

# def get_latest_price(asset_type):
#     """
#     دالة ذكية تجلب السعر لأي نوع (ذهب، فضة، فطر، عسل...)
#     """
#     # النقد والأسهم والتجارة لا يحتاجون لسعر تحويل (العملة هي الأساس)
#     # المعادن (minerals) تحتاج سعر إذا كانت بالجرام، أما إذا كانت بالقيمة فلا تحتاج
#     if not asset_type or asset_type in ['cash', 'trade', 'stock']:
#         return 1.0, get_default_currency()

#     # البحث عن آخر سعر في قاعدة البيانات
#     record = frappe.get_all(
#         "Price Source",
#         filters={"asset_type": asset_type},
#         fields=["value", "currency"],
#         order_by="effective_date desc, creation desc", # الأحدث حسب التاريخ الفعلي
#         limit_page_length=1
#     )
    
#     if not record:
#         # لو ما حصلنا سعر، نرجع None
#         return None, None
        
#     price = flt(record[0].get("value") or 0)
#     currency = record[0].get("currency") or get_default_currency()
#     return price, currency

# # ------------------------------------------------------------------
# # 2. Zakat Calculator Engine (المحرك الذكي)
# # ------------------------------------------------------------------

# @frappe.whitelist()
# @require_api_key
# def calculate(type=None, payload=None, **kwargs):
#     """
#     Central Zakat Calculator.
#     يحسب الزكاة بناءً على القواعد المخزنة في قاعدة البيانات (Zakat Type)
#     """
#     try:
#         # -------------------------------------------------
#         # A. Authentication & Input Parsing
#         # -------------------------------------------------
#         user = getattr(frappe.local, "request_user", None)
#         if not user:
#             # محاولة بديلة لجلب المستخدم إذا فشل الـ decorater
#             if frappe.session.user != 'Guest':
#                 user = frappe.session.user
#             else:
#                 return resp_error("Unauthorized", 401)

#         if isinstance(payload, str):
#             try:
#                 payload = json.loads(payload)
#             except:
#                 return resp_error("Invalid JSON payload", 422)
        
#         payload = payload or {}
#         # استقبال كود النوع (مثلاً: GOLD, FITR, CASH, HONEY)
#         code = (type or payload.get("type") or "").strip()

#         if not code:
#             return resp_error("Zakat type code is required", 422)

#         # -------------------------------------------------
#         # B. Get Rules form DB (جلب القوانين من القاعدة)
#         # -------------------------------------------------
#         zakat_type_doc = frappe.db.get_value("Zakat Type", 
#             {"code": code}, 
#             ["name", "title", "asset_type", "calculation_mode", "threshold", "zakat_rate", "unit"], 
#             as_dict=True
#         )

#         if not zakat_type_doc:
#             return resp_error(f"Zakat Type '{code}' not found", 404)

#         # -------------------------------------------------
#         # C. Get Market Price (جلب السعر الحالي)
#         # -------------------------------------------------
#         price, currency = get_latest_price(zakat_type_doc.asset_type)
        
#         # في حالة المعادن أو الأشياء التي قد لا يكون لها سعر مسجل، نستخدم 1 كاحتياط إذا كانت القيمة نقدية
#         if price is None:
#              if zakat_type_doc.asset_type in ['minerals']:
#                  price = 1.0
#                  currency = get_default_currency()
#              else:
#                  return resp_error(f"Price source missing for asset: {zakat_type_doc.asset_type}", 422)

#         # -------------------------------------------------
#         # D. The Calculation Logic (المعادلات)
#         # -------------------------------------------------
#         mode = zakat_type_doc.calculation_mode
#         threshold = flt(zakat_type_doc.threshold or 0)   # النصاب من القاعدة
#         rate = flt(zakat_type_doc.zakat_rate or 0)       # النسبة من القاعدة
        
#         zakat_amount = 0.0
#         nisab_value = 0.0
#         total_value = 0.0
        
#         # === 1. محرك الوزن (Weight Based) ===
#         # يستخدم لـ: الذهب، الفضة، العسل، الزروع
#         if mode == 'weight_based':
#             weight = flt(payload.get("weight", 0))
#             if weight < 0: return resp_error("Weight cannot be negative", 422)

#             total_value = weight * price  # الوزن * سعر الجرام/الكيلو
#             nisab_value = threshold * price # النصاب * سعر الجرام
            
#             # إذا كان النصاب صفر (مثل الزروع أحياناً) أو الوزن تجاوز النصاب
#             if threshold == 0 or weight >= threshold:
#                 zakat_amount = total_value * rate

#         # === 2. محرك المبالغ النقدية (Amount Based / Fixed Rate) ===
#         # يستخدم لـ: المال، التجارة، الأسهم، المعادن
#         # ✅ هنا الإصلاح: دمجنا amount_based و fixed_rate
#         elif mode == 'amount_based' or mode == 'fixed_rate':
#             amount = flt(payload.get("amount", 0))
#             if amount < 0: return resp_error("Amount cannot be negative", 422)
            
#             total_value = amount * price # السعر هنا غالباً 1
            
#             # 🔥 حساب النصاب بناءً على الذهب للمال والتجارة 🔥
#             if zakat_type_doc.asset_type in ['cash', 'trade', 'stock']:
#                 gold_price, _ = get_latest_price('gold')
#                 if gold_price:
#                     # نصاب المال = قيمة 85 جرام ذهب
#                     nisab_value = 85.0 * gold_price
#                 else:
#                     # احتياط لو ما لقينا سعر الذهب، نعتبر النصاب صفر (أو نرجعه من الثريشولد)
#                     nisab_value = 0 
#             else:
#                 # للمعادن وغيرها، النصاب هو القيمة المحددة في القاعدة
#                 nisab_value = threshold * price 

#             if total_value >= nisab_value:
#                 zakat_amount = total_value * rate

#         # === 3. محرك العدد (Count Based) ===
#         # يستخدم لـ: زكاة الفطر
#         elif mode == 'count_based':
#             count = flt(payload.get("count", 0)) 
#             if count < 0: return resp_error("Count cannot be negative", 422)

#             total_value = count * price 
#             nisab_value = 0 
            
#             zakat_amount = total_value

#         # === 4. محرك الجداول (Livestock) ===
#         # يستخدم لـ: الأنعام
#         elif mode == 'livestock_table':
#             count = int(payload.get("count", 0))
#             total_value = count # القيمة هنا هي العدد
            
#             # منطق مبسط للأنعام (يمكنك توسيعه لاحقاً)
#             # مثال: الغنم (كل 40 فيها شاة)
#             if zakat_type_doc.asset_type in ['livestock', 'sheep'] and count >= 40:
#                  # معادلة تقريبية: شاة واحدة لكل 40 (أو حسب الجدول الشرعي الدقيق)
#                  # هنا سنحسبها: عدد الشياه الواجبة * سعر الشاة
#                  # للتبسيط الآن سنستخدم النسبة إذا كانت موجودة، أو نرجع قيمة ثابتة
#                  if count >= threshold:
#                      # هنا يفترض وجود دالة خاصة لحساب عدد الرؤوس الواجبة
#                      # سنفترض مؤقتاً شاة واحدة إذا بلغ النصاب
#                      heads_due = 1 
#                      if count >= 121: heads_due = 3
#                      elif count >= 201: heads_due = 4
#                      elif count >= 40: heads_due = 1
                     
#                      zakat_amount = heads_due * price
#             else:
#                 # إذا لم يبلغ النصاب
#                 zakat_amount = 0
            
#             # ملاحظة: الأنعام تحتاج تفصيل شرعي دقيق (Waqas)، هذا مجرد Placeholder
            
#         else:
#             return resp_error(f"Calculation mode '{mode}' is not implemented yet", 501)


#         # -------------------------------------------------
#         # E. Create Records (الحفظ والأرشفة)
#         # -------------------------------------------------
        
#         snapshot_payload = {
#             "type": code,
#             "inputs": payload,
#             "price_used": price,
#             "threshold_used": threshold,
#             "rate_used": rate,
#             "nisab_value": nisab_value,
#             "total_value": total_value,
#             "mode": mode
#         }

#         # حفظ اللقطة
#         snapshot = frappe.get_doc({
#             "doctype": "Calculation Snapshot",
#             "user": user,
#             "source": "api",
#             "snapshot_data": json.dumps(snapshot_payload),
#             "created_at": now(),
#         })
#         snapshot.insert(ignore_permissions=True)

#         final_amount = round(zakat_amount, 2)
        
#         # حفظ السجل النهائي
#         zakat_record = frappe.get_doc({
#             "doctype": "Zakat Record",
#             "user": user,
#             "calculation_snapshot": snapshot.name,
#             "zakat_type": zakat_type_doc.name,
#             "nisab": nisab_value,
#             "zakat_amount": final_amount,
#             "currency": currency,
#             "amount_paid": 0,
#             "status": "Open",
#             "notes": f"Auto-calc: {mode}",
#             "valuation_date": today(),
#             "order_number": f"ZAKAT-{frappe.generate_hash(length=10).upper()}",
#         })
#         zakat_record.insert(ignore_permissions=True)

#         frappe.db.commit()

#         # -------------------------------------------------
#         # F. Response
#         # -------------------------------------------------
#         return resp_success({
#             "snapshot_id": snapshot.name,
#             "zakat_record_id": zakat_record.name,
#             "order_number": zakat_record.order_number,
#             "zakat_type": code,
#             "nisab": nisab_value,
#             "zakat_amount": final_amount,
#             "currency": currency,
#             "price_used": price,
#             "status": zakat_record.status,
#             "is_nisab_met": (total_value >= nisab_value),
#             "message": "تم الحساب بنجاح"
#         })

#     except Exception as e:
#         frappe.log_error(frappe.get_traceback(), "Zakat Calculator Error")
#         return resp_error(f"Internal server error: {str(e)}", 500)





# import frappe
# import json
# from frappe.utils import now, today, flt

# # تأكد أن هذه الملفات موجودة عندك بنفس المسار
# from .utils import resp_error, resp_success
# from .auth_utils import require_api_key

# # ------------------------------------------------------------------
# # 1. Helpers
# # ------------------------------------------------------------------

# def get_default_currency():
#     return frappe.db.get_default("currency") or "YER"

# def get_latest_price(asset_type):
#     # النقد والأسهم والتجارة لا يحتاجون لسعر تحويل (العملة هي الأساس)
#     if not asset_type or asset_type in ['cash', 'trade', 'stock']:
#         return 1.0, get_default_currency()

#     record = frappe.get_all(
#         "Price Source",
#         filters={"asset_type": asset_type},
#         fields=["value", "currency"],
#         order_by="effective_date desc, creation desc",
#         limit_page_length=1
#     )
    
#     if not record:
#         return None, None
        
#     price = flt(record[0].get("value") or 0)
#     currency = record[0].get("currency") or get_default_currency()
#     return price, currency

# # ------------------------------------------------------------------
# # 2. Zakat Calculator Engine
# # ------------------------------------------------------------------

# @frappe.whitelist()
# @require_api_key
# def calculate(type=None, payload=None, **kwargs):
#     try:
#         # A. Authentication & Input Parsing
#         user = getattr(frappe.local, "request_user", None)
#         if not user:
#             if frappe.session.user != 'Guest':
#                 user = frappe.session.user
#             else:
#                 return resp_error("Unauthorized", 401)

#         if isinstance(payload, str):
#             try:
#                 payload = json.loads(payload)
#             except:
#                 return resp_error("Invalid JSON payload", 422)
        
#         payload = payload or {}
#         code = (type or payload.get("type") or "").strip()

#         if not code:
#             return resp_error("Zakat type code is required", 422)

#         # B. Get Rules form DB
#         zakat_type_doc = frappe.db.get_value("Zakat Type", 
#             {"code": code}, 
#             ["name", "title", "asset_type", "calculation_mode", "threshold", "zakat_rate"], 
#             as_dict=True
#         )

#         if not zakat_type_doc:
#             return resp_error(f"Zakat Type '{code}' not found", 404)

#         # C. Get Market Price
#         price, currency = get_latest_price(zakat_type_doc.asset_type)
        
#         if price is None:
#              if zakat_type_doc.asset_type in ['minerals']:
#                  price = 1.0
#                  currency = get_default_currency()
#              else:
#                  return resp_error(f"Price source missing for asset: {zakat_type_doc.asset_type}", 422)

#         # D. The Calculation Logic
#         mode = zakat_type_doc.calculation_mode
#         # هذا هو الرقم الذي وضعته أنت في الواجهة (Zakat Type)
#         db_threshold = flt(zakat_type_doc.threshold or 0)  
#         rate = flt(zakat_type_doc.zakat_rate or 0)
        
#         zakat_amount = 0.0
#         nisab_value = 0.0
#         total_value = 0.0
        
#         # === 1. Weight Based (للذهب والفضة والزروع) ===
#         if mode == 'weight_based':
#             weight = flt(payload.get("weight", 0))
#             if weight < 0: return resp_error("Weight cannot be negative", 422)

#             total_value = weight * price 
            
#             # هنا النصاب هو (الوزن المحدد في الواجهة * السعر الحالي)
#             # مثال: وضعت 85 في الواجهة، سيضربها في سعر الذهب اليوم
#             nisab_value = db_threshold * price 
            
#             if db_threshold == 0 or weight >= db_threshold:
#                 zakat_amount = total_value * rate

#         # === 2. Amount Based (للمال، التجارة، الأسهم) ===
#         elif mode == 'amount_based' or mode == 'fixed_rate':
#             amount = flt(payload.get("amount", 0))
#             if amount < 0: return resp_error("Amount cannot be negative", 422)
            
#             total_value = amount * price # السعر 1
            
#             # 🔥 التغيير الجوهري هنا 🔥
#             # 1. هل وضعت مبلغاً محدداً في خانة النصاب في (Zakat Type)؟
#             if db_threshold > 0:
#                 # نعم: اعتمد الرقم كما هو (مثلاً 1,000,000 ريال)
#                 nisab_value = db_threshold
            
#             # 2. لا (الخانة صفر): قم بالحساب التلقائي بناءً على الذهب
#             elif zakat_type_doc.asset_type in ['cash', 'trade', 'stock']:
#                 gold_price, _ = get_latest_price('gold')
#                 if gold_price:
#                     nisab_value = 85.0 * gold_price # نصاب الذهب الافتراضي
#                 else:
#                     nisab_value = 0 
#             else:
#                 # حالة احتياطية للمعادن وغيرها
#                 nisab_value = db_threshold * price 

#             # التحقق من النصاب
#             if total_value >= nisab_value:
#                 zakat_amount = total_value * rate

#         # === 3. Count Based (الفطر) ===
#         elif mode == 'count_based':
#             count = flt(payload.get("count", 0)) 
#             total_value = count * price 
#             nisab_value = 0 
#             zakat_amount = total_value

#         # === 4. Livestock (الأنعام) ===
#         elif mode == 'livestock_table':
#             count = int(payload.get("count", 0))
#             total_value = count
            
#             # نعتمد النصاب الموجود في الواجهة (مثلاً 40)
#             if zakat_type_doc.asset_type in ['livestock', 'sheep'] and count >= 40:
#                   if count >= db_threshold:
#                       heads_due = 1 
#                       if count >= 121: heads_due = 3
#                       elif count >= 201: heads_due = 4
#                       elif count >= 40: heads_due = 1
                      
#                       zakat_amount = heads_due * price
#             else:
#                 zakat_amount = 0
            
#         else:
#             return resp_error(f"Calculation mode '{mode}' is not implemented yet", 501)


#         # E. Create Records
#         snapshot_payload = {
#             "type": code,
#             "inputs": payload,
#             "price_used": price,
#             "threshold_used": db_threshold,
#             "nisab_value": nisab_value, # القيمة النهائية التي تم اعتمادها
#             "total_value": total_value,
#             "mode": mode
#         }

#         snapshot = frappe.get_doc({
#             "doctype": "Calculation Snapshot",
#             "user": user,
#             "source": "api",
#             "snapshot_data": json.dumps(snapshot_payload),
#             "zakat_type": zakat_type_doc.name,
#             "created_at": now(),
#         })
#         snapshot.insert(ignore_permissions=True)

#         final_amount = round(zakat_amount, 2)
        
#         zakat_record = frappe.get_doc({
#             "doctype": "Zakat Record",
#             "user": user,
#             "calculation_snapshot": snapshot.name,
#             "zakat_type": zakat_type_doc.name,
#             "nisab": nisab_value,
#             "zakat_amount": final_amount,
#             "currency": currency,
#             "amount_paid": 0,
#             "status": "Open",
#             "notes": f"Mode: {mode} | Threshold Source: {'Manual DB' if db_threshold > 0 else 'Auto Gold'}",
#             "valuation_date": today(),
#             "order_number": f"ZAKAT-{frappe.generate_hash(length=10).upper()}",
#         })
#         zakat_record.insert(ignore_permissions=True)

#         frappe.db.commit()

#         # F. Response
#      # F. Response
#         return resp_success({
#             "snapshot_id": snapshot.name,
#             "zakat_record_id": zakat_record.name,
#             "order_number": zakat_record.order_number,
#             "zakat_type": code,
            
#             # ✅ التعديلات هنا لتتوافق مع Flutter Entity
#             "zakat_amount": final_amount,          # المبلغ الواجب دفعه
#             "total_value": total_value,            # إجمالي الثروة (totalAssets في فلاتر)
#             "nisab_value": nisab_value,            # حد النصاب (nisabThreshold في فلاتر)
            
#             "currency": currency,
#             "status": zakat_record.status,
#             "is_nisab_met": (total_value >= nisab_value), # معلومة إضافية مفيدة
#             "message": "تم الحساب بنجاح"
#         })

#     except Exception as e:
#         frappe.log_error(frappe.get_traceback(), "Zakat Calculator Error")
#         return resp_error(f"Internal server error: {str(e)}", 500)









import frappe
import json
from frappe.utils import now, today, flt

# تأكد أن هذه الملفات موجودة عندك بنفس المسار
from .utils import resp_error, resp_success
from .auth_utils import require_api_key

# ------------------------------------------------------------------
# 1. Helpers
# ------------------------------------------------------------------

def get_default_currency():
    return frappe.db.get_default("currency") or "YER"

def get_latest_price(asset_type):
    # النقد والأسهم والتجارة لا يحتاجون لسعر تحويل (العملة هي الأساس)
    if not asset_type or asset_type in ['cash', 'trade', 'stock']:
        return 1.0, get_default_currency()

    record = frappe.get_all(
        "Price Source",
        filters={"asset_type": asset_type},
        fields=["value", "currency"],
        order_by="effective_date desc, creation desc",
        limit_page_length=1
    )

    if not record:
        return None, None

    price = flt(record[0].get("value") or 0)
    currency = record[0].get("currency") or get_default_currency()
    return price, currency


# ------------------------------------------------------------------
# 1.1 Livestock tables helpers (Yemen law table)
# ------------------------------------------------------------------

def _sheep_due(count: int):
    """
    الغنم:
    40-120: 1
    121-200: 2
    201-399: 3
    400-499: 4
    500-599: 5
    وبعد 400: في كل 100 شاه
    """
    if count < 40:
        return 0, "لا زكاة فيما دون الأربعين"

    if 40 <= count <= 120:
        return 1, "شاه واحدة"
    if 121 <= count <= 200:
        return 2, "شاتان"
    if 201 <= count <= 399:
        return 3, "ثلاث شياه"

    # 400 فأكثر: في كل 100 شاه
    due = count // 100
    return due, f"{due} شاة (في كل 100 شاة واحدة)"


def _camel_due(count: int):
    """
    الإبل:
    5-9: شاه
    10-14: شاتان
    15-19: ثلاث شياه
    20-24: أربع شياه
    25-35: بنت مخاض
    36-45: بنت لبون
    46-60: حقه
    61-75: جذعه
    76-90: بنتا لبون
    91-120: حقتان
    >120: في كل 50 حقه وفي كل 40 بنت لبون، ولا زكاة عما بين الفريضتين
    """
    if count < 5:
        return 0, "لا زكاة فيما دون الخمس"

    if 5 <= count <= 9:
        return 1, "شاه واحدة (جذع من الضأن أو ثني من المعز)"
    if 10 <= count <= 14:
        return 2, "شاتان (جذع/ثني)"
    if 15 <= count <= 19:
        return 3, "ثلاث شياه (جذع/ثني)"
    if 20 <= count <= 24:
        return 4, "أربع شياه (جذع/ثني)"
    if 25 <= count <= 35:
        return 1, "بنت مخاض (ذات حول)"
    if 36 <= count <= 45:
        return 1, "بنت لبون (ذات حولين)"
    if 46 <= count <= 60:
        return 1, "حِقّة (ذات ثلاث أحوال)"
    if 61 <= count <= 75:
        return 1, "جذعة (ذات أربعة أحوال)"
    if 76 <= count <= 90:
        return 2, "بنتا لبون (كل واحدة ذات حولين)"
    if 91 <= count <= 120:
        return 2, "حقتان (كل واحدة ذات ثلاثة أحوال)"

    # ما زاد على 120: choose combination of 50 (حقه) and 40 (بنت لبون)
    best = None  # (total_units, h, b, covered, remainder)
    for h in range(0, (count // 50) + 1):         # h = عدد الحِقّات (50)
        for b in range(0, (count // 40) + 1):     # b = عدد بنات اللبون (40)
            covered = (50 * h) + (40 * b)
            if covered == 0:
                continue
            if covered <= count:
                remainder = count - covered
                # حتى يطابق قاعدة "لا زكاة بين الفريضتين": الباقي أقل من 40
                if remainder < 40:
                    units = h + b
                    cand = (units, h, b, covered, remainder)
                    if best is None or cand < best:
                        best = cand

    if not best:
        # fallback احتياطي (نادر)
        h = count // 50
        covered = 50 * h
        remainder = count - covered
        return h, f"{h} حِقّة (تقريباً) | المتبقي {remainder}"

    units, h, b, covered, remainder = best
    parts = []
    if h:
        parts.append(f"{h} حِقّة")
    if b:
        parts.append(f"{b} بنت لبون")
    return units, " + ".join(parts) + f" (غطت {covered} والمتبقي {remainder} لا زكاة فيه)"


def _cow_due(count: int):
    """
    البقر حسب جدولك + قاعدة عامة بعد 120:
    30-39: تبيع
    40-59: مسنة
    60-69: تبيعان
    70-79: مسنة + تبيع
    80-89: مسنتان
    90-99: ثلاثة أتبعة
    100-199: مسنة + تبيعين
    120+: ثلاث مسنات أو أربعة أتبعة
    والقاعدة العامة (فقهياً): في كل 30 تبيع، وفي كل 40 مسنة.
    """
    if count < 30:
        return 0, "لا زكاة فيما دون الثلاثين"

    if 30 <= count <= 39:
        return 1, "تبيع (ذو حول)"
    if 40 <= count <= 59:
        return 1, "مسنة (ذات حولين)"
    if 60 <= count <= 69:
        return 2, "تبيعان (لكل واحد حول)"
    if 70 <= count <= 79:
        return 2, "مسنة + تبيع"
    if 80 <= count <= 89:
        return 2, "مسنتان"
    if 90 <= count <= 99:
        return 3, "ثلاثة أتبعة"
    if 100 <= count <= 119:
        return 3, "مسنة + تبيعين"
    if count == 120:
        # بحسب النص: ثلاث مسنات أو أربعة أتبعة (نختار أقل عدد وحدات للتجربة = 3)
        return 3, "ثلاث مسنات (أو أربعة أتبعة)"

    # بعد 120: نطبّق القاعدة العامة: كل 30 تبيع، كل 40 مسنة
    # نختار تركيب يجعل المتبقي < 30 لتطبيق "لا زكاة بين الفريضتين"
    best = None  # (units, musinnah, tabi, covered, remainder)
    for musinnah in range(0, (count // 40) + 1):
        for tabi in range(0, (count // 30) + 1):
            covered = (40 * musinnah) + (30 * tabi)
            if covered == 0:
                continue
            if covered <= count:
                remainder = count - covered
                if remainder < 30:
                    units = musinnah + tabi
                    cand = (units, musinnah, tabi, covered, remainder)
                    if best is None or cand < best:
                        best = cand

    if not best:
        # fallback احتياطي
        musinnah = count // 40
        covered = 40 * musinnah
        remainder = count - covered
        return musinnah, f"{musinnah} مسنة (تقريباً) | المتبقي {remainder}"

    units, musinnah, tabi, covered, remainder = best
    parts = []
    if musinnah:
        parts.append(f"{musinnah} مسنة")
    if tabi:
        parts.append(f"{tabi} تبيع")
    return units, " + ".join(parts) + f" (غطت {covered} والمتبقي {remainder} لا زكاة فيه)"


def _livestock_due_by_code(code: str, count: int):
    c = (code or "").upper().strip()
    if c == "SHEEP":
        return _sheep_due(count)
    if c == "CAMEL":
        return _camel_due(count)
    if c == "COW":
        return _cow_due(count)
    return 0, "نوع الأنعام غير مدعوم"


# ------------------------------------------------------------------
# 2. Zakat Calculator Engine
# ------------------------------------------------------------------

@frappe.whitelist()
@require_api_key
def calculate(type=None, payload=None, **kwargs):
    try:
        # A. Authentication & Input Parsing
        user = getattr(frappe.local, "request_user", None)
        if not user:
            if frappe.session.user != 'Guest':
                user = frappe.session.user
            else:
                return resp_error("Unauthorized", 401)

        if isinstance(payload, str):
            try:
                payload = json.loads(payload)
            except:
                return resp_error("Invalid JSON payload", 422)

        payload = payload or {}
        code = (type or payload.get("type") or "").strip()

        if not code:
            return resp_error("Zakat type code is required", 422)

        # B. Get Rules form DB
        zakat_type_doc = frappe.db.get_value(
            "Zakat Type",
            {"code": code},
            ["name", "title", "asset_type", "calculation_mode", "threshold", "zakat_rate"],
            as_dict=True
        )

        if not zakat_type_doc:
            return resp_error(f"Zakat Type '{code}' not found", 404)

        # C. Get Market Price
        price, currency = get_latest_price(zakat_type_doc.asset_type)

        if price is None:
            if zakat_type_doc.asset_type in ['minerals']:
                price = 1.0
                currency = get_default_currency()
            else:
                return resp_error(f"Price source missing for asset: {zakat_type_doc.asset_type}", 422)

        # D. The Calculation Logic
        mode = zakat_type_doc.calculation_mode
        db_threshold = flt(zakat_type_doc.threshold or 0)
        rate = flt(zakat_type_doc.zakat_rate or 0)

        zakat_amount = 0.0
        nisab_value = 0.0
        total_value = 0.0

        livestock_due_details = None  # فقط للتفاصيل في البوت (داخل snapshot_data)

        # === 1. Weight Based (للذهب والفضة والزروع) ===
        if mode == 'weight_based':
            weight = flt(payload.get("weight", 0))
            if weight < 0:
                return resp_error("Weight cannot be negative", 422)

            total_value = weight * price
            nisab_value = db_threshold * price

            if db_threshold == 0 or weight >= db_threshold:
                zakat_amount = total_value * rate

        # === 2. Amount Based (للمال، التجارة، الأسهم) ===
        elif mode == 'amount_based' or mode == 'fixed_rate':
            amount = flt(payload.get("amount", 0))
            if amount < 0:
                return resp_error("Amount cannot be negative", 422)

            total_value = amount * price  # السعر 1 في cash/trade/stock

            if db_threshold > 0:
                nisab_value = db_threshold

            elif zakat_type_doc.asset_type in ['cash', 'trade', 'stock']:
                gold_price, _ = get_latest_price('gold')
                if gold_price:
                    nisab_value = 85.0 * gold_price
                else:
                    nisab_value = 0
            else:
                nisab_value = db_threshold * price

            if total_value >= nisab_value:
                zakat_amount = total_value * rate

        # === 3. Count Based (الفطر) ===
        elif mode == 'count_based':
            count = flt(payload.get("count", 0))
            total_value = count * price
            nisab_value = 0
            zakat_amount = total_value

        # === 4. Livestock (الأنعام) ===
        elif mode == 'livestock_table':
            count = int(payload.get("count", 0) or 0)
            if count < 0:
                return resp_error("Count cannot be negative", 422)

            # total_value هنا "عدد الرؤوس" للحفاظ على منطق is_nisab_met بدون تغيير في Flutter
            total_value = float(count)
            nisab_value = float(db_threshold or 0)

            # لازم يكون عندنا سعر livestock في Price Source (كسعر شاة للتجربة)
            # price هنا جاي من asset_type=livestock
            if count < int(db_threshold or 0):
                zakat_amount = 0.0
                livestock_due_details = f"لم يبلغ النصاب ({count} < {int(db_threshold or 0)})"
            else:
                due_units, details = _livestock_due_by_code(code, count)
                livestock_due_details = details

                # للتجربة: كل وحدة واجبة (شاه أو غيره) نحسبها بقيمة price (سعر شاة)
                zakat_amount = float(due_units) * float(price or 0)

        else:
            return resp_error(f"Calculation mode '{mode}' is not implemented yet", 501)

        # E. Create Records
        snapshot_payload = {
            "type": code,
            "inputs": payload,
            "price_used": price,
            "threshold_used": db_threshold,
            "nisab_value": nisab_value,
            "total_value": total_value,
            "mode": mode
        }

        # إضافة تفاصيل الأنعام في snapshot فقط (ما يغيّر Flutter schema)
        if livestock_due_details:
            snapshot_payload["livestock_due_details"] = livestock_due_details

        snapshot = frappe.get_doc({
            "doctype": "Calculation Snapshot",
            "user": user,
            "source": "api",
            "snapshot_data": json.dumps(snapshot_payload, ensure_ascii=False),
            "zakat_type": zakat_type_doc.name,
            "created_at": now(),
        })
        snapshot.insert(ignore_permissions=True)

        final_amount = round(float(zakat_amount or 0), 2)

        zakat_record = frappe.get_doc({
            "doctype": "Zakat Record",
            "user": user,
            "calculation_snapshot": snapshot.name,
            "zakat_type": zakat_type_doc.name,
            "nisab": nisab_value,
            "zakat_amount": final_amount,
            "currency": currency,
            "amount_paid": 0,
            "status": "Open",
            "notes": f"Mode: {mode} | Threshold Source: {'Manual DB' if db_threshold > 0 else 'Auto Gold'}",
            "valuation_date": today(),
            "order_number": f"ZAKAT-{frappe.generate_hash(length=10).upper()}",
        })
        zakat_record.insert(ignore_permissions=True)

        frappe.db.commit()

        # F. Response (لا تغيّر المفاتيح لأنها مرتبطة مع Flutter)
        return resp_success({
            "snapshot_id": snapshot.name,
            "zakat_record_id": zakat_record.name,
            "order_number": zakat_record.order_number,
            "zakat_type": code,

            "zakat_amount": final_amount,
            "total_value": total_value,
            "nisab_value": nisab_value,

            "currency": currency,
            "status": zakat_record.status,
            "is_nisab_met": (total_value >= nisab_value),
            "message": "تم الحساب بنجاح"
        })

    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Zakat Calculator Error")
        return resp_error(f"Internal server error: {str(e)}", 500)













@frappe.whitelist(allow_guest=True)
def get_nisab(type=None, **kwargs):
    try:
        from frappe.utils import flt

        code = (type or "").strip().upper()
        if not code:
            return resp_error("type required", 422)

        zt = frappe.db.get_value(
            "Zakat Type",
            {"code": code},
            ["code", "title", "asset_type", "threshold"],
            as_dict=True
        )
        if not zt:
            return resp_error(f"Zakat Type '{code}' not found", 404)

        threshold = flt(zt.threshold or 0)

        # helper local: latest price
        def _latest_price(asset_type):
            rec = frappe.get_all(
                "Price Source",
                filters={"asset_type": asset_type},
                fields=["value", "currency"],
                order_by="effective_date desc, creation desc",
                limit_page_length=1
            )
            if not rec:
                return None, None
            return flt(rec[0].get("value") or 0), (rec[0].get("currency") or get_default_currency())

        currency = get_default_currency()
        nisab_value = 0.0
        nisab_threshold = threshold
        note = ""

        # cash/trade/stock: nisab based on 85g gold price (مثل calculate)
        if zt.asset_type in ["cash", "trade", "stock"]:
            gold_price, currency = _latest_price("gold")
            if not gold_price:
                return resp_error("Gold price source missing", 422)
            nisab_threshold = 85.0
            nisab_value = 85.0 * gold_price
            note = "Nisab is based on 85g of gold."

        # weight-based assets: threshold * price
        else:
            price, currency = _latest_price(zt.asset_type)
            if not price:
                return resp_error(f"Price source missing for asset: {zt.asset_type}", 422)
            nisab_value = threshold * price

        return resp_success({
            "type": zt.code,
            "title": zt.title,
            "asset_type": zt.asset_type,
            "nisab_threshold": nisab_threshold,
            "nisab_value": nisab_value,
            "currency": currency,
            "note": note
        })

    except Exception:
        frappe.log_error(frappe.get_traceback(), "Get Nisab Error")
        return resp_error("Internal server error", 500)
