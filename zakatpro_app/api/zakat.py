








# import frappe
# from frappe import _
# from frappe.utils import flt, now, cstr
# import json

# # دالة مساعدة للردود (Standard Response Helpers)
# def resp_success(data):
#     return {"status": "success", "data": data}

# def resp_error(msg, code):
#     frappe.response['http_status_code'] = code
#     return {"status": "error", "message": msg}

# # ------------------------------------------------------------------
# # 1. دوال مساعدة ومنطق الأنعام (Helpers & Logic)
# # ------------------------------------------------------------------

# def get_default_currency():
#     return frappe.db.get_default("currency") or "YER"

# def get_latest_price(asset_type):
#     # النقد والأسهم والتجارة لا يحتاجون لسعر تحويل من جدول الأسعار
#     if not asset_type or asset_type in ['cash', 'trade', 'stock']:
#         return 1.0, get_default_currency()

#     try:
#         # ignore_permissions=True ضروري جداً هنا ليتمكن الزائر من جلب السعر
#         record = frappe.get_all(
#             "Price Source",
#             filters={"asset_type": asset_type},
#             fields=["value", "currency"],
#             order_by="effective_date desc, creation desc",
#             limit_page_length=1,
#             ignore_permissions=True
#         )

#         if not record:
#             return None, None

#         price = flt(record[0].get("value") or 0)
#         currency = record[0].get("currency") or get_default_currency()
#         return price, currency
#     except Exception:
#         return 0.0, get_default_currency()

# # --- منطق الأنعام (Yemen Law Tables) ---

# def _sheep_due(count: int):
#     if count < 40: return 0, "لا زكاة فيما دون الأربعين"
#     if 40 <= count <= 120: return 1, "شاه واحدة"
#     if 121 <= count <= 200: return 2, "شاتان"
#     if 201 <= count <= 399: return 3, "ثلاث شياه"
#     due = count // 100
#     return due, f"{due} شاة (في كل 100 شاة واحدة)"

# def _camel_due(count: int):
#     if count < 5: return 0, "لا زكاة فيما دون الخمس"
#     if 5 <= count <= 9: return 1, "شاه واحدة"
#     if 10 <= count <= 14: return 2, "شاتان"
#     if 15 <= count <= 19: return 3, "ثلاث شياه"
#     if 20 <= count <= 24: return 4, "أربع شياه"
#     if 25 <= count <= 35: return 1, "بنت مخاض"
#     if 36 <= count <= 45: return 1, "بنت لبون"
#     if 46 <= count <= 60: return 1, "حِقّة"
#     if 61 <= count <= 75: return 1, "جذعة"
#     if 76 <= count <= 90: return 2, "بنتا لبون"
#     if 91 <= count <= 120: return 2, "حقتان"

#     # خوارزمية ما بعد 120
#     best = None 
#     for h in range(0, (count // 50) + 1):
#         for b in range(0, (count // 40) + 1):
#             covered = (50 * h) + (40 * b)
#             if covered == 0: continue
#             if covered <= count:
#                 remainder = count - covered
#                 if remainder < 40:
#                     units = h + b
#                     cand = (units, h, b, covered, remainder)
#                     if best is None or cand < best:
#                         best = cand
#     if not best:
#         h = count // 50
#         return h, f"{h} حِقّة (تقريباً)"
    
#     units, h, b, covered, remainder = best
#     parts = []
#     if h: parts.append(f"{h} حِقّة")
#     if b: parts.append(f"{b} بنت لبون")
#     return units, " + ".join(parts) + f" (المتبقي {remainder})"

# def _cow_due(count: int):
#     if count < 30: return 0, "لا زكاة فيما دون الثلاثين"
#     if 30 <= count <= 39: return 1, "تبيع"
#     if 40 <= count <= 59: return 1, "مسنة"
#     if 60 <= count <= 69: return 2, "تبيعان"
#     if 70 <= count <= 79: return 2, "مسنة + تبيع"
#     if 80 <= count <= 89: return 2, "مسنتان"
#     if 90 <= count <= 99: return 3, "ثلاثة أتبعة"
#     if 100 <= count <= 119: return 3, "مسنة + تبيعين"
#     if count == 120: return 3, "ثلاث مسنات"

#     best = None
#     for musinnah in range(0, (count // 40) + 1):
#         for tabi in range(0, (count // 30) + 1):
#             covered = (40 * musinnah) + (30 * tabi)
#             if covered == 0: continue
#             if covered <= count:
#                 remainder = count - covered
#                 if remainder < 30:
#                     units = musinnah + tabi
#                     cand = (units, musinnah, tabi, covered, remainder)
#                     if best is None or cand < best:
#                         best = cand
#     if not best:
#         m = count // 40
#         return m, f"{m} مسنة (تقريباً)"

#     units, musinnah, tabi, covered, remainder = best
#     parts = []
#     if musinnah: parts.append(f"{musinnah} مسنة")
#     if tabi: parts.append(f"{tabi} تبيع")
#     return units, " + ".join(parts) + f" (المتبقي {remainder})"

# def _livestock_due_by_code(code: str, count: int):
#     c = (code or "").upper().strip()
#     if c == "SHEEP": return _sheep_due(count)
#     if c == "CAMEL": return _camel_due(count)
#     if c == "COW": return _cow_due(count)
#     return 0, "نوع الأنعام غير مدعوم"


# # ------------------------------------------------------------------
# # 2. واجهات جلب أنواع الزكاة (Display APIs)
# # ------------------------------------------------------------------

# @frappe.whitelist(allow_guest=True)
# def zakat_types_list(active_only=True, **kwargs):
#     """
#     جلب قائمة أنواع الزكاة لملء القائمة المنسدلة في التطبيق
#     """
#     try:
#         if isinstance(active_only, str):
#             active_only = active_only.lower() in ("1", "true", "yes")

#         filters = {}
#         if active_only:
#             # تأكد من اسم الحقل في الدوكتياب (هل هو is_active أم disabled؟)
#             # سنفترض is_active=1 كما هو شائع، أو disabled=0
#             # للكود المرسل سابقاً استخدمت is_active
#             filters["is_active"] = 1 

#         # === هام جداً للزوار ===
#         types = frappe.get_all(
#             "Zakat Type",
#             filters=filters,
#             fields=["code", "title", "description", "is_active", "input_schema", "asset_type"],
#             order_by="idx asc, title asc",
#             ignore_permissions=True  # يسمح للزوار بالقراءة
#         )

#         for t in types:
#             try:
#                 t["input_schema"] = json.loads(t["input_schema"] or "[]")
#             except Exception:
#                 t["input_schema"] = []

#         return resp_success({"types": types})

