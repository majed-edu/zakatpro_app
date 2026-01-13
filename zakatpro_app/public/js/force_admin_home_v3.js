// // force_admin_home_v3.js
// (function () {
//   const ROLE = "Zakat Admin";
//   const TARGET = "admin-test"; // /app/admin-test

//   function alreadyOnTarget() {
//     try {
//       const r = (frappe.get_route && frappe.get_route()) || [];
//       const routeStr = (r || []).join("/").toLowerCase();
//       if (routeStr.includes(TARGET)) return true;

//       // fallback على URL
//       const path = (window.location.pathname || "").toLowerCase();
//       if (path.endsWith("/app/" + TARGET)) return true;

//       return false;
//     } catch (e) {
//       return false;
//     }
//   }

//   function forceGo() {
//     try {
//       if (!window.frappe || !frappe.user) return;
//       if (!frappe.user.has_role(ROLE)) return;

//       if (alreadyOnTarget()) return;

//       // قاطع: حول مهما كانت الصفحة الحالية
//       console.log("[force_admin_home_v3] redirecting to", TARGET, "from route:", frappe.get_route?.());
//       frappe.set_route(TARGET);
//     } catch (e) {
//       console.error("[force_admin_home_v3] error:", e);
//     }
//   }

//   // شغّل أكثر من مرة لأن الـ Desk قد يغيّر route بعد التحميل
//   frappe.ready(() => {
//     forceGo();
//     setTimeout(forceGo, 200);
//     setTimeout(forceGo, 800);
//     setTimeout(forceGo, 1500);
//   });

//   // وعلى أي تغيير route
//   if (frappe.router && frappe.router.on) {
//     frappe.router.on("change", () => setTimeout(forceGo, 50));
//   }
// })();
