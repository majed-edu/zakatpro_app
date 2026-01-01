


# # للبوت فقط عشان يجلب النصاب 

# import frappe
# from frappe.utils import flt
# from .utils import resp_error, resp_success

# # لو تريدها بدون مفتاح (مثل ChatbotLog)، استخدم allow_guest=True
# @frappe.whitelist(allow_guest=True)
# def get_nisab(type=None, **kwargs):
#     code = (type or "").strip().upper()
#     if not code:
#         return resp_error("type required", 422)

#     # جلب نوع الزكاة من DB
#     zt = frappe.db.get_value(
#         "Zakat Type",
#         {"code": code},
#         ["code", "title", "asset_type", "calculation_mode", "threshold"],
#         as_dict=True
#     )
#     if not zt:
#         return resp_error(f"Zakat Type '{code}' not found", 404)

#     threshold = flt(zt.threshold or 0)

#     # سعر الأصل
#     # الذهب/الفضة/الزروع: نحتاج سعر
#     # النقد/الأسهم/التجارة: النصاب يعتمد على ذهب (85g)
#     def get_latest_price(asset_type):
#         rec = frappe.get_all(
#             "Price Source",
#             filters={"asset_type": asset_type},
#             fields=["value", "currency"],
#             order_by="effective_date desc, creation desc",
#             limit_page_length=1
#         )
#         if not rec:
#             return None, None
#         return flt(rec[0].value or 0), (rec[0].currency or "YER")

#     nisab_value = 0
#     currency = "YER"
#     nisab_note = ""

#     if zt.asset_type in ["cash", "trade", "stock"]:
#         gold_price, currency = get_latest_price("gold")
#         if not gold_price:
#             return resp_error("Gold price source missing", 422)
#         nisab_value = 85.0 * gold_price
#         nisab_note = "Nisab for cash/trade/stock is based on 85g of gold."
#         nisab_grams = 85.0
#     else:
#         price, currency = get_latest_price(zt.asset_type)
#         if not price:
#             return resp_error(f"Price source missing for asset: {zt.asset_type}", 422)
#         nisab_value = threshold * price
#         nisab_grams = threshold

#     return resp_success({
#         "type": zt.code,
#         "title": zt.title,
#         "asset_type": zt.asset_type,
#         "nisab_threshold": nisab_grams,
#         "nisab_value": nisab_value,
#         "currency": currency,
#         "note": nisab_note
#     })