#     except Exception:
#         frappe.log_error(frappe.get_traceback(), "Zakat Type List Error")
#         return resp_error("Internal server error", 500)


# @frappe.whitelist(allow_guest=True)
# def zakat_type_get(code=None, **kwargs):
#     """
#     جلب تفاصيل نوع واحد
#     """
#     try:
#         code = (code or "").strip()
#         if not code:
#             return resp_error("code required", 422)

#         records = frappe.get_all(
#             "Zakat Type",
#             filters={"code": code},
#             fields=["code", "title", "description", "is_active", "input_schema", "asset_type"],
#             limit_page_length=1,
#             ignore_permissions=True # يسمح للزوار بالقراءة
#         )

#         if not records:
#             return resp_error(f"Zakat Type '{code}' not found", 404)

#         doc = records[0]

#         try:
#             schema = json.loads(doc.input_schema or "[]")
#         except Exception:
#             schema = []

#         return resp_success({
#             "code": doc.code,
#             "title": doc.title,
#             "description": doc.description,
#             "is_active": doc.is_active,
#             "input_schema": schema,
#         })

#     except Exception:
#         frappe.log_error(frappe.get_traceback(), "Zakat Type Get Error")
#         return resp_error("Internal server error", 500)


# # ------------------------------------------------------------------
# # 3. محرك الحساب (Calculation API)
# # ------------------------------------------------------------------

# # ==================================================================
# # 4. محرك الحساب (Calculation Engine)
# # ==================================================================

# @frappe.whitelist(allow_guest=True)
# # تم إزالة rate_limit لأنه سبب المشاكل السابقة
# def calculate(type=None, payload=None, **kwargs):
#     try:
#         # A. تجهيز البيانات
#         work_data = {}
#         if payload:
#             if isinstance(payload, str):
#                 try: work_data = json.loads(payload)
#                 except: pass
#             elif isinstance(payload, dict):
#                 work_data = payload.copy()
#             elif isinstance(payload, list) and len(payload) > 0:
#                 work_data = payload[0]
        
#         if kwargs:
#             for k, v in kwargs.items():
#                 if k not in ['cmd', 'method', 'ignore_permissions']:
#                     work_data[k] = v

#         raw_code = (type or work_data.get("type") or work_data.get("zakat_type") or "")
#         code = frappe.scrub(cstr(raw_code).strip())

#         # B. إذا لم يرسل الكود، نعيد القائمة
#         if not code:
#             return zakat_types_list()

#         # C. جلب نوع الزكاة
#         zakat_type_doc = frappe.db.get_value(
#             "Zakat Type", {"code": code},
#             ["name", "title", "asset_type", "calculation_mode", "threshold", "zakat_rate"],
#             as_dict=True
#         )

#         if not zakat_type_doc:
#             return resp_error(f"نوع الزكاة '{code}' غير موجود", 404)

#         # D. تحديد السعر والعملة
#         agent_price = flt(work_data.get("gold_price") or work_data.get("current_price") or work_data.get("price") or 0)
#         price = 0.0
#         currency = get_default_currency() # قيمة افتراضية أولية

#         if agent_price > 0 and zakat_type_doc.asset_type == 'gold':
#              price = agent_price
#              # نستخدم العملة المرسلة أو الافتراضية
#              currency = cstr(work_data.get("currency") or currency)
#         else:
#              p_val, p_curr = get_latest_price(zakat_type_doc.asset_type)
#              # إذا رجعت دالة السعر نتيجة، نعتمدها
#              if p_curr: currency = p_curr
             
#              if p_val and p_val > 0:
#                  price = p_val
#              elif zakat_type_doc.asset_type in ['minerals', 'cash', 'trade', 'stock']:
#                  price = 1.0 
#              else:
#                  price = 1.0

#         # E. المعادلات
#         mode = zakat_type_doc.calculation_mode
#         db_threshold = flt(zakat_type_doc.threshold or 0)
#         rate = flt(zakat_type_doc.zakat_rate or 0)
        
#         val_input = flt(work_data.get("weight") or work_data.get("grams") or work_data.get("amount") or work_data.get("value") or work_data.get("count") or 0)
#         if val_input < 0: return resp_error("لا يسمح بالقيم السالبة", 422)

#         zakat_amount = 0.0
#         nisab_value = 0.0
#         total_value = 0.0
#         details = ""
#         is_nisab_met = False

#         # --- 1. بالوزن ---
#         if mode == 'weight_based':
#             total_value = val_input * price
#             nisab_value = db_threshold * price
#             if db_threshold == 0 or val_input >= db_threshold:
#                 zakat_amount = total_value * rate

#         # --- 2. بالمبلغ ---
#         elif mode in ['amount_based', 'fixed_rate']:
#             total_value = val_input * price
            
#             if db_threshold > 0:
#                 nisab_value = db_threshold * price # (افتراض أن النصاب مخزن كوحدة وليس كمال)
#                 # إذا كان النصاب مخزن كمال مباشرة في قاعدة البيانات، احذف (* price)
            
#             # نصاب الأموال (85 جرام ذهب) إذا لم يحدد نصاب خاص
#             if zakat_type_doc.asset_type in ['cash', 'trade', 'stock']:
#                 gp, _ = get_latest_price('gold')
#                 gold_p = agent_price if (agent_price > 0 and zakat_type_doc.asset_type != 'gold') else (gp or 0)
#                 nisab_value = 85.0 * flt(gold_p)
#             elif db_threshold > 0 and zakat_type_doc.asset_type not in ['cash', 'trade', 'stock']:
#                  nisab_value = db_threshold * price

#             if total_value >= nisab_value:
#                 zakat_amount = total_value * rate

#         # --- 3. بالعدد ---
#         elif mode == 'count_based':
#             total_value = val_input * price
#             zakat_amount = total_value

#         # --- 4. الأنعام ---
#         elif mode == 'livestock_table':
#             count = int(val_input)
#             total_value = float(count)
#             nisab_value = float(db_threshold) 
            
            #             due_units, det = _livestock_due_by_code(code, count)
            #             details = det
                        
                        #             if due_units == 0 and "لا زكاة" in det:
                        #                  zakat_amount = 0.0
                        #             else:
                        #                  zakat_amount = float(due_units) * float(price)

                        #         # النتائج النهائية
                        #         final_amount = round(flt(zakat_amount), 2)
                                
                                #         if mode == 'livestock_table':
                                #              is_nisab_met = (final_amount > 0)
                                #         else:
                                #              is_nisab_met = (total_value >= nisab_value)

                                #         msg = "تم الحساب بنجاح" if is_nisab_met else "لم يبلغ النصاب، لا زكاة واجبة."

                                #         # -----------------------------------------------------------------
                                #         # F. تجهيز الرد (بما يطابق توقعات التطبيق تماماً)
                                #         # -----------------------------------------------------------------
                                #         # التصحيح: إضافة "status" و "snapshot_id" (حتى لو فارغ)
                                #         response_payload = {
                                #             "snapshot_id": "", # قيمة افتراضية للزوار لتجنب Missing Key Error
                                #             "zakat_amount": final_amount,
                                #             "details": details,
                                #             "zakat_type": code,
                                #             "total_value": total_value,
                                #             "nisab_value": nisab_value,
                                #             "currency": currency, # ضروري جداً
                                #             "status": "Calculated", # <--- هذا الحقل كان مفقوداً وهو سبب الخطأ
                                #             "is_nisab_met": is_nisab_met,
                                #             "message": msg
                                #         }

                                #         # G. حفظ السجل (فقط للمستخدمين المسجلين)
                                #         if frappe.session.user != 'Guest':
                                #             try:
                                #                 # نحفظ نسخة نظيفة من البيانات
                                #                 snapshot_details = {
                                #                     "amount": final_amount,
                                #                     "details": details,
                                #                     "input_source": work_data,
                                #                     "currency": currency,
                                #                     "is_nisab_met": is_nisab_met
                                #                 }

                                #                 doc = frappe.get_doc({
                                #                     "doctype": "Calculation Snapshot",
                                #                     "user": frappe.session.user,
                                #                     "zakat_type": code,
                                #                     "snapshot_data": json.dumps(snapshot_details, ensure_ascii=False),
                                #                     "source": "API",
                                #                     "created_at": now()
                                #                 })
                                #                 doc.insert(ignore_permissions=True)
                                                
                                                #                 # تحديث الـ ID بعد الحفظ الناجح
                                                #                 response_payload["snapshot_id"] = doc.name
                                                                
                                                                #             except Exception as e:
                                                                #                 frappe.log_error(f"Snapshot Error: {str(e)}")

                                                                #         return resp_success(response_payload)

                                                                #     except Exception as e:
                                                                #         frappe.log_error(frappe.get_traceback(), "Zakat Calculator Error")
                                                                #         return resp_error("System Error", 500)
                                                                    







# zakatpro_app/api/zakat.py

# import frappe
# from frappe.utils import flt, now, cstr
# import json

# # ------------------------------------------------------------------
# # Standard Response Helpers
# # ------------------------------------------------------------------

# def resp_success(data):
#     return {"status": "success", "data": data}

# def resp_error(msg, code=400):
#     frappe.response["http_status_code"] = code
#     return {"status": "error", "message": msg}

# def _safe_json_loads(val, default):
#     try:
#         if isinstance(val, str):
#             return json.loads(val)
#         return val if val is not None else default
#     except Exception:
#         return default

# # ------------------------------------------------------------------
# # Currency & Price
# # ------------------------------------------------------------------

# def get_default_currency():
#     return frappe.db.get_default("currency") or "YER"

# def get_latest_price(zakat_type_code: str):
#     """
#     يرجع (price, currency) من DocType: Price Source

#     IMPORTANT:
#     - حسب JSON عندك: Price Source.asset_type = Link to "Zakat Type"
#     - و Zakat Type عندك: autoname = field:code  => اسم السجل = الكود (مثل GOLD_21)
#     - لذلك البحث يكون filters={"asset_type": "GOLD_21"} (code)
#     """
#     code = cstr(zakat_type_code).strip().upper()
#     if not code:
#         return None, None

#     try:
#         record = frappe.get_all(
#             "Price Source",
#             filters={"asset_type": code},
#             fields=["value", "currency"],
#             order_by="effective_date desc, creation desc",
#             limit_page_length=1,
#             ignore_permissions=True
#         )
#         if not record:
#             return None, None

#         price = flt(record[0].get("value") or 0)
#         currency = record[0].get("currency") or get_default_currency()
#         return price, currency

#     except Exception:
#         frappe.log_error(frappe.get_traceback(), "get_latest_price error")
#         return None, None

# # ------------------------------------------------------------------
# # Display APIs
# # ------------------------------------------------------------------

# @frappe.whitelist(allow_guest=True)
# def zakat_types_list(active_only=True, **kwargs):
#     """
#     جلب قائمة أنواع الزكاة (للتطبيق)
#     """
#     try:
#         if isinstance(active_only, str):
#             active_only = active_only.lower() in ("1", "true", "yes")

#         filters = {}
#         if active_only:
#             filters["is_active"] = 1

#         types = frappe.get_all(
#             "Zakat Type",
#             filters=filters,
#             fields=[
#                 "code", "title", "description", "is_active",
#                 "input_schema", "asset_type", "calculation_mode", "unit",
#                 "threshold", "zakat_rate"
#             ],
#             order_by="idx asc, title asc",
#             ignore_permissions=True
#         )

#         for t in types:
#             t["input_schema"] = _safe_json_loads(t.get("input_schema") or "[]", [])

#         return resp_success({"types": types})

#     except Exception:
#         frappe.log_error(frappe.get_traceback(), "Zakat Type List Error")
#         return resp_error("Internal server error", 500)


# @frappe.whitelist(allow_guest=True)
# def zakat_type_get(code=None, **kwargs):
#     """
#     جلب تفاصيل نوع واحد
#     """
#     try:
#         code = cstr(code).strip().upper()
#         if not code:
#             return resp_error("code required", 422)

#         records = frappe.get_all(
#             "Zakat Type",
#             filters={"code": code},
#             fields=[
#                 "code", "title", "description", "is_active",
#                 "input_schema", "asset_type", "calculation_mode", "unit",
#                 "threshold", "zakat_rate"
#             ],
#             limit_page_length=1,
#             ignore_permissions=True
#         )

#         if not records:
#             return resp_error(f"Zakat Type '{code}' not found", 404)

#         doc = records[0]
#         schema = _safe_json_loads(doc.get("input_schema") or "[]", [])

#         return resp_success({
#             "code": doc.get("code"),
#             "title": doc.get("title"),
#             "description": doc.get("description"),
#             "is_active": doc.get("is_active"),
#             "asset_type": doc.get("asset_type"),
#             "calculation_mode": doc.get("calculation_mode"),
#             "unit": doc.get("unit"),
#             "threshold": flt(doc.get("threshold") or 0),
#             "zakat_rate": flt(doc.get("zakat_rate") or 0),
#             "input_schema": schema,
#         })

#     except Exception:
#         frappe.log_error(frappe.get_traceback(), "Zakat Type Get Error")
#         return resp_error("Internal server error", 500)

