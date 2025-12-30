// ننتظر حتى يصبح النظام جاهزاً
$(document).ready(function() {
    apply_navbar_restrictions();
});

// ونطبق أيضاً عند التنقل بين الصفحات
frappe.router.on('change', function() {
    apply_navbar_restrictions();
});

function apply_navbar_restrictions() {
    // 1. إذا كان المستخدم "System Manager" (أنت)، لا تفعل شيئاً واخرج
    if (frappe.user.has_role('System Manager')) return;

    // 2. إخفاء أيقونة "التطبيقات" (المربعات التسعة) من الشريط العلوي فوراً
    $('.navbar-item-app').hide();
    $('[title="Apps"]').hide();
    $('[title="التطبيقات"]').hide();

    // 3. مراقبة لحظة فتح القائمة المنسدلة (Dropdown)
    // هذا هو الجزء الذي كان ناقصاً: ننتظر حدث "shown.bs.dropdown" الخاص بـ Bootstrap
    $(document).on('shown.bs.dropdown', '.navbar', function () {
        
        // قائمة الكلمات الممنوعة (إنجليزي وعربي)
        let hidden_items = [
            'Reload', 'إعادة تحميل',
            'Toggle Theme', 'تبديل المظهر',
            'View Website', 'عرض الموقع',
            'Apps', 'التطبيقات',
            'Keyboard Shortcuts', 'اختصارات لوحة المفاتيح',
            'Session Defaults', 'افتراضيات الجلسة'
        ];

        // البحث داخل القائمة المفتوحة وإخفاء العناصر
        $('.dropdown-menu a.dropdown-item').each(function() {
            let item_text = $(this).text().trim();
            
            // هل النص موجود في القائمة الممنوعة؟
            if (hidden_items.includes(item_text)) {
                $(this).hide(); // إخفاء الرابط
                $(this).closest('li').hide(); // إخفاء السطر كاملاً لو وجد
            }
        });
        
        // إخفاء الخطوط الفاصلة (Separators) الزائدة لجمالية القائمة
        $('.dropdown-divider').hide();
    });
}