# وظيفته: إصلاح أخطاء في تصميم قاعدة البيانات، أو إضافة حقول نسي المبرمج إضافتها في البداية، دون أن يضطر لحذف قاعدة البيانات وبنائها من الصفر.


import frappe

def execute():
    fix_payment_doctype()
    fix_cart_doctype()
    fix_chatbotlog_doctype()
    fix_cart_item_doctype()
    fix_payment_transaction_doctype()
    fix_receipt_doctype()

    frappe.db.commit()
    frappe.clear_cache()
    print("\n✔ Patch completed successfully: All DocTypes updated.\n")


# -------------------------------------------------------------
# 1) Payment: Add cart Link + Fix payment_status options
# -------------------------------------------------------------
def fix_payment_doctype():
    dt = "Payment"
    meta = frappe.get_meta(dt)

    # Add missing field "cart"
    if not meta.get_field("cart"):
        frappe.get_doc({
            "doctype": "Custom Field",
            "dt": dt,
            "fieldname": "cart",
            "label": "Cart",
            "fieldtype": "Link",
            "options": "Cart",
            "insert_after": "user",
            "reqd": 1
        }).insert(ignore_permissions=True)
        print("✔ Added field Payment.cart")

    # Fix payment_status options
    field = meta.get_field("payment_status")
    correct_options = "Pending\nSuccess\nFailed\nCancelled"

    if field and field.options != correct_options:
        frappe.db.set_value("DocField", field.name, "options", correct_options)
        print("✔ Updated Payment.payment_status options")


# -------------------------------------------------------------
# 2) Cart: Add value "Paid" to status
# -------------------------------------------------------------
def fix_cart_doctype():
    dt = "Cart"
    meta = frappe.get_meta(dt)

    field = meta.get_field("status")
    if field:
        options = field.options or ""
        if "Paid" not in options:
            new_options = options + "\nPaid"
            frappe.db.set_value("DocField", field.name, "options", new_options)
            print("✔ Added 'Paid' status to Cart.status")


# -------------------------------------------------------------
# 3) ChatbotLog: Fix autoname to allow multiple rows
# -------------------------------------------------------------
def fix_chatbotlog_doctype():
    dt = "ChatbotLog"
    doc = frappe.get_doc("DocType", dt)

    if doc.autoname == "field:user":
        doc.autoname = "format:CL-{######}"
        doc.save(ignore_permissions=True)
        print("✔ Updated ChatbotLog.autoname to format:CL-{######}")


# -------------------------------------------------------------
# 4) Cart Item: Add created_at if missing
# -------------------------------------------------------------
def fix_cart_item_doctype():
    dt = "Cart Item"
    meta = frappe.get_meta(dt)

    if not meta.get_field("created_at"):
        frappe.get_doc({
            "doctype": "Custom Field",
            "dt": dt,
            "fieldname": "created_at",
            "label": "Created At",
            "fieldtype": "Datetime",
            "default": "Now",
            "insert_after": "zakat_record"
        }).insert(ignore_permissions=True)
        print("✔ Added Cart Item.created_at")


# -------------------------------------------------------------
# 5) Payment Transaction: ensure default status exists
# -------------------------------------------------------------
def fix_payment_transaction_doctype():
    dt = "Payment Transaction"
    meta = frappe.get_meta(dt)

    field = meta.get_field("status")
    correct_options = "Pending\nSuccess\nFailed\nRefunded"

    if field and field.options != correct_options:
        frappe.db.set_value("DocField", field.name, "options", correct_options)
        print("✔ Updated Payment Transaction.status options")


# -------------------------------------------------------------
# 6) Receipt: make receipt_number read_only
# -------------------------------------------------------------
def fix_receipt_doctype():
    dt = "Receipt"
    meta = frappe.get_meta(dt)

    field = meta.get_field("receipt_number")
    if field and not field.read_only:
        frappe.db.set_value("DocField", field.name, "read_only", 1)
        print("✔ Set Receipt.receipt_number as read_only")