# # ------------------------------------------------------------------
# # Calculation API (NO LIVESTOCK)
# # ------------------------------------------------------------------

# @frappe.whitelist(allow_guest=True)
# def calculate(type=None, payload=None, **kwargs):
#     """
#     قواعد مهمة:
#     - لا يوجد أي أرقام شرعية ثابتة داخل الكود.
#     - threshold و zakat_rate دائمًا من جدول Zakat Type.
#     - الأسعار دائمًا من جدول Price Source (أو override اختياري من التطبيق).
#     - الأموال/التجارة/الأسهم تعتمد على GOLD_21 عبر:
#         nisab_value = threshold(جرام من DB) * price(GOLD_21 من Price Source)
#       (بدون 85 ثابت)
#     """
#     try:
#         # A) تجهيز البيانات
#         work_data = {}
#         if payload:
#             if isinstance(payload, str):
#                 work_data = _safe_json_loads(payload, {})
#             elif isinstance(payload, dict):
#                 work_data = payload.copy()
#             elif isinstance(payload, list) and len(payload) > 0 and isinstance(payload[0], dict):
#                 work_data = payload[0]

#         if kwargs:
#             for k, v in kwargs.items():
#                 if k not in ("cmd", "method", "ignore_permissions"):
#                     work_data[k] = v

#         raw_code = (type or work_data.get("type") or work_data.get("zakat_type") or "")
#         code = cstr(raw_code).strip().upper()  # ✅ لا scrub

#         # B) إذا ما أرسل كود رجّع القائمة
#         if not code:
#             return zakat_types_list()

#         # C) جلب نوع الزكاة من DB
#         zakat_type_doc = frappe.db.get_value(
#             "Zakat Type",
#             {"code": code},
#             ["code", "title", "asset_type", "calculation_mode", "threshold", "zakat_rate", "unit"],
#             as_dict=True
#         )
#         if not zakat_type_doc:
#             return resp_error(f"نوع الزكاة '{code}' غير موجود", 404)

#         mode = cstr(zakat_type_doc.get("calculation_mode") or "").strip()
#         unit = cstr(zakat_type_doc.get("unit") or "").strip()
#         db_threshold = flt(zakat_type_doc.get("threshold") or 0)
#         rate = flt(zakat_type_doc.get("zakat_rate") or 0)

#         # D) العملة + السعر
#         currency = cstr(work_data.get("currency") or get_default_currency())

#         # سعر النوع نفسه (إن احتجناه) من Price Source حسب code
#         price, price_currency = get_latest_price(code)
#         if price_currency:
#             currency = price_currency

#         # Override اختياري من التطبيق
#         agent_price = flt(work_data.get("current_price") or work_data.get("price") or 0)
#         if agent_price > 0:
#             price = agent_price

#         # E) قراءة إدخال المستخدم
#         val_input = flt(
#             work_data.get("weight")
#             or work_data.get("grams")
#             or work_data.get("amount")
#             or work_data.get("value")
#             or work_data.get("count")
#             or 0
#         )
#         if val_input < 0:
#             return resp_error("لا يسمح بالقيم السالبة", 422)

#         zakat_amount = 0.0
#         nisab_value = 0.0
#         total_value = 0.0
#         details = ""
#         is_nisab_met = False

#         # --------------------------------------------------------------
#         # 1) weight_based (ذهب/فضة/زروع... إلخ)
#         # --------------------------------------------------------------
#         if mode == "weight_based":
#             if not price or flt(price) <= 0:
#                 return resp_error(f"لا يوجد سعر لهذا النوع في جدول الأسعار (Price Source) للكود: {code}", 422)

#             total_value = val_input * flt(price)
#             nisab_value = db_threshold * flt(price)
#             is_nisab_met = (db_threshold <= 0) or (val_input >= db_threshold)

#             if is_nisab_met:
#                 zakat_amount = total_value * rate

#             details = json.dumps({
#                 "mode": mode,
#                 "unit": unit,
#                 "input_weight": val_input,
#                 "price_per_unit": flt(price),
#                 "threshold": db_threshold,
#                 "nisab_value": nisab_value,
#                 "rate": rate
#             }, ensure_ascii=False)

#         # --------------------------------------------------------------
#         # 2) fixed_rate / amount_based (مال/تجارة/أسهم... إلخ)
#         # --------------------------------------------------------------
#         elif mode in ("fixed_rate", "amount_based"):
#             total_value = val_input  # مبلغ بالعملة

#             # الأصل: النصاب = threshold من DB مباشرة (بالعملة)
#             nisab_value = db_threshold

#             # ✅ حالة الأموال/التجارة/الأسهم: تعتمد على GOLD_21
#             # بدون رقم ثابت: "جرامات النصاب" مخزنة في threshold داخل نوع CASH/TRADE/STOCK
#             # وسعر GOLD_21 من جدول Price Source
#             if code in ("CASH", "TRADE", "STOCK"):
#                 gold21_price, gold21_curr = get_latest_price("GOLD_21")
#                 if gold21_curr:
#                     currency = gold21_curr

#                 if not gold21_price or flt(gold21_price) <= 0:
#                     return resp_error("لا يوجد سعر GOLD_21 في جدول الأسعار (Price Source).", 422)

#                 nisab_value = db_threshold * flt(gold21_price)

#             is_nisab_met = (nisab_value <= 0) or (total_value >= nisab_value)

#             if is_nisab_met:
#                 zakat_amount = total_value * rate

#             details = json.dumps({
#                 "mode": mode,
#                 "unit": unit,
#                 "input_amount": val_input,
#                 "threshold": db_threshold,
#                 "nisab_value": nisab_value,
#                 "rate": rate,
#                 "nisab_ref": "GOLD_21" if code in ("CASH", "TRADE", "STOCK") else None
#             }, ensure_ascii=False)

#         # --------------------------------------------------------------
#         # 3) count_based (مثل الفطرة: السعر للفرد من Price Source)
#         # --------------------------------------------------------------
#         elif mode == "count_based":
#             if not price or flt(price) <= 0:
#                 return resp_error(f"لا يوجد سعر للوحدة لهذا النوع في جدول الأسعار (Price Source) للكود: {code}", 422)

#             count = val_input
#             total_value = count * flt(price)

#             # النصاب بالعدد من DB (عادة 0)
#             nisab_value = db_threshold
#             is_nisab_met = (db_threshold <= 0) or (count >= db_threshold)

#             if is_nisab_met:
#                 zakat_amount = total_value * rate

#             details = json.dumps({
#                 "mode": mode,
#                 "unit": unit,
#                 "count": count,
#                 "price_per_unit": flt(price),
#                 "threshold": db_threshold,
#                 "nisab_value": nisab_value,
#                 "rate": rate
#             }, ensure_ascii=False)

#         else:
#             return resp_error("Calculation mode غير مدعوم.", 422)

#         final_amount = round(flt(zakat_amount), 2)
#         msg = "تم الحساب بنجاح" if is_nisab_met else "لم يبلغ النصاب، لا زكاة واجبة."

#         response_payload = {
#             "snapshot_id": "",
#             "zakat_amount": final_amount,
#             "details": details,
#             "zakat_type": code,
#             "total_value": total_value,
#             "nisab_value": nisab_value,
#             "currency": currency,
#             "status": "Calculated",
#             "is_nisab_met": is_nisab_met,
#             "message": msg
#         }

#         # حفظ Snapshot للمستخدمين فقط
#         if frappe.session.user != "Guest":
#             try:
#                 snapshot_details = {
#                     "amount": final_amount,
#                     "details": details,
#                     "input_source": work_data,
#                     "currency": currency,
#                     "is_nisab_met": is_nisab_met
#                 }
#                 doc = frappe.get_doc({
#                     "doctype": "Calculation Snapshot",
#                     "user": frappe.session.user,
#                     "zakat_type": code,
#                     "snapshot_data": json.dumps(snapshot_details, ensure_ascii=False),
#                     "source": "API",
#                     "created_at": now()
#                 })
#                 doc.insert(ignore_permissions=True)
#                 response_payload["snapshot_id"] = doc.name
#             except Exception as e:
#                 frappe.log_error(f"Snapshot Error: {str(e)}")

#         return resp_success(response_payload)

#     except Exception:
#         frappe.log_error(frappe.get_traceback(), "Zakat Calculator Error")
#         return resp_error("System Error", 500)























# # zakatpro_app/api/zakat.py
# # zakatpro_app/api/zakat.py

# import frappe
# from frappe.utils import flt, now, cstr
# import json

# def resp_success(data):
#     return {"status": "success", "data": data}

# def resp_error(msg, code=400):
#     frappe.response["http_status_code"] = code
#     return {"status": "error", "message": msg}

# def _safe_json_loads(val, default):
#     try:
#         if isinstance(val, str):
#             return json.loads(val)
#         return val if val is not None else default
#     except Exception:
#         return default

# def get_default_currency():
#     return frappe.db.get_default("currency") or "YER"

# def get_latest_price(zakat_type_code: str):
#     code = cstr(zakat_type_code).strip().upper()
#     if not code:
#         return None, None

#     record = frappe.get_all(
#         "Price Source",
#         filters={"asset_type": code},  # Link إلى Zakat Type (name=code)
#         fields=["value", "currency"],
#         order_by="effective_date desc, creation desc",
#         limit_page_length=1,
#         ignore_permissions=True
#     )
#     if not record:
#         return None, None

#     price = flt(record[0].get("value") or 0)
#     currency = record[0].get("currency") or get_default_currency()
#     return price, currency


# @frappe.whitelist(allow_guest=True)
# def calculate(type=None, payload=None, **kwargs):
#     """
#     إضافات مهمة للتطبيق:
#     - يرجّع zakat_due_quantity + zakat_due_unit (مثل جرام ذهب لازم يخرجها)
#     - يرجّع zakat_due_value (قيمة الزكاة بالعملة) = zakat_amount
#     - يرجّع breakdown كـ dict بدل JSON نص
#     - details صار نص عربي مفهوم بدل JSON (عشان ما يطلع للمستخدم بالشكل القبيح)
#     """

#     try:
#         # ----------------------------
#         # A) تجهيز البيانات
#         # ----------------------------
#         work_data = {}
#         if payload:
#             if isinstance(payload, str):
#                 work_data = _safe_json_loads(payload, {})
#             elif isinstance(payload, dict):
#                 work_data = payload.copy()
#             elif isinstance(payload, list) and len(payload) > 0 and isinstance(payload[0], dict):
#                 work_data = payload[0]

#         if kwargs:
#             for k, v in kwargs.items():
#                 if k not in ("cmd", "method", "ignore_permissions"):
#                     work_data[k] = v

#         raw_code = (type or work_data.get("type") or work_data.get("zakat_type") or "")
#         code = cstr(raw_code).strip().upper()
#         if not code:
#             return resp_error("type required", 422)

#         # ----------------------------
#         # B) جلب نوع الزكاة
#         # ----------------------------
#         zakat_type_doc = frappe.db.get_value(
#             "Zakat Type",
#             {"code": code},
#             ["code", "title", "asset_type", "calculation_mode", "threshold", "zakat_rate", "unit"],
#             as_dict=True
#         )
#         if not zakat_type_doc:
#             return resp_error(f"نوع الزكاة '{code}' غير موجود", 404)

#         mode = cstr(zakat_type_doc.get("calculation_mode") or "").strip()
#         unit = cstr(zakat_type_doc.get("unit") or "").strip()  # Gram / Kg / Currency / Person ...
#         db_threshold = flt(zakat_type_doc.get("threshold") or 0)
#         rate = flt(zakat_type_doc.get("zakat_rate") or 0)

#         # ----------------------------
#         # C) العملة + السعر
#         # ----------------------------
#         currency = cstr(work_data.get("currency") or get_default_currency())

#         # سعر هذا النوع من Price Source (حسب code)
#         price, p_curr = get_latest_price(code)
#         if p_curr:
#             currency = p_curr

#         # override اختياري (لو التطبيق يرسل سعر)
#         agent_price = flt(work_data.get("current_price") or work_data.get("price") or 0)
#         if agent_price > 0:
#             price = agent_price

#         # ----------------------------
#         # D) قراءة إدخال المستخدم
#         # ----------------------------
#         val_input = flt(
#             work_data.get("weight")
#             or work_data.get("grams")
#             or work_data.get("amount")
#             or work_data.get("value")
#             or work_data.get("count")
#             or 0
#         )
#         if val_input < 0:
#             return resp_error("لا يسمح بالقيم السالبة", 422)

#         # ----------------------------
#         # E) الحساب
#         # ----------------------------
#         zakat_value = 0.0          # الزكاة بالعملة
#         total_value = 0.0
#         nisab_value = 0.0
#         is_nisab_met = False

#         zakat_due_quantity = None  # الزكاة “بالأصل” مثل: جرام/كيلو/عدد
#         zakat_due_unit = None

#         breakdown = {}

#         # 1) weight_based (ذهب/فضة/زروع/عسل...)
#         if mode == "weight_based":
#             if not price or flt(price) <= 0:
#                 return resp_error(f"لا يوجد سعر في Price Source للكود: {code}", 422)

