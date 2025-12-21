frappe.after_ajax(() => {
    document
        .querySelectorAll('[data-workspace="Welcome Workspace"]')
        .forEach(el => el.remove());
});
