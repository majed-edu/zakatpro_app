import frappe

def create_doctypes():
    """
    إنشاء DocTypes لجميع الجداول الأساسية من قاعدة بيانات zakat_app
    مع الروابط (FK)
    """

    # ============================
    # Users
    # ============================
    if not frappe.db.exists("DocType", "User"):
        user = frappe.get_doc({
            "doctype": "DocType",
            "name": "User",
            "module": "zakatpro_app",
            "custom": 1,
            "autoname": "field:full_name",
            "fields": [
                {"fieldname": "full_name", "label": "Full Name", "fieldtype": "Data", "reqd": 1},
                {"fieldname": "email", "label": "Email", "fieldtype": "Data", "reqd": 1},
                {"fieldname": "phone", "label": "Phone", "fieldtype": "Data"},
                {"fieldname": "role", "label": "Role", "fieldtype": "Select", "options": "user\nadmin\nsupport", "reqd": 1},
                {"fieldname": "preferred_language", "label": "Preferred Language", "fieldtype": "Data", "default": "ar"},
            ]
        })
        user.insert()
    
    # ============================
    # Price Source
    # ============================
    if not frappe.db.exists("DocType", "Price Source"):
        price = frappe.get_doc({
            "doctype": "DocType",
            "name": "Price Source",
            "module": "zakatpro_app",
            "custom": 1,
            "autoname": "field:id",
            "fields": [
                {"fieldname": "asset_type", "label": "Asset Type", "fieldtype": "Data", "reqd": 1},
                {"fieldname": "provider", "label": "Provider", "fieldtype": "Data"},
                {"fieldname": "value", "label": "Value", "fieldtype": "Currency", "reqd": 1},
                {"fieldname": "currency", "label": "Currency", "fieldtype": "Data", "reqd": 1},
                {"fieldname": "effective_date", "label": "Effective Date", "fieldtype": "Date", "reqd": 1},
            ]
        })
        price.insert()
    
    # ============================
    # Calculation Snapshot
    # ============================
    if not frappe.db.exists("DocType", "Calculation Snapshot"):
        snap = frappe.get_doc({
            "doctype": "DocType",
            "name": "Calculation Snapshot",
            "module": "zakatpro_app",
            "custom": 1,
            "autoname": "field:id",
            "fields": [
                {"fieldname": "user", "label": "User", "fieldtype": "Link", "options": "User", "reqd": 1},
                {"fieldname": "snapshot_data", "label": "Snapshot Data", "fieldtype": "Code", "options": "JSON", "reqd": 1},
                {"fieldname": "source", "label": "Source", "fieldtype": "Data", "default": "api"},
            ]
        })
        snap.insert()

    # ============================
    # Zakat Record
    # ============================
    if not frappe.db.exists("DocType", "Zakat Record"):
        zakat = frappe.get_doc({
            "doctype": "DocType",
            "name": "Zakat Record",
            "module": "zakatpro_app",
            "custom": 1,
            "autoname": "field:id",
            "fields": [
                {"fieldname": "user", "label": "User", "fieldtype": "Link", "options": "User", "reqd": 1},
                {"fieldname": "calculation_snapshot", "label": "Calculation Snapshot", "fieldtype": "Link", "options": "Calculation Snapshot", "reqd": 1},
                {"fieldname": "price_source", "label": "Price Source", "fieldtype": "Link", "options": "Price Source"},
                {"fieldname": "nisab", "label": "Nisab", "fieldtype": "Currency"},
                {"fieldname": "zakat_amount", "label": "Zakat Amount", "fieldtype": "Currency", "reqd": 1},
                {"fieldname": "amount_paid", "label": "Amount Paid", "fieldtype": "Currency", "default": 0},
                {"fieldname": "status", "label": "Status", "fieldtype": "Select", "options": "open\npartial\npaid\ncancelled", "default": "open"},
                {"fieldname": "notes", "label": "Notes", "fieldtype": "Text"},
            ]
        })
        zakat.insert()

    frappe.db.commit()
    print("DocTypes الأساسية تم إنشاؤها بنجاح.")

# تنفيذ الدالة
if __name__ == "__main__":
    frappe.init(site="zakatpro.local")
    frappe.connect()
    create_doctypes()
    frappe.destroy()