#             total_value = val_input * flt(price)
#             nisab_value = db_threshold * flt(price)
#             is_nisab_met = (db_threshold <= 0) or (val_input >= db_threshold)

#             if is_nisab_met:
#                 zakat_value = total_value * rate
#                 # ✅ الزكاة “بالأصل” = الوزن * النسبة (بدون أي أرقام ثابتة)
#                 zakat_due_quantity = round(val_input * rate, 6)
#                 zakat_due_unit = unit or "unit"

#             breakdown = {
#                 "mode": mode,
#                 "input_quantity": val_input,
#                 "input_unit": unit,
#                 "price_per_unit": flt(price),
#                 "threshold_quantity": db_threshold,
#                 "nisab_value": nisab_value,
#                 "rate": rate,
#                 "zakat_due_quantity": zakat_due_quantity,
#                 "zakat_due_unit": zakat_due_unit,
#             }

#         # 2) fixed_rate / amount_based (مال/تجارة/أسهم/كريبتو...)
#         elif mode in ("fixed_rate", "amount_based"):
#             total_value = val_input  # مبلغ

#             # الافتراضي: النصاب = threshold (بالعملة) لو كان نوعك كذا
#             nisab_value = db_threshold

#             # ✅ الأموال/التجارة/الأسهم/الكريبتو تعتمد على GOLD_21 (بدون رقم 85 ثابت)
#             # لأن threshold داخل نوع CASH/TRADE/STOCK/CRYPTO مخزن كـ "جرامات ذهب 21"
#             if code in ("CASH", "TRADE", "STOCK", "CRYPTO"):
#                 gold21_price, gold21_curr = get_latest_price("GOLD_21")
#                 if gold21_curr:
#                     currency = gold21_curr
#                 if not gold21_price or flt(gold21_price) <= 0:
#                     return resp_error("لا يوجد سعر GOLD_21 في Price Source.", 422)

#                 nisab_value = db_threshold * flt(gold21_price)

#             is_nisab_met = (nisab_value <= 0) or (total_value >= nisab_value)
#             if is_nisab_met:
#                 zakat_value = total_value * rate

#             breakdown = {
#                 "mode": mode,
#                 "input_amount": val_input,
#                 "currency": currency,
#                 "threshold_quantity_or_amount": db_threshold,
#                 "nisab_value": nisab_value,
#                 "rate": rate,
#                 "nisab_ref": "GOLD_21" if code in ("CASH", "TRADE", "STOCK", "CRYPTO") else None,
#             }

#         # 3) count_based (مثل الفطرة: السعر للفرد من Price Source)
#         elif mode == "count_based":
#             if not price or flt(price) <= 0:
#                 return resp_error(f"لا يوجد سعر في Price Source للكود: {code}", 422)

#             count = val_input
#             total_value = count * flt(price)

#             nisab_value = db_threshold  # غالباً 0
#             is_nisab_met = (db_threshold <= 0) or (count >= db_threshold)

#             if is_nisab_met:
#                 zakat_value = total_value * rate
#                 # ✅ بالعدد (لو حبيت تعرض “كم فرد” أو “كم وحدة”)
#                 zakat_due_quantity = round(count * rate, 6)
#                 zakat_due_unit = unit or "unit"

#             breakdown = {
#                 "mode": mode,
#                 "count": count,
#                 "unit": unit,
#                 "price_per_unit": flt(price),
#                 "threshold": db_threshold,
#                 "nisab_value": nisab_value,
#                 "rate": rate,
#                 "zakat_due_quantity": zakat_due_quantity,
#                 "zakat_due_unit": zakat_due_unit,
#             }

#         else:
#             return resp_error("Calculation mode غير مدعوم.", 422)

#         final_value = round(flt(zakat_value), 2)
#         msg = "تم الحساب بنجاح" if is_nisab_met else "لم يبلغ النصاب، لا زكاة واجبة."

#         # ✅ details نص عربي مفهوم بدل JSON
#         details_text = ""
#         if mode == "weight_based" and is_nisab_met and zakat_due_quantity is not None:
#             details_text = f"الواجب إخراجه: {zakat_due_quantity} {zakat_due_unit}"
#         elif mode == "count_based" and is_nisab_met and zakat_due_quantity is not None:
#             details_text = f"الواجب إخراجه: {zakat_due_quantity} {zakat_due_unit}"
#         elif is_nisab_met:
#             details_text = "الزكاة واجبة"
#         else:
#             details_text = "لا زكاة (لم يبلغ النصاب)"

#         response_payload = {
#             "snapshot_id": "",
#             "zakat_amount": final_value,          # ✅ قيمة الزكاة بالعملة
#             "zakat_due_value": final_value,       # ✅ نفس القيمة (للتطبيق)
#             "zakat_due_quantity": zakat_due_quantity,  # ✅ مثل: جرام ذهب لازم يخرجها
#             "zakat_due_unit": zakat_due_unit,          # ✅ Gram / Kg / Person
#             "details": details_text,              # ✅ صار مفهوم بدل JSON
#             "breakdown": breakdown,               # ✅ كل التفاصيل structured (لو تبغاها)
#             "zakat_type": code,
#             "total_value": total_value,
#             "nisab_value": nisab_value,
#             "currency": currency,
#             "status": "Calculated",
#             "is_nisab_met": is_nisab_met,
#             "message": msg,
#         }

#         # حفظ Snapshot للمستخدمين فقط
#         if frappe.session.user != "Guest":
#             try:
#                 snapshot_details = {
#                     "amount": final_value,
#                     "details": details_text,
#                     "breakdown": breakdown,
#                     "input_source": work_data,
#                     "currency": currency,
#                     "is_nisab_met": is_nisab_met,
#                 }
#                 doc = frappe.get_doc({
#                     "doctype": "Calculation Snapshot",
#                     "user": frappe.session.user,
#                     "zakat_type": code,
#                     "snapshot_data": json.dumps(snapshot_details, ensure_ascii=False),
#                     "source": "API",
#                     "created_at": now(),
#                 })
#                 doc.insert(ignore_permissions=True)
#                 response_payload["snapshot_id"] = doc.name
#             except Exception as e:
#                 frappe.log_error(f"Snapshot Error: {str(e)}")

#         return resp_success(response_payload)

#     except Exception:
#         frappe.log_error(frappe.get_traceback(), "Zakat Calculator Error")
#         return resp_error("System Error", 500)



                                                                    




























# zakatpro_app/api/zakat.py

import json
import frappe
from frappe.utils import flt, now, cstr


# ------------------------------------------------------------------
# Standard Response Helpers
# ------------------------------------------------------------------

def resp_success(data):
    return {"status": "success", "data": data}


def resp_error(msg, code=400):
    frappe.response["http_status_code"] = code
    return {"status": "error", "message": msg}


def _safe_json_loads(val, default):
    try:
        if isinstance(val, str):
            return json.loads(val)
        return val if val is not None else default
    except Exception:
        return default


# ------------------------------------------------------------------
# Currency & Price
# ------------------------------------------------------------------

def get_default_currency():
    return frappe.db.get_default("currency") or "YER"


def get_latest_price(zakat_type_code: str):
    """
    يرجع (price, currency) من DocType: Price Source

    IMPORTANT:
    - Price Source.asset_type = Link إلى Zakat Type
    - و Zakat Type: autoname = field:code => name = code (مثل GOLD_21)
    - لذلك البحث: filters={"asset_type": "GOLD_21"}
    """
    code = cstr(zakat_type_code).strip().upper()
    if not code:
        return None, None

    try:
        record = frappe.get_all(
            "Price Source",
            filters={"asset_type": code},
            fields=["value", "currency"],
            order_by="effective_date desc, creation desc",
            limit_page_length=1,
            ignore_permissions=True
        )
        if not record:
            return None, None

        price = flt(record[0].get("value") or 0)
        currency = record[0].get("currency") or get_default_currency()
        return price, currency

    except Exception:
        frappe.log_error(frappe.get_traceback(), "get_latest_price error")
        return None, None


# ------------------------------------------------------------------
# Display APIs (اختياري لو التطبيق يحتاجها)
# ------------------------------------------------------------------

@frappe.whitelist(allow_guest=True)
def zakat_types_list(active_only=True, **kwargs):
    try:
        if isinstance(active_only, str):
            active_only = active_only.lower() in ("1", "true", "yes")

        filters = {}
        if active_only:
            filters["is_active"] = 1

        types = frappe.get_all(
            "Zakat Type",
            filters=filters,
            fields=[
                "code", "title", "description", "is_active",
                "input_schema", "asset_type", "calculation_mode", "unit",
                "threshold", "zakat_rate"
            ],
            order_by="idx asc, title asc",
            ignore_permissions=True
        )

        for t in types:
            t["input_schema"] = _safe_json_loads(t.get("input_schema") or "[]", [])

        return resp_success({"types": types})

    except Exception:
        frappe.log_error(frappe.get_traceback(), "Zakat Type List Error")
        return resp_error("Internal server error", 500)


@frappe.whitelist(allow_guest=True)
def zakat_type_get(code=None, **kwargs):
    try:
        code = cstr(code).strip().upper()
        if not code:
            return resp_error("code required", 422)

        records = frappe.get_all(
            "Zakat Type",
            filters={"code": code},
            fields=[
                "code", "title", "description", "is_active",
                "input_schema", "asset_type", "calculation_mode", "unit",
                "threshold", "zakat_rate"
            ],
            limit_page_length=1,
            ignore_permissions=True
        )

        if not records:
            return resp_error(f"Zakat Type '{code}' not found", 404)

        doc = records[0]
        schema = _safe_json_loads(doc.get("input_schema") or "[]", [])

        return resp_success({
            "code": doc.get("code"),
            "title": doc.get("title"),
            "description": doc.get("description"),
            "is_active": doc.get("is_active"),
            "asset_type": doc.get("asset_type"),
            "calculation_mode": doc.get("calculation_mode"),
            "unit": doc.get("unit"),
            "threshold": flt(doc.get("threshold") or 0),
            "zakat_rate": flt(doc.get("zakat_rate") or 0),
            "input_schema": schema,
        })

    except Exception:
        frappe.log_error(frappe.get_traceback(), "Zakat Type Get Error")
        return resp_error("Internal server error", 500)


# ------------------------------------------------------------------
# Calculation API (NO LIVESTOCK)
# ------------------------------------------------------------------

@frappe.whitelist(allow_guest=True)
def calculate(type=None, payload=None, **kwargs):
    """
    ✅ يرجّع دائمًا:
      - zakat_amount (قيمة الزكاة بالعملة)
      - zakat_due_value (نفس القيمة)
      - zakat_due_quantity + zakat_due_unit (كمية الزكاة من الأصل إن كانت وزن/عدد)
      - details نص عربي (مش JSON)
      - breakdown dict (للتفاصيل التقنية)

    ✅ قواعد النصاب:
      - weight_based: النصاب = threshold * price (نفس الأصل)
      - fixed_rate/amount_based:
            * CASH/TRADE/STOCK/CRYPTO: النصاب = threshold(جرام ذهب21 من DB) * price(GOLD_21)
            * غير ذلك: النصاب = threshold (قيمة مباشرة بالعملة)
      - count_based: يعتمد على price للوحدة + threshold بالعدد (غالبًا 0)
    """

    try:
        # ----------------------------
        # A) تجهيز البيانات
        # ----------------------------
        work_data = {}
        if payload:
            if isinstance(payload, str):
                work_data = _safe_json_loads(payload, {})
            elif isinstance(payload, dict):
                work_data = payload.copy()
            elif isinstance(payload, list) and len(payload) > 0 and isinstance(payload[0], dict):
                work_data = payload[0]

        if kwargs:
            for k, v in kwargs.items():
                if k not in ("cmd", "method", "ignore_permissions"):
                    work_data[k] = v

        raw_code = (type or work_data.get("type") or work_data.get("zakat_type") or "")
        code = cstr(raw_code).strip().upper()
        if not code:
            return resp_error("type required", 422)

        # ----------------------------
        # B) جلب نوع الزكاة
        # ----------------------------
        zakat_type_doc = frappe.db.get_value(
            "Zakat Type",
            {"code": code},
            ["code", "title", "asset_type", "calculation_mode", "threshold", "zakat_rate", "unit"],
            as_dict=True
        )
        if not zakat_type_doc:
            return resp_error(f"نوع الزكاة '{code}' غير موجود", 404)

        mode = cstr(zakat_type_doc.get("calculation_mode") or "").strip()
        unit = cstr(zakat_type_doc.get("unit") or "").strip()  # Gram / Kg / Currency / Person ...
        db_threshold = flt(zakat_type_doc.get("threshold") or 0)
        rate = flt(zakat_type_doc.get("zakat_rate") or 0)

        # ----------------------------
        # C) العملة + السعر
        # ----------------------------
        currency = cstr(work_data.get("currency") or get_default_currency())

        # سعر هذا النوع من Price Source (حسب code)
        price, p_curr = get_latest_price(code)
        if p_curr:
            currency = p_curr

        # override اختياري (لو التطبيق يرسل سعر)
        agent_price = flt(work_data.get("current_price") or work_data.get("price") or 0)
        if agent_price > 0:
            price = agent_price

        # ----------------------------
        # D) قراءة إدخال المستخدم
        # ----------------------------
        val_input = flt(
            work_data.get("weight")
            or work_data.get("grams")
            or work_data.get("amount")
            or work_data.get("value")
            or work_data.get("count")
            or 0
        )
        if val_input < 0:
            return resp_error("لا يسمح بالقيم السالبة", 422)

        # ----------------------------
        # E) الحساب
        # ----------------------------
        zakat_value = 0.0          # الزكاة بالعملة
        total_value = 0.0
        nisab_value = 0.0
        is_nisab_met = False

        zakat_due_quantity = None  # كمية الزكاة من الأصل (جرام/كيلو/عدد)
        zakat_due_unit = None

        breakdown = {}
        details_text = ""

        # --------------------------------------------------------------
        # 1) weight_based (ذهب/فضة/زروع/عسل...)
        # --------------------------------------------------------------
        if mode == "weight_based":
            if not price or flt(price) <= 0:
                return resp_error(f"لا يوجد سعر في Price Source للكود: {code}", 422)

            total_value = val_input * flt(price)
            nisab_value = db_threshold * flt(price)
            is_nisab_met = (db_threshold <= 0) or (val_input >= db_threshold)

            if is_nisab_met:
                zakat_value = total_value * rate
                zakat_due_quantity = round(val_input * rate, 6)   # ✅ الكمية من نفس الأصل
                zakat_due_unit = unit or "unit"
                details_text = f"الواجب إخراجه: {zakat_due_quantity} {zakat_due_unit}"
            else:
                details_text = "لا زكاة (لم يبلغ النصاب)"

            breakdown = {
                "mode": mode,
                "input_quantity": val_input,
                "input_unit": unit,
                "price_per_unit": flt(price),
                "threshold_quantity": db_threshold,
                "nisab_value": nisab_value,
                "rate": rate,
                "zakat_due_quantity": zakat_due_quantity,
                "zakat_due_unit": zakat_due_unit,
            }

        # --------------------------------------------------------------
        # 2) fixed_rate / amount_based (مال/تجارة/أسهم/كريبتو...)
        # --------------------------------------------------------------
        elif mode in ("fixed_rate", "amount_based"):
            total_value = val_input  # مبلغ بالعملة

            # الافتراضي: threshold قيمة مباشرة بالعملة
            nisab_value = db_threshold

            # ✅ CASH/TRADE/STOCK/CRYPTO: threshold = جرام ذهب 21 من DB
            if code in ("CASH", "TRADE", "STOCK", "CRYPTO"):
                gold21_price, gold21_curr = get_latest_price("GOLD_21")
                if gold21_curr:
                    currency = gold21_curr

                if not gold21_price or flt(gold21_price) <= 0:
                    return resp_error("لا يوجد سعر GOLD_21 في Price Source.", 422)

                nisab_value = db_threshold * flt(gold21_price)

            is_nisab_met = (nisab_value <= 0) or (total_value >= nisab_value)

            if is_nisab_met:
                zakat_value = total_value * rate
                details_text = "الزكاة واجبة"
            else:
                details_text = "لا زكاة (لم يبلغ النصاب)"

            breakdown = {
                "mode": mode,
                "input_amount": val_input,
                "currency": currency,
                "threshold_quantity_or_amount": db_threshold,
                "nisab_value": nisab_value,
                "rate": rate,
                "nisab_ref": "GOLD_21" if code in ("CASH", "TRADE", "STOCK", "CRYPTO") else None,
            }

        # --------------------------------------------------------------
        # 3) count_based (مثل الفطرة)
        # --------------------------------------------------------------
        elif mode == "count_based":
            if not price or flt(price) <= 0:
                return resp_error(f"لا يوجد سعر في Price Source للكود: {code}", 422)

            count = val_input
            total_value = count * flt(price)

            nisab_value = db_threshold  # غالبًا 0
            is_nisab_met = (db_threshold <= 0) or (count >= db_threshold)

            if is_nisab_met:
                zakat_value = total_value * rate
                zakat_due_quantity = round(count * rate, 6)  # لو تحب تعرض "كم وحدة"
                zakat_due_unit = unit or "unit"
                details_text = f"الواجب إخراجه: {zakat_due_quantity} {zakat_due_unit}"
            else:
                details_text = "لا زكاة (لم يبلغ النصاب)"

            breakdown = {
                "mode": mode,
                "count": count,
                "unit": unit,
                "price_per_unit": flt(price),
                "threshold": db_threshold,
                "nisab_value": nisab_value,
                "rate": rate,
                "zakat_due_quantity": zakat_due_quantity,
                "zakat_due_unit": zakat_due_unit,
            }

        else:
            return resp_error("Calculation mode غير مدعوم.", 422)

        final_value = round(flt(zakat_value), 2)
        msg = "تم الحساب بنجاح" if is_nisab_met else "لم يبلغ النصاب، لا زكاة واجبة."

        response_payload = {
            "snapshot_id": "",
            "zakat_amount": final_value,                 # قيمة الزكاة بالعملة
            "zakat_due_value": final_value,              # نفس القيمة (للتطبيق)
            "zakat_due_quantity": zakat_due_quantity,    # كمية الزكاة من الأصل (جرام/كيلو/عدد)
            "zakat_due_unit": zakat_due_unit,            # Gram / Kg / Person
            "details": details_text,                     # ✅ نص عربي مفهوم (مش JSON)
            "breakdown": breakdown,                      # ✅ تفاصيل تقنية structured
            "zakat_type": code,
            "total_value": total_value,
            "nisab_value": nisab_value,
            "currency": currency,
            "status": "Calculated",
            "is_nisab_met": is_nisab_met,
            "message": msg,
        }

        # حفظ Snapshot للمستخدمين فقط
        if frappe.session.user != "Guest":
            try:
                snapshot_details = {
                    "amount": final_value,
                    "details": details_text,
                    "breakdown": breakdown,
                    "input_source": work_data,
                    "currency": currency,
                    "is_nisab_met": is_nisab_met,
                }
                doc = frappe.get_doc({
                    "doctype": "Calculation Snapshot",
                    "user": frappe.session.user,
                    "zakat_type": code,
                    "snapshot_data": json.dumps(snapshot_details, ensure_ascii=False),
                    "source": "API",
                    "created_at": now(),
                })
                doc.insert(ignore_permissions=True)
                response_payload["snapshot_id"] = doc.name
            except Exception as e:
                frappe.log_error(f"Snapshot Error: {str(e)}")

        return resp_success(response_payload)

    except Exception:
        frappe.log_error(frappe.get_traceback(), "Zakat Calculator Error")
        return resp_error("System Error", 500)
