// هذا الكود يعمل داخل الـ Desk فقط
frappe.router.on('change', () => {
    // التحقق: هل المستخدم Zakat Admin؟
    if (frappe.user && frappe.user.has_role('Zakat Admin')) {
        
        // استثناء: إذا كان System Manager لا تطرده (عشانك أنت تقدر تدخل)
        if (!frappe.user.has_role('System Manager')) {
            
            // الطرد الفوري إلى لوحة التحكم
            window.location.href = "/dashboard";
        }
    }
});