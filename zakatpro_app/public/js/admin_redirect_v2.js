// // admin_redirect_v2.js
// console.log("[admin_redirect_v2] LOADED ✅");
// window.__ADMIN_REDIRECT_LOADED = true;

// (function () {
//   const ROLE = "Zakat Admin";
//   const TARGET = "admin-test"; // /app/admin-test

//   function redirectNow() {
//     try {
//       if (!window.frappe || !frappe.user) return;
//       if (!frappe.user.has_role(ROLE)) return;

//       const route = (frappe.get_route && frappe.get_route()) || [];
//       const routeStr = route.join("/");

//       // لو هو بالفعل في صفحتنا
//       if (routeStr.toLowerCase().includes(TARGET)) return;

//       // حالتك الحالية: ['Workspaces', 'Zakat Admin Dashboard']
//       if (route[0] === "Workspaces") {
//         console.log("[admin_redirect_v2] redirecting from", route, "to", TARGET);
//         frappe.set_route(TARGET);
//       }
//     } catch (e) {
//       console.error("[admin_redirect_v2] error:", e);
//     }
//   }

//   // شغّل عدة مرات لكسر أي إعادة توجيه من Workspaces
//   frappe.ready(() => {
//     setTimeout(redirectNow, 50);
//     setTimeout(redirectNow, 300);
//     setTimeout(redirectNow, 800);
//     setTimeout(redirectNow, 1500);
//   });

//   // ومع أي تغيير Route
//   if (frappe.router && frappe.router.on) {
//     frappe.router.on("change", () => setTimeout(redirectNow, 50));
//   }
// })();
