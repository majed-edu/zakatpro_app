
// frappe.ready(() => {
//   // فقط لو المستخدم عنده رول الأدمن حقك
//   if (frappe.user.has_role("zakat admin")) {
//     // لو فتح /app أو فتح Workspace افتراضي
//     const path = window.location.pathname || "";
//     const hash = window.location.hash || "";

//     // تجنب لوب لو هو أصلًا في الصفحة
//     if (!hash.includes("admin-test")) {
//       // redirect
//       frappe.set_route("admin-test");
//     }
//   }
// });

// window.__ADMIN_REDIRECT_LOADED = true;
// console.log("[admin_redirect] loaded");

// (function () {
//   const ROLE = "Zakat Admin";
//   const TARGET = "admin-test";

//   function go() {
//     if (!window.frappe || !frappe.user) return;
//     if (!frappe.user.has_role(ROLE)) return;

//     const route = frappe.get_route() || [];
//     const routeStr = route.join("/");

//     // إذا نحن بالفعل في admin-test لا تسوي شيء
//     if (routeStr.toLowerCase().includes(TARGET)) return;

//     // أنت الآن في Workspaces (حسب نتيجتك)
//     if (route[0] === "Workspaces") {
//       console.log("[admin_redirect] redirecting from", route, "to", TARGET);
//       frappe.set_route(TARGET);
//     }
//   }

//   // شغّل أكثر من مرة لأن Workspace أحيانًا يحمل بعدين
//   frappe.ready(() => {
//     setTimeout(go, 100);
//     setTimeout(go, 400);
//     setTimeout(go, 900);
//   });

//   if (frappe.router && frappe.router.on) {
//     frappe.router.on("change", () => {
//       setTimeout(go, 50);
//     });
//   }
// })();
