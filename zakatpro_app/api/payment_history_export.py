# import io
# import csv
# import frappe
# from frappe.utils.data import getdate
# from frappe.utils.file_manager import save_file
# from .utils import resp_error, resp_success
# from .auth_utils import require_api_key


# def _has_field(doctype: str, fieldname: str) -> bool:
#     try:
#         return frappe.get_meta(doctype).has_field(fieldname)
#     except Exception:
#         return False


# def _pick_date_field() -> str:
#     for f in ["paid_at", "payment_date", "modified", "creation", "valuation_date"]:
#         if f in ("modified", "creation") or _has_field("Zakat Record", f):
#             return f
#     return "modified"


# def _get_receipt_pdf_attach_fieldname():
#     meta = frappe.get_meta("Receipt")
#     for df in meta.fields:
#         if df.fieldtype == "Attach":
#             return df.fieldname
#     return None


# @frappe.whitelist()
# @require_api_key
# def payment_history_export(
#     zakat_type=None,
#     date_from=None,
#     date_to=None,
#     query=None,
#     max_rows=5000,
#     **kwargs
# ):
#     """
#     Export payments history to CSV and return file_url.
#     Uses Authorization: Token <api_key>:<api_secret>
#     """

#     try:
#         user = getattr(frappe.local, "request_user", None)
#         if not user or user == "Guest":
#             return resp_error("Unauthorized: missing or invalid API credentials", 401)

#         try:
#             max_rows = int(max_rows)
#         except Exception:
#             return resp_error("max_rows must be an integer", 422)

#         if max_rows < 1 or max_rows > 20000:
#             return resp_error("max_rows must be between 1 and 20000", 422)

#         # -----------------------------
#         # Build same filters as payment_history
#         # -----------------------------
#         filters = {"user": user}
#         if _has_field("Zakat Record", "status"):
#             # Including all possible statuses: Paid, Failed, Pending, etc.
#             filters["status"] = ["in", ["Paid", "Failed", "Pending", "Partial", "Cancelled"]]

#         if zakat_type and _has_field("Zakat Record", "zakat_type"):
#             filters["zakat_type"] = zakat_type

#         date_field = _pick_date_field()

#         df = dt = None
#         if date_from:
#             try:
#                 df = getdate(date_from)
#             except Exception:
#                 return resp_error("date_from must be YYYY-MM-DD", 422)

#         if date_to:
#             try:
#                 dt = getdate(date_to)
#             except Exception:
#                 return resp_error("date_to must be YYYY-MM-DD", 422)

#         if df and dt:
#             filters[date_field] = ["between", [df, dt]]
#         elif df:
#             filters[date_field] = [">=", df]
#         elif dt:
#             filters[date_field] = ["<=", dt]

#         or_filters = []
#         if query and str(query).strip():
#             q = str(query).strip()
#             if len(q) > 120:
#                 return resp_error("query is too long", 422)

#             for f in ["order_number", "name"]:
#                 if _has_field("Zakat Record", f):
#                     or_filters.append(["Zakat Record", f, "like", f"%{q}%"])

#         fields = ["name"]
#         for f in ["order_number", "zakat_amount", "status", "zakat_type"]:
#             if _has_field("Zakat Record", f):
#                 fields.append(f)
#         fields.append(date_field)

#         records = frappe.get_all(
#             "Zakat Record",
#             filters=filters,
#             or_filters=or_filters if or_filters else None,
#             fields=list(dict.fromkeys(fields)),
#             order_by=f"`{date_field}` desc",
#             limit_start=0,
#             limit_page_length=max_rows,
#         )

#         if not records:
#             return resp_error("No payments found to export", 404)

#         pdf_field = _get_receipt_pdf_attach_fieldname()

#         # -----------------------------
#         # Build CSV
#         # -----------------------------
#         output = io.StringIO()
#         writer = csv.writer(output)

#         writer.writerow([
#             "zakat_record_id",
#             "order_number",
#             "amount",
#             "status",
#             "zakat_type",
#             "date",
#             "receipt_id",
#             "receipt_number",
#             "pdf_url",
#         ])

#         for r in records:
#          rec_id = r.get("name")
#          receipt_name = frappe.db.get_value("Receipt", {"zakat_record": rec_id}, "name")

#     # تحقق إذا كان هناك إيصال مرتبط مع السجل الزكوي
#          if receipt_name:
#           receipt_number = frappe.db.get_value("Receipt", receipt_name, "receipt_number")
#           pdf_url = frappe.db.get_value("Receipt", receipt_name, _get_receipt_pdf_attach_fieldname())
#          else:
#            receipt_number = "No receipt"
#         pdf_url = "No pdf available"

#         writer.writerow([
#         rec_id,
#         r.get("order_number"),
#         r.get("zakat_amount"),
#         r.get("status"),
#         r.get("zakat_type"),
#         r.get(date_field),
#         receipt_name,
#         receipt_number,
#         pdf_url,
#         ])


#         csv_bytes = output.getvalue().encode("utf-8")
#         output.close()

#         # -----------------------------
#         # Save as File (private)
#         # -----------------------------
#         filename = f"payments-history-{frappe.generate_hash(length=10)}.csv"
#         file_doc = save_file(
#             fname=filename,
#             content=csv_bytes,
#             dt="User",
#             dn=user,
#             is_private=1
#         )

#         frappe.db.commit()

#         return resp_success(
#             {"file_name": filename, "file_url": file_doc.file_url},
#             "Payments history exported successfully"
#         )

#     except Exception:
#         err = frappe.log_error(frappe.get_traceback(), "Payment History Export Error")
#         ref = getattr(err, "name", None) or str(err)
#         return resp_error(f"Internal server error. Error ID: {ref}", 500)





