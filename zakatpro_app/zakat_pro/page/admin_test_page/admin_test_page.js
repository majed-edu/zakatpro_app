frappe.pages['admin-test-page'].on_page_load = function(wrapper) {
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: 'Admin Test Page',
		single_column: true
	});
}