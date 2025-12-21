frappe.ready(() => {
  if (frappe.session.user !== "Administrator") {
    window.location.href = "/app/page2";
    // frappe.set_route(['app', 'page2']);
  }
});