import io
import csv
import frappe
from frappe.utils.data import getdate
from frappe.utils.file_manager import save_file
from .utils import resp_error, resp_success
from .auth_utils import require_api_key


def _has_field(doctype: str, fieldname: str) -> bool:
    try:
        return frappe.get_meta(doctype).has_field(fieldname)
    except Exception:
        return False


def _pick_date_field() -> str:
    for f in ["paid_at", "payment_date", "modified", "creation", "valuation_date"]:
        if f in ("modified", "creation") or _has_field("Zakat Record", f):
            return f
    return "modified"


def _get_receipt_pdf_attach_fieldname():
    meta = frappe.get_meta("Receipt")
    for df in meta.fields:
        if df.fieldtype == "Attach":
            return df.fieldname
    return None


@frappe.whitelist()
@require_api_key
def payment_history_export(
    zakat_type=None,
    date_from=None,
    date_to=None,
    query=None,
    max_rows=5000,
    **kwargs
):
    """
    Export payments history to CSV and return file_url.
    Uses Authorization: Token <api_key>:<api_secret>
    """

    try:
        user = getattr(frappe.local, "request_user", None)
        if not user or user == "Guest":
            return resp_error("Unauthorized: missing or invalid API credentials", 401)

        try:
            max_rows = int(max_rows)
        except Exception:
            return resp_error("max_rows must be an integer", 422)

        if max_rows < 1 or max_rows > 20000:
            return resp_error("max_rows must be between 1 and 20000", 422)

        # -----------------------------
        # Build filters
        # -----------------------------
        filters = {"user": user}
        if _has_field("Zakat Record", "status"):
            filters["status"] = ["in", ["Paid", "Failed", "Pending", "Partial", "Cancelled"]]

        if zakat_type and _has_field("Zakat Record", "zakat_type"):
            filters["zakat_type"] = zakat_type

        date_field = _pick_date_field()

        df = dt = None
        if date_from:
            try:
                df = getdate(date_from)
            except Exception:
                return resp_error("date_from must be YYYY-MM-DD", 422)

        if date_to:
            try:
                dt = getdate(date_to)
            except Exception:
                return resp_error("date_to must be YYYY-MM-DD", 422)

        if df and dt:
            filters[date_field] = ["between", [df, dt]]
        elif df:
            filters[date_field] = [">=", df]
        elif dt:
            filters[date_field] = ["<=", dt]

        or_filters = []
        if query and str(query).strip():
            q = str(query).strip()
            if len(q) > 120:
                return resp_error("query is too long", 422)

            for f in ["order_number", "name"]:
                if _has_field("Zakat Record", f):
                    or_filters.append(["Zakat Record", f, "like", f"%{q}%"])

        fields = ["name"]
        for f in ["order_number", "zakat_amount", "status", "zakat_type"]:
            if _has_field("Zakat Record", f):
                fields.append(f)
        fields.append(date_field)

        # Fetch Data
        records = frappe.get_all(
            "Zakat Record",
            filters=filters,
            or_filters=or_filters if or_filters else None,
            fields=list(dict.fromkeys(fields)),
            order_by=f"`{date_field}` desc",
            limit_start=0,
            limit_page_length=max_rows,
        )

        if not records:
            return resp_error("No payments found to export", 404)

        # Pre-fetch field name once for better performance
        pdf_field_name = _get_receipt_pdf_attach_fieldname()

        # -----------------------------
        # Build CSV
        # -----------------------------
        output = io.StringIO()
        writer = csv.writer(output)

        writer.writerow([
            "zakat_record_id",
            "order_number",
            "amount",
            "status",
            "zakat_type",
            "date",
            "receipt_id",
            "receipt_number",
            "pdf_url",
        ])

        for r in records:
            rec_id = r.get("name")
            
            # محاولة جلب الإيصال
            receipt_name = frappe.db.get_value("Receipt", {"zakat_record": rec_id}, "name")

            # القيم الافتراضية
            receipt_number = "No receipt"
            pdf_url = "No pdf available"

            # إذا وجدنا إيصال، نحدث القيم
            if receipt_name:
                receipt_number = frappe.db.get_value("Receipt", receipt_name, "receipt_number") or "N/A"
                
                # جلب رابط الـ PDF فقط إذا كان الحقل موجوداً في النظام
                if pdf_field_name:
                    file_path = frappe.db.get_value("Receipt", receipt_name, pdf_field_name)
                    if file_path:
                        # تأكد من أن الرابط نص صحيح
                        pdf_url = str(file_path)

            writer.writerow([
                rec_id,
                r.get("order_number"),
                r.get("zakat_amount"),
                r.get("status"),
                r.get("zakat_type"),
                r.get(date_field),
                receipt_name if receipt_name else "N/A",
                receipt_number,
                pdf_url,
            ])

        csv_bytes = output.getvalue().encode("utf-8")
        output.close()

        # -----------------------------
        # Save File
        # -----------------------------
        filename = f"payments-history-{frappe.generate_hash(length=10)}.csv"
        file_doc = save_file(
            fname=filename,
            content=csv_bytes,
            dt="User",
            dn=user,
            is_private=1
        )

        frappe.db.commit()

        return resp_success(
            {"file_name": filename, "file_url": file_doc.file_url},
            "Payments history exported successfully"
        )

    except Exception:
        err = frappe.log_error(frappe.get_traceback(), "Payment History Export Error")
        ref = getattr(err, "name", None) or str(err)
        return resp_error(f"Internal server error. Error ID: {ref}", 500)