



import frappe
from typing import Optional, Dict, Any
from datetime import datetime

from frappe.utils import now, fmt_money
from frappe.utils.pdf import get_pdf
from frappe.utils.file_manager import save_file
from frappe.utils.data import escape_html

from .utils import resp_error, resp_success
from .auth_utils import require_api_key


# --------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------

def _lower(v) -> str:
    return str(v or "").strip().lower()


def _is_paid(status_value) -> bool:
    return _lower(status_value) == "paid"


def _get_receipt_pdf_attach_fieldname() -> Optional[str]:
    """
    Receipt DocType في مشروعك يحتوي Attach اسمه pdf_file.
    نكتشفه ديناميكيًا (أول Attach) لتفادي hardcode.
    """
    meta = frappe.get_meta("Receipt")
    for df in meta.fields:
        if df.fieldtype == "Attach":
            return df.fieldname
    return None

def _format_currency(value):
    try:
        return "{:,.2f}".format(float(value))
    except:
        return str(value)

def _build_items_table_html(zakat_doc) -> str:
    """
    بناء جدول HTML للتفاصيل بناءً على ما إذا كانت الزكاة مختلطة أم مفردة
    """
    items = zakat_doc.get("items") or []
    
    # السيناريو 1: سلة مختلطة (يوجد بنود في الجدول الفرعي)
    if items:
        rows_html = ""
        for item in items:
            z_type = escape_html(str(item.zakat_type or "عام"))
            desc = escape_html(str(item.description or item.item_name or "-"))
            amt = _format_currency(item.amount)
            
            rows_html += f"""
            <tr>
                <td style="padding: 10px 5px; border-bottom: 1px solid #f0f0f0; color: #2d3436;">{z_type}</td>
                <td style="padding: 10px 5px; border-bottom: 1px solid #f0f0f0; color: #636e72; font-size: 11px;">{desc}</td>
                <td style="padding: 10px 5px; border-bottom: 1px solid #f0f0f0; text-align: left; font-weight: bold; color: #009688;">{amt}</td>
            </tr>
            """
            
        return f"""
        <div style="margin-top: 20px;">
            <h3 style="font-size: 12px; color: #b2bec3; margin-bottom: 8px; border-bottom: 2px solid #f1c40f; display: inline-block; padding-bottom: 2px;">تفاصيل بنود الزكاة</h3>
            <table style="width: 100%; border-collapse: collapse; font-size: 12px;">
                <thead>
                    <tr style="background-color: #f9f9f9;">
                        <th style="text-align: right; padding: 8px; color: #b2bec3; font-weight: 600; width: 25%;">النوع</th>
                        <th style="text-align: right; padding: 8px; color: #b2bec3; font-weight: 600; width: 50%;">الوصف</th>
                        <th style="text-align: left; padding: 8px; color: #b2bec3; font-weight: 600; width: 25%;">المبلغ (ر.ي)</th>
                    </tr>
                </thead>
                <tbody>
                    {rows_html}
                </tbody>
            </table>
        </div>
        """

    # السيناريو 2: زكاة مفردة (سجلات قديمة أو نوع واحد بدون جدول)
    else:
        z_type = escape_html(str(zakat_doc.get("zakat_type") or "عام"))
        return f"""
        <div style="margin-top: 15px;">
            <table style="width: 100%;">
                <tr>
                    <td class="label-col">نوع الزكاة</td>
                    <td class="value-col">{z_type}</td>
                </tr>
            </table>
        </div>
        """

def _build_receipt_html(receipt, zakat, user: str) -> str:
    receipt_no = getattr(receipt, "receipt_number", None) or receipt.name
    order_no = getattr(zakat, "order_number", None) or ""
    amount_val = getattr(receipt, "amount", 0)
    amount_str = _format_currency(amount_val)
    created_at = getattr(receipt, "created_at", None) or now()
    
    # توليد جدول التفاصيل ديناميكياً
    details_html = _build_items_table_html(zakat)

    return f"""
    <!DOCTYPE html>
    <html lang="ar" dir="rtl">
    <head>
        <meta charset="utf-8"/>
        <link rel="preconnect" href="https://fonts.googleapis.com">
        <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
        <link href="https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;900&display=swap" rel="stylesheet">
        
        <style>
            @page {{
                size: A4;
                margin: 0;
            }}
            * {{ box-sizing: border-box; }}

            html, body {{
                margin: 0; padding: 0;
                width: 100%; height: 100%;
                font-family: 'Cairo', sans-serif;
                background-color: #f4f6f9;
                -webkit-print-color-adjust: exact;
            }}

            .page-container {{
                width: 100%; min-height: 100vh;
                display: flex; justify-content: center; align-items: center;
                padding: 20px;
            }}
            
            .card {{
                width: 100%; max-width: 650px;
                background-color: #ffffff;
                border-radius: 20px;
                border: 1px solid #eaeaea;
                overflow: hidden;
                page-break-inside: avoid; 
                break-inside: avoid;
            }}
            
            /* --- الهيدر والآيقونة الجديدة --- */
            .header {{
                background-color: #fcfcfc;
                padding: 30px 20px 15px;
                text-align: center;
                border-bottom: 1px solid #f0f0f0;
            }}
            
            .icon-circle {{
                width: 60px; height: 60px;
                /* التدرج اللوني: أخضر ممزوج بذهبي */
                background: linear-gradient(135deg, #27ae60 0%, #f1c40f 100%);
                color: #ffffff;
                border-radius: 50%;
                line-height: 60px;
                font-size: 32px;
                margin: 0 auto 15px;
                display: block;
                text-align: center;
                box-shadow: 0 4px 10px rgba(39, 174, 96, 0.2);
            }}

            .header h1 {{
                margin: 0; color: #2D3436;
                font-size: 24px; font-weight: 800;
            }}
            .header p {{
                margin: 5px 0 0; color: #636e72; font-size: 13px;
            }}

            /* --- المبلغ --- */
            .amount-section {{
                text-align: center; padding: 25px 20px;
                background-color: rgba(241, 196, 15, 0.05); /* خلفية ذهبية خفيفة جدا */
            }}
            .amount-label {{
                font-size: 12px; color: #b2bec3; font-weight: 600;
                margin-bottom: 5px; display: block;
            }}
            .amount-number {{
                font-size: 42px; font-weight: 900;
                color: #27ae60; /* أخضر غامق للأرقام */
                font-family: 'Cairo', sans-serif;
            }}
            .currency {{
                font-size: 18px; font-weight: bold; color: #f39c12; /* العملة ذهبية */
            }}

            /* --- التفاصيل --- */
            .details {{ padding: 20px 30px; }}
            
            table {{ width: 100%; border-collapse: collapse; }}
            td {{ padding: 6px 0; vertical-align: top; }}
            
            .label-col {{
                width: 100px; color: #b2bec3; font-size: 11px;
                font-weight: 600; padding-top: 4px;
            }}
            .value-col {{
                text-align: left; font-weight: 700; color: #2d3436;
                font-size: 12px; word-wrap: break-word; max-width: 300px;
            }}
            
            .break-text {{
                word-break: break-all;
                font-family: 'Courier New', monospace;
                direction: ltr; display: inline-block;
            }}

            .divider {{
                border-top: 1px dashed #dfe6e9; margin: 15px 0;
            }}

            /* --- الصندوق الرمادي --- */
            .record-box {{
                background-color: #F9FAFB;
                border: 1px solid #edf2f7;
                border-radius: 10px;
                padding: 12px;
                margin-top: 5px;
            }}
            .record-label {{
                font-size: 10px; color: #b2bec3; margin-bottom: 4px; display: block;
            }}
            .record-value {{
                font-family: 'Courier New', monospace;
                font-size: 12px; color: #2d3436;
                font-weight: 700; word-break: break-all;
                line-height: 1.4; text-align: center;
            }}

            .footer {{
                text-align: center; padding: 15px;
                background-color: #fafafa;
                border-top: 1px solid #f0f0f0;
                font-size: 10px; color: #b2bec3;
            }}
        </style>
    </head>
    <body>

        <div class="page-container">
            <div class="card">
                <div class="header">
                    <div class="icon-circle">✔</div>
                    <h1>إيصال عملية ناجحة</h1>
                    <p>تم توثيق زكاتكم وإصدار الإيصال رسمياً</p>
                </div>

                <div class="amount-section">
                    <span class="amount-label">المبلغ الإجمالي المدفوع</span>
                    <div>
                        <span class="amount-number">{amount_str}</span>
                        <span class="currency"> ر.ي</span>
                    </div>
                </div>

                <div class="details">
                    <table>
                        <tr>
                            <td class="label-col">رقم الإيصال</td>
                            <td class="value-col">
                                <span class="break-text">#{escape_html(str(receipt_no))}</span>
                            </td>
                        </tr>
                        <tr>
                            <td class="label-col">رقم الطلب</td>
                            <td class="value-col">
                                <span class="break-text">#{escape_html(str(order_no))}</span>
                            </td>
                        </tr>
                    </table>

                    {details_html}

                    <div class="divider"></div>

                    <div class="record-box">
                        <span class="record-label">الرقم المرجعي للسجل / المعاملة</span>
                        <div class="record-value">{escape_html(str(zakat.name))}</div>
                    </div>

                    <div class="divider"></div>

                    <table>
                        <tr>
                            <td class="label-col">تاريخ العملية</td>
                            <td class="value-col" style="direction: ltr; text-align: left;">{escape_html(str(created_at))}</td>
                        </tr>
                        <tr>
                            <td class="label-col">المستخدم</td>
                            <td class="value-col">{escape_html(str(user))}</td>
                        </tr>
                    </table>
                </div>

                <div class="footer">
                    <p>هذا مستند إلكتروني رسمي ومعتمد من نظام الزكاة</p>
                    <p style="margin-top:4px;">تاريخ الطباعة: {datetime.now().strftime('%Y-%m-%d')}</p>
                </div>
            </div>
        </div>

    </body>
    </html>
    """
def _ensure_receipt_pdf(receipt, zakat, user: str) -> Dict[str, Any]:
    """
    Generate + attach PDF to Receipt if not already attached.
    Returns {"pdf_url": "...", "pdf_field": "..."}.
    Raises frappe.ValidationError برسالة واضحة (ترجع 422).
    """
    pdf_field = _get_receipt_pdf_attach_fieldname()
    if not pdf_field:
        raise frappe.ValidationError(
            "Receipt DocType is missing an Attach field to store the PDF (expected: pdf_file)."
        )

    existing_url = receipt.get(pdf_field)
    if existing_url:
        return {"pdf_url": existing_url, "pdf_field": pdf_field}

    # استدعاء دالة HTML التي تم تعريفها في الجزء الأول
    html = _build_receipt_html(receipt, zakat, user)

    try:
        pdf_bytes = get_pdf(html)
    except Exception as e:
        raise frappe.ValidationError(f"PDF generation failed: {type(e).__name__}: {str(e)}")

    try:
        file_name = f"Zakat-Receipt-{receipt.name}.pdf"
        file_doc = save_file(
            fname=file_name,
            content=pdf_bytes,
            dt="Receipt",
            dn=receipt.name,
            is_private=0
        )
    except Exception as e:
        raise frappe.ValidationError(f"Saving PDF file failed: {type(e).__name__}: {str(e)}")

    receipt.db_set(pdf_field, file_doc.file_url, update_modified=True)
    return {"pdf_url": file_doc.file_url, "pdf_field": pdf_field}


# --------------------------------------------------------------------
# New API: Get Receipt (safe alternative to frappe.client.get)
# --------------------------------------------------------------------

@frappe.whitelist()
@require_api_key
def get_receipt(receipt_id=None, **kwargs):
    """
    Safe receipt getter for mobile/app usage.
    - Auth via API Key/Secret
    - Ownership check (Receipt.user == request_user)
    - Returns only allowed fields (no frappe.client.get permission dependency)
    """

    try:
        user = getattr(frappe.local, "request_user", None)
        if not user or user == "Guest":
            return resp_error("Unauthorized: missing or invalid API credentials", 401)

        if not receipt_id or not str(receipt_id).strip():
            return resp_error("receipt_id is required", 422)

        receipt_id = str(receipt_id).strip()

        try:
            receipt = frappe.get_doc("Receipt", receipt_id)
        except frappe.DoesNotExistError:
            return resp_error(f"Receipt not found: {receipt_id}", 404)

        if getattr(receipt, "user", None) != user:
            return resp_error("You are not allowed to access this receipt", 403)

        pdf_field = _get_receipt_pdf_attach_fieldname() or "pdf_file"
        pdf_url = receipt.get(pdf_field) if hasattr(receipt, "get") else None

        return resp_success(
            {
                "receipt_id": receipt.name,
                "receipt_number": getattr(receipt, "receipt_number", None),
                "zakat_record_id": getattr(receipt, "zakat_record", None),
                "amount": getattr(receipt, "amount", None),
                "created_at": getattr(receipt, "created_at", None),
                "pdf_url": pdf_url,
                "pdf_field": pdf_field,
            },
            "Receipt loaded successfully"
        )

    except frappe.AuthenticationError:
        return resp_error("Unauthorized: invalid API credentials", 401)
    except frappe.PermissionError:
        return resp_error("Permission denied", 403)
    except Exception:
        err = frappe.log_error(frappe.get_traceback(), "Get Receipt Error")
        ref = getattr(err, "name", None) or str(err)
        return resp_error(f"Internal server error. Error ID: {ref}", 500)


# --------------------------------------------------------------------
# Main API
# --------------------------------------------------------------------

@frappe.whitelist()
@require_api_key
def generate_zakat_receipt(zakat_record_id=None, **kwargs):
    """
    Generate official Receipt + PDF.
    Rules:
      - Auth via API Key/Secret
      - Must own the Zakat Record
      - Zakat Record must be Paid
      - Idempotent: existing Receipt/PDF will be returned
    """

    try:
        user = getattr(frappe.local, "request_user", None)
        if not user or user == "Guest":
            return resp_error("Unauthorized: missing or invalid API credentials", 401)

        if not zakat_record_id or not str(zakat_record_id).strip():
            return resp_error("zakat_record_id is required", 422)
        zakat_record_id = str(zakat_record_id).strip()

        try:
            zakat = frappe.get_doc("Zakat Record", zakat_record_id)
        except frappe.DoesNotExistError:
            return resp_error(f"Zakat Record not found: {zakat_record_id}", 404)

        zakat_user = getattr(zakat, "user", None)
        if not zakat_user:
            return resp_error("Zakat Record is missing user field; cannot verify ownership", 500)
        if zakat_user != user:
            return resp_error("You are not allowed to access this Zakat Record", 403)

        if not _is_paid(getattr(zakat, "status", None)):
            return resp_error("Zakat must be fully paid before generating receipt", 422)

        # idempotent receipt
        receipt_name = frappe.db.get_value("Receipt", {"zakat_record": zakat.name}, "name")
        if receipt_name:
            receipt = frappe.get_doc("Receipt", receipt_name)
        else:
            order_number = getattr(zakat, "order_number", None) or zakat.name
            
            # محاولة قراءة المبلغ (يدعم التسميتين لتجنب الأخطاء)
            amount = zakat.get("zakat_amount") or zakat.get("amount")

            if amount is None:
                return resp_error("Zakat Record is missing amount; cannot issue receipt", 500)

            try:
                amount = float(amount)
            except Exception:
                return resp_error("Invalid amount in Zakat Record; must be a number", 500)

            if amount <= 0:
                return resp_error("Invalid amount in Zakat Record; must be greater than 0", 422)

            # Receipt DocType autoname = receipt_number (unique/reqd)
            receipt_number = f"RCT-{order_number}".strip()
            if receipt_number == "RCT-":
                return resp_error("Cannot generate receipt_number (order_number is empty)", 500)

            payload = {
                "doctype": "Receipt",
                "receipt_number": receipt_number,
                "zakat_record": zakat.name,
                "user": user,
                "amount": amount,
                "breakdown": "[]", # نبقيها فارغة لأن التفاصيل موجودة في السجل الأصلي
                "created_at": now(),
            }

            try:
                receipt = frappe.get_doc(payload)
                receipt.insert(ignore_permissions=True)
            except frappe.UniqueValidationError:
                # race condition: رجّع الموجود
                receipt_name = frappe.db.get_value("Receipt", {"zakat_record": zakat.name}, "name")
                if not receipt_name:
                    return resp_error("Receipt already exists but could not be loaded", 409)
                receipt = frappe.get_doc("Receipt", receipt_name)
            except (frappe.MandatoryError, frappe.ValidationError) as e:
                return resp_error(str(e), 422)

            frappe.db.commit()

        # ensure pdf
        try:
            pdf_info = _ensure_receipt_pdf(receipt, zakat, user)
            frappe.db.commit()
        except frappe.ValidationError as e:
            return resp_error(str(e), 422)

        return resp_success(
            {
                "receipt_id": receipt.name,
                "receipt_number": getattr(receipt, "receipt_number", None),
                "zakat_record_id": zakat.name,
                "order_number": getattr(zakat, "order_number", None),
                "amount": getattr(receipt, "amount", None),
                "created_at": getattr(receipt, "created_at", None),
                "pdf_url": pdf_info.get("pdf_url"),
                "pdf_field": pdf_info.get("pdf_field"),
            },
            "Zakat receipt generated successfully"
        )

    except frappe.AuthenticationError:
        return resp_error("Unauthorized: invalid API credentials", 401)
    except frappe.PermissionError:
        return resp_error("Permission denied", 403)
    except Exception:
        err = frappe.log_error(frappe.get_traceback(), "Generate Zakat Receipt Fatal Error")
        ref = getattr(err, "name", None) or str(err)
        return resp_error(f"Internal server error. Error ID: {ref}", 500)