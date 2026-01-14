








import frappe
from frappe import _
from frappe.utils import flt, now, cstr
import json

# دالة مساعدة للردود (Standard Response Helpers)
def resp_success(data):
    return {"status": "success", "data": data}

def resp_error(msg, code):
    frappe.response['http_status_code'] = code
    return {"status": "error", "message": msg}

# ------------------------------------------------------------------
# 1. دوال مساعدة ومنطق الأنعام (Helpers & Logic)
# ------------------------------------------------------------------

def get_default_currency():
    return frappe.db.get_default("currency") or "YER"

def get_latest_price(asset_type):
    # النقد والأسهم والتجارة لا يحتاجون لسعر تحويل من جدول الأسعار
    if not asset_type or asset_type in ['cash', 'trade', 'stock']:
        return 1.0, get_default_currency()

    try:
        # ignore_permissions=True ضروري جداً هنا ليتمكن الزائر من جلب السعر
        record = frappe.get_all(
            "Price Source",
            filters={"asset_type": asset_type},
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
        return 0.0, get_default_currency()

# --- منطق الأنعام (Yemen Law Tables) ---

def _sheep_due(count: int):
    if count < 40: return 0, "لا زكاة فيما دون الأربعين"
    if 40 <= count <= 120: return 1, "شاه واحدة"
    if 121 <= count <= 200: return 2, "شاتان"
    if 201 <= count <= 399: return 3, "ثلاث شياه"
    due = count // 100
    return due, f"{due} شاة (في كل 100 شاة واحدة)"

def _camel_due(count: int):
    if count < 5: return 0, "لا زكاة فيما دون الخمس"
    if 5 <= count <= 9: return 1, "شاه واحدة"
    if 10 <= count <= 14: return 2, "شاتان"
    if 15 <= count <= 19: return 3, "ثلاث شياه"
    if 20 <= count <= 24: return 4, "أربع شياه"
    if 25 <= count <= 35: return 1, "بنت مخاض"
    if 36 <= count <= 45: return 1, "بنت لبون"
    if 46 <= count <= 60: return 1, "حِقّة"
    if 61 <= count <= 75: return 1, "جذعة"
    if 76 <= count <= 90: return 2, "بنتا لبون"
    if 91 <= count <= 120: return 2, "حقتان"

    # خوارزمية ما بعد 120
    best = None 
    for h in range(0, (count // 50) + 1):
        for b in range(0, (count // 40) + 1):
            covered = (50 * h) + (40 * b)
            if covered == 0: continue
            if covered <= count:
                remainder = count - covered
                if remainder < 40:
                    units = h + b
                    cand = (units, h, b, covered, remainder)
                    if best is None or cand < best:
                        best = cand
    if not best:
        h = count // 50
        return h, f"{h} حِقّة (تقريباً)"
    
    units, h, b, covered, remainder = best
    parts = []
    if h: parts.append(f"{h} حِقّة")
    if b: parts.append(f"{b} بنت لبون")
    return units, " + ".join(parts) + f" (المتبقي {remainder})"

def _cow_due(count: int):
    if count < 30: return 0, "لا زكاة فيما دون الثلاثين"
    if 30 <= count <= 39: return 1, "تبيع"
    if 40 <= count <= 59: return 1, "مسنة"
    if 60 <= count <= 69: return 2, "تبيعان"
    if 70 <= count <= 79: return 2, "مسنة + تبيع"
    if 80 <= count <= 89: return 2, "مسنتان"
    if 90 <= count <= 99: return 3, "ثلاثة أتبعة"
    if 100 <= count <= 119: return 3, "مسنة + تبيعين"
    if count == 120: return 3, "ثلاث مسنات"

    best = None
    for musinnah in range(0, (count // 40) + 1):
        for tabi in range(0, (count // 30) + 1):
            covered = (40 * musinnah) + (30 * tabi)
            if covered == 0: continue
            if covered <= count:
                remainder = count - covered
                if remainder < 30:
                    units = musinnah + tabi
                    cand = (units, musinnah, tabi, covered, remainder)
                    if best is None or cand < best:
                        best = cand
    if not best:
        m = count // 40
        return m, f"{m} مسنة (تقريباً)"

    units, musinnah, tabi, covered, remainder = best
    parts = []
    if musinnah: parts.append(f"{musinnah} مسنة")
    if tabi: parts.append(f"{tabi} تبيع")
    return units, " + ".join(parts) + f" (المتبقي {remainder})"

def _livestock_due_by_code(code: str, count: int):
    c = (code or "").upper().strip()
    if c == "SHEEP": return _sheep_due(count)
    if c == "CAMEL": return _camel_due(count)
    if c == "COW": return _cow_due(count)
    return 0, "نوع الأنعام غير مدعوم"


# ------------------------------------------------------------------
# 2. واجهات جلب أنواع الزكاة (Display APIs)
# ------------------------------------------------------------------

@frappe.whitelist(allow_guest=True)
def zakat_types_list(active_only=True, **kwargs):
    """
    جلب قائمة أنواع الزكاة لملء القائمة المنسدلة في التطبيق
    """
    try:
        if isinstance(active_only, str):
            active_only = active_only.lower() in ("1", "true", "yes")

        filters = {}
        if active_only:
            # تأكد من اسم الحقل في الدوكتياب (هل هو is_active أم disabled؟)
            # سنفترض is_active=1 كما هو شائع، أو disabled=0
            # للكود المرسل سابقاً استخدمت is_active
            filters["is_active"] = 1 

        # === هام جداً للزوار ===
        types = frappe.get_all(
            "Zakat Type",
            filters=filters,
            fields=["code", "title", "description", "is_active", "input_schema", "asset_type"],
            order_by="idx asc, title asc",
            ignore_permissions=True  # يسمح للزوار بالقراءة
        )

        for t in types:
            try:
                t["input_schema"] = json.loads(t["input_schema"] or "[]")
            except Exception:
                t["input_schema"] = []

        return resp_success({"types": types})

    except Exception:
        frappe.log_error(frappe.get_traceback(), "Zakat Type List Error")
        return resp_error("Internal server error", 500)


@frappe.whitelist(allow_guest=True)
def zakat_type_get(code=None, **kwargs):
    """
    جلب تفاصيل نوع واحد
    """
    try:
        code = (code or "").strip()
        if not code:
            return resp_error("code required", 422)

        records = frappe.get_all(
            "Zakat Type",
            filters={"code": code},
            fields=["code", "title", "description", "is_active", "input_schema", "asset_type"],
            limit_page_length=1,
            ignore_permissions=True # يسمح للزوار بالقراءة
        )

        if not records:
            return resp_error(f"Zakat Type '{code}' not found", 404)

        doc = records[0]

        try:
            schema = json.loads(doc.input_schema or "[]")
        except Exception:
            schema = []

        return resp_success({
            "code": doc.code,
            "title": doc.title,
            "description": doc.description,
            "is_active": doc.is_active,
            "input_schema": schema,
        })

    except Exception:
        frappe.log_error(frappe.get_traceback(), "Zakat Type Get Error")
        return resp_error("Internal server error", 500)


# ------------------------------------------------------------------
# 3. محرك الحساب (Calculation API)
# ------------------------------------------------------------------

# ==================================================================
# 4. محرك الحساب (Calculation Engine)
# ==================================================================

@frappe.whitelist(allow_guest=True)
# تم إزالة rate_limit لأنه سبب المشاكل السابقة
def calculate(type=None, payload=None, **kwargs):
    try:
        # A. تجهيز البيانات
        work_data = {}
        if payload:
            if isinstance(payload, str):
                try: work_data = json.loads(payload)
                except: pass
            elif isinstance(payload, dict):
                work_data = payload.copy()
            elif isinstance(payload, list) and len(payload) > 0:
                work_data = payload[0]
        
        if kwargs:
            for k, v in kwargs.items():
                if k not in ['cmd', 'method', 'ignore_permissions']:
                    work_data[k] = v

        raw_code = (type or work_data.get("type") or work_data.get("zakat_type") or "")
        code = frappe.scrub(cstr(raw_code).strip())

        # B. إذا لم يرسل الكود، نعيد القائمة
        if not code:
            return zakat_types_list()

        # C. جلب نوع الزكاة
        zakat_type_doc = frappe.db.get_value(
            "Zakat Type", {"code": code},
            ["name", "title", "asset_type", "calculation_mode", "threshold", "zakat_rate"],
            as_dict=True
        )

        if not zakat_type_doc:
            return resp_error(f"نوع الزكاة '{code}' غير موجود", 404)

        # D. تحديد السعر والعملة
        agent_price = flt(work_data.get("gold_price") or work_data.get("current_price") or work_data.get("price") or 0)
        price = 0.0
        currency = get_default_currency() # قيمة افتراضية أولية

        if agent_price > 0 and zakat_type_doc.asset_type == 'gold':
             price = agent_price
             # نستخدم العملة المرسلة أو الافتراضية
             currency = cstr(work_data.get("currency") or currency)
        else:
             p_val, p_curr = get_latest_price(zakat_type_doc.asset_type)
             # إذا رجعت دالة السعر نتيجة، نعتمدها
             if p_curr: currency = p_curr
             
             if p_val and p_val > 0:
                 price = p_val
             elif zakat_type_doc.asset_type in ['minerals', 'cash', 'trade', 'stock']:
                 price = 1.0 
             else:
                 price = 1.0

        # E. المعادلات
        mode = zakat_type_doc.calculation_mode
        db_threshold = flt(zakat_type_doc.threshold or 0)
        rate = flt(zakat_type_doc.zakat_rate or 0)
        
        val_input = flt(work_data.get("weight") or work_data.get("grams") or work_data.get("amount") or work_data.get("value") or work_data.get("count") or 0)
        if val_input < 0: return resp_error("لا يسمح بالقيم السالبة", 422)

        zakat_amount = 0.0
        nisab_value = 0.0
        total_value = 0.0
        details = ""
        is_nisab_met = False

        # --- 1. بالوزن ---
        if mode == 'weight_based':
            total_value = val_input * price
            nisab_value = db_threshold * price
            if db_threshold == 0 or val_input >= db_threshold:
                zakat_amount = total_value * rate

        # --- 2. بالمبلغ ---
        elif mode in ['amount_based', 'fixed_rate']:
            total_value = val_input * price
            
            if db_threshold > 0:
                nisab_value = db_threshold * price # (افتراض أن النصاب مخزن كوحدة وليس كمال)
                # إذا كان النصاب مخزن كمال مباشرة في قاعدة البيانات، احذف (* price)
            
            # نصاب الأموال (85 جرام ذهب) إذا لم يحدد نصاب خاص
            if zakat_type_doc.asset_type in ['cash', 'trade', 'stock']:
                gp, _ = get_latest_price('gold')
                gold_p = agent_price if (agent_price > 0 and zakat_type_doc.asset_type != 'gold') else (gp or 0)
                nisab_value = 85.0 * flt(gold_p)
            elif db_threshold > 0 and zakat_type_doc.asset_type not in ['cash', 'trade', 'stock']:
                 nisab_value = db_threshold * price

            if total_value >= nisab_value:
                zakat_amount = total_value * rate

        # --- 3. بالعدد ---
        elif mode == 'count_based':
            total_value = val_input * price
            zakat_amount = total_value

        # --- 4. الأنعام ---
        elif mode == 'livestock_table':
            count = int(val_input)
            total_value = float(count)
            nisab_value = float(db_threshold) 
            
            due_units, det = _livestock_due_by_code(code, count)
            details = det
            
            if due_units == 0 and "لا زكاة" in det:
                 zakat_amount = 0.0
            else:
                 zakat_amount = float(due_units) * float(price)

        # النتائج النهائية
        final_amount = round(flt(zakat_amount), 2)
        
        if mode == 'livestock_table':
             is_nisab_met = (final_amount > 0)
        else:
             is_nisab_met = (total_value >= nisab_value)

        msg = "تم الحساب بنجاح" if is_nisab_met else "لم يبلغ النصاب، لا زكاة واجبة."

        # -----------------------------------------------------------------
        # F. تجهيز الرد (بما يطابق توقعات التطبيق تماماً)
        # -----------------------------------------------------------------
        # التصحيح: إضافة "status" و "snapshot_id" (حتى لو فارغ)
        response_payload = {
            "snapshot_id": "", # قيمة افتراضية للزوار لتجنب Missing Key Error
            "zakat_amount": final_amount,
            "details": details,
            "zakat_type": code,
            "total_value": total_value,
            "nisab_value": nisab_value,
            "currency": currency, # ضروري جداً
            "status": "Calculated", # <--- هذا الحقل كان مفقوداً وهو سبب الخطأ
            "is_nisab_met": is_nisab_met,
            "message": msg
        }

        # G. حفظ السجل (فقط للمستخدمين المسجلين)
        if frappe.session.user != 'Guest':
            try:
                # نحفظ نسخة نظيفة من البيانات
                snapshot_details = {
                    "amount": final_amount,
                    "details": details,
                    "input_source": work_data,
                    "currency": currency,
                    "is_nisab_met": is_nisab_met
                }

                doc = frappe.get_doc({
                    "doctype": "Calculation Snapshot",
                    "user": frappe.session.user,
                    "zakat_type": code,
                    "snapshot_data": json.dumps(snapshot_details, ensure_ascii=False),
                    "source": "API",
                    "created_at": now()
                })
                doc.insert(ignore_permissions=True)
                
                # تحديث الـ ID بعد الحفظ الناجح
                response_payload["snapshot_id"] = doc.name
                
            except Exception as e:
                frappe.log_error(f"Snapshot Error: {str(e)}")

        return resp_success(response_payload)

    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Zakat Calculator Error")
        return resp_error("System Error", 500)
# @frappe.whitelist(allow_guest=True)
# ##@require_api_key
# def calculate(type=None, payload=None, **kwargs):
#     try:
#         # ---------------------------------------------------------
#         # A. Authentication
#         # ---------------------------------------------------------
#         user = getattr(frappe.local, "request_user", None)
#         if not user:
#             if frappe.session.user != 'Guest':
#                 user = frappe.session.user
#             else:
#                 return resp_error("Unauthorized", 401)

#         # ---------------------------------------------------------
#         # B. Smart Data Normalization (الطبقة الجديدة المرنة)
#         # ---------------------------------------------------------
#         # نستخدم الدالة المساعدة لإنشاء 'work_data' نظيفة
#         work_data = normalize_payload(payload)
        
#         # دمج المتغيرات التي قد تأتي عبر الـ URL Query (kwargs)
#         if kwargs:
#             work_data.update(kwargs)

#         # الآن البحث عن النوع (Type) أصبح سهلاً وآمناً
#         # نبحث في 'type' أو 'zakat_type' أو حتى المتغير الممرر للدالة
#         code = (type or work_data.get("type") or work_data.get("zakat_type") or "").strip()

#         if not code:
#             # رسالة خطأ ذكية تخبرك ماذا استلمت بالضبط لتسهيل التصحيح
#             received_keys = list(work_data.keys())
#             return resp_error(f"Zakat type code is required. Identified keys: {received_keys}", 422)

#         # ---------------------------------------------------------
#         # C. Get Rules form DB
#         # ---------------------------------------------------------
#         zakat_type_doc = frappe.db.get_value(
#             "Zakat Type",
#             {"code": code},
#             ["name", "title", "asset_type", "calculation_mode", "threshold", "zakat_rate"],
#             as_dict=True
#         )

#         if not zakat_type_doc:
#             return resp_error(f"Zakat Type '{code}' not found", 404)

#         # ---------------------------------------------------------
#         # D. Get Market Price (Enhanced)
#         # ---------------------------------------------------------
#         # ميزة جديدة: نقبل السعر القادم من الوكيل الذكي إذا وجد
#         agent_price = flt(work_data.get("gold_price") or work_data.get("current_price") or work_data.get("price") or 0)
        
#         price = 0.0
#         currency = get_default_currency()

#         if agent_price > 0 and zakat_type_doc.asset_type == 'gold':
#              # إذا أرسل الوكيل سعراً للذهب، نعتمده (لأنه قد يكون حياً لحظياً)
#              price = agent_price
#              currency = work_data.get("currency") or get_default_currency()
#         else:
#              # وإلا نعتمد على قاعدة البيانات
#              db_price, db_currency = get_latest_price(zakat_type_doc.asset_type)
#              if db_price is not None:
#                  price = db_price
#                  currency = db_currency
#              elif zakat_type_doc.asset_type in ['minerals', 'cash']: # Cash usually 1
#                  price = 1.0

#         if price == 0 and zakat_type_doc.asset_type not in ['cash', 'trade', 'stock', 'minerals']:
#              # إذا فشلنا في العثور على سعر لأصل يحتاج تسعير (مثل الذهب/الفضة)
#              return resp_error(f"Price source missing for asset: {zakat_type_doc.asset_type}", 422)

#         # ---------------------------------------------------------
#         # E. The Calculation Logic (Using Clean 'work_data')
#         # ---------------------------------------------------------
#         mode = zakat_type_doc.calculation_mode
#         db_threshold = flt(zakat_type_doc.threshold or 0)
#         rate = flt(zakat_type_doc.zakat_rate or 0)

#         zakat_amount = 0.0
#         nisab_value = 0.0
#         total_value = 0.0
#         livestock_due_details = "" 

#         # === 1. Weight Based ===
#         if mode == 'weight_based':
#             # نبحث عن weight أو grams أو value
#             weight = flt(work_data.get("weight") or work_data.get("grams") or work_data.get("value") or 0)
#             if weight < 0: return resp_error("Weight cannot be negative", 422)
            
#             total_value = weight * price
#             nisab_value = db_threshold * price
#             if db_threshold == 0 or weight >= db_threshold:
#                 zakat_amount = total_value * rate

#         # === 2. Amount Based ===
#         elif mode == 'amount_based' or mode == 'fixed_rate':
#             amount = flt(work_data.get("amount") or work_data.get("value") or work_data.get("money") or 0)
#             if amount < 0: return resp_error("Amount cannot be negative", 422)
            
#             total_value = amount * price 
            
#             # منطق النصاب الذكي
#             if db_threshold > 0:
#                 nisab_value = db_threshold # نصاب ثابت
#             elif zakat_type_doc.asset_type in ['cash', 'trade', 'stock']:
#                 # نصاب المال = 85 جرام ذهب
#                 # نحاول استخدام سعر الذهب القادم من الوكيل أولاً
#                 gp = agent_price if agent_price > 0 else get_latest_price('gold')[0]
#                 nisab_value = 85.0 * flt(gp or 0)
#             else:
#                 nisab_value = db_threshold * price
            
#             if total_value >= nisab_value:
#                 zakat_amount = total_value * rate

#         # === 3. Count Based ===
#         elif mode == 'count_based':
#             count = flt(work_data.get("count") or work_data.get("number") or 0)
#             total_value = count * price
#             nisab_value = 0
#             zakat_amount = total_value

#         # === 4. Livestock (الأنعام) ===
#         elif mode == 'livestock_table':
#             # المرونة: نقبل "count" أو "number" أو "head_count"
#             count_val = work_data.get("count") or work_data.get("number") or work_data.get("quantity") or 0
#             count = int(flt(count_val))
            
#             if count < 0: return resp_error("Count cannot be negative", 422)
#             total_value = float(count)
#             nisab_value = float(db_threshold or 0) 
            
#             due_units, details = _livestock_due_by_code(code, count)
            
#             # التحقق من بلوغ النصاب فعلياً (إذا عادت 0 وحدة وكانت التفاصيل تقول لا زكاة)
#             if due_units == 0 and "لا زكاة" in details:
#                  zakat_amount = 0.0
#                  livestock_due_details = details
#             else:
#                 livestock_due_details = details 
#                 zakat_amount = float(due_units) * float(price or 0)

#         else:
#             return resp_error(f"Calculation mode '{mode}' is not implemented", 501)

#         # ---------------------------------------------------------
#         # F. Output & Snapshot
#         # ---------------------------------------------------------
#         final_amount = round(float(zakat_amount or 0), 2)
        
#         # تحديد حالة النصاب بدقة
#         if mode == 'livestock_table':
#              is_nisab_met = (final_amount > 0 or (count >= nisab_value and nisab_value > 0))
#         else:
#              is_nisab_met = (total_value >= nisab_value)

#         msg = "تم الحساب بنجاح" if is_nisab_met else "لم يبلغ النصاب، لا زكاة واجبة."

#         snapshot_details = {
#             "amount": final_amount,
#             "details": livestock_due_details,
#             "input_source": work_data, # نحفظ البيانات المنظفة
#             "raw_payload": payload,    # نحفظ البيانات الأصلية للمقارنة
#             "currency": currency,
#             "is_nisab_met": is_nisab_met,
#             "total_value": total_value,
#             "nisab_value": nisab_value
#         }

#         doc = frappe.get_doc({
#             "doctype": "Calculation Snapshot",
#             "user": user,
#             "zakat_type": code,
#             "snapshot_data": json.dumps(snapshot_details, ensure_ascii=False),
#             "source": "API/Agent",
#             "created_at": now()
#         })
#         doc.insert(ignore_permissions=True)
        
#         return resp_success({
#             "snapshot_id": doc.name,
#             "zakat_amount": final_amount,
#             "details": livestock_due_details if livestock_due_details else "",
#             "zakat_type": code,
#             "total_value": total_value,
#             "nisab_value": nisab_value,
#             "currency": currency,
#             "status": "Calculated", 
#             "is_nisab_met": is_nisab_met,
#             "message": msg
#         })

#     except Exception as e:
#         frappe.log_error(frappe.get_traceback(), "Zakat Calculator Engine Error")
#         return resp_error(f"Calculation Error: {str(e)}", 500)
