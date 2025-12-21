frappe.after_ajax(() => {
    // إذا كان المستخدم ليس Administrator
    if (frappe.session.user !== "Administrator") {
        const path = window.location.pathname;

        // إذا فتح Welcome Workspace
        if (path.includes("welcome-workspace")) {
            // حوّله لصفحتك الرئيسية
            window.location.replace("/app/page3");
        }
    }
});
