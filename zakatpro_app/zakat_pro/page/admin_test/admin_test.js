// frappe.pages['admin-test'].on_page_load = function(wrapper) {
//   const page = frappe.ui.make_app_page({
//     parent: wrapper,
//     title: 'Admin Test Page',
//     single_column: true
//   });

//   page.set_primary_action('Say Hello', () => {
//     frappe.msgprint('Hello from a Client-side Page ✅');
//   });

//   $(wrapper).find('.layout-main-section').html(`
//     <div class="card">
//       <div class="card-body">
//         <h4>✅ صفحة تجريبية للأدمن</h4>
//         <p>هذه Page داخل Frappe تعمل بـ JavaScript (Client-side).</p>
//         <button class="btn btn-primary" id="btnLoad">Load Data</button>
//         <pre id="out" style="margin-top:12px; background:#f6f7f8; padding:12px; border-radius:8px;"></pre>
//       </div>
//     </div>
//   `);

//   $('#btnLoad').on('click', async () => {
//     // مثال: جلب آخر 5 Payments (بدون Report)
//     const r = await frappe.call({
//       method: 'frappe.client.get_list',
//       args: {
//         doctype: 'Payment',
//         fields: ['name', 'user', 'total_amount', 'currency', 'payment_status', 'modified'],
//         order_by: 'modified desc',
//         limit_page_length: 5
//       }
//     });

//     $('#out').text(JSON.stringify(r.message || [], null, 2));
//   });
// };







// frappe.pages["admin-test"].on_page_load = function (wrapper) {
//   const page = frappe.ui.make_app_page({
//     parent: wrapper,
//     title: "Admin Test",
//     single_column: true,
//   });

//   page.set_title("Admin Test");
//   $(wrapper).find(".layout-main-section").html(`
//     <div class="card p-4">
//       <h4>Welcome, Zakat Admin ✅</h4>
//       <p>This is your custom admin page.</p>
//     </div>
//   `);
// };






frappe.pages["admin-test"].on_page_load = function (wrapper) {
  const page = frappe.ui.make_app_page({
    parent: wrapper,
    title: "Admin Test",
    single_column: true,
  });

  // زر رجوع للـ Workspaces (للمطور/السوبر)
  page.add_action_item("⬅ العودة للـ Workspaces", () => {
    window.location.href = "/app/workspaces";
  });

  // زر لفتح Workspace محددة (اختياري)
  page.add_action_item("📌 فتح Zakat Admin Dashboard", () => {
    window.location.href = "/app/zakat-admin-dashboard";
  });

  // زر لتعطيل التحويل مؤقتًا في هذا المتصفح (اختياري ومفيد جدًا)
  page.add_action_item("🛠 تعطيل التحويل مؤقتًا", () => {
    localStorage.setItem("disable_admin_redirect", "1");
    frappe.msgprint("تم تعطيل التحويل مؤقتًا في هذا المتصفح. حدّث الصفحة.");
  });

  $(wrapper).find(".layout-main-section").html(`
    <div class="card p-4">
      <h4>Welcome, Zakat Admin ✅</h4>
      <p>This is your custom admin page.</p>

      <hr>

      <p><b>للمطور:</b> يمكنك الرجوع للـ Workspaces من الزر بالأعلى، أو من الروابط هنا:</p>
      <ul>
        <li><a href="/app/workspaces">Workspaces</a></li>
        <li><a href="/app/zakat-admin-dashboard">Zakat Admin Dashboard</a></li>
      </ul>
    </div>
  `);
};













