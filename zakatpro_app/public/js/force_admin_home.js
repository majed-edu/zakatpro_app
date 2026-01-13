// // force_admin_home.js
// (function () {
//   const ROLE = "Zakat Admin";
//   const TARGET = "admin-test"; // /app/admin-test

//   // تأكد الملف اشتغل
//   console.log("[force_admin_home] file executed ✅");

//   let done = false;
//   let tries = 0;
//   const MAX_TRIES = 200; // ~20 ثانية

//   const timer = setInterval(() => {
//     tries++;

//     // وقف إذا طول
//     if (tries > MAX_TRIES) {
//       clearInterval(timer);
//       console.warn("[force_admin_home] gave up after max tries");
//       return;
//     }

//     // لازم frappe و user يكونوا جاهزين
//     if (!window.frappe || !frappe.user || !frappe.get_route) return;

//     // تحقق الرول
//     let isAdmin = false;
//     try {
//       isAdmin = frappe.user.has_role(ROLE);
//     } catch (e) {
//       return;
//     }
//     if (!isAdmin) return;

//     // إذا نحن بالفعل على الصفحة، لا تسوي شيء
//     const route = frappe.get_route() || [];
//     const routeStr = route.join("/").toLowerCase();
//     const path = (window.location.pathname || "").toLowerCase();

//     if (routeStr.includes(TARGET) || path.endsWith("/app/" + TARGET)) {
//       clearInterval(timer);
//       done = true;
//       console.log("[force_admin_home] already on target ✅");
//       return;
//     }

//     // نفّذ redirect مرة واحدة
//     if (!done) {
//       done = true;
//       clearInterval(timer);
//       console.log("[force_admin_home] redirecting now →", TARGET, "from", route);
//       frappe.set_route(TARGET);
//     }
//   }, 100);
// })();


// force_admin_home.js
(function () {
  const TARGET = "admin-test"; // /app/admin-test
  const ADMIN_ROLE = "Zakat Admin";

  // المستخدمين/الأدوار التي لا نريد تحويلها
  const BLOCKED_ROLES = ["System Manager", "Administrator"];
  const BLOCKED_USERS = ["Administrator"]; // اسم المستخدم نفسه

  console.log("[force_admin_home] file executed ✅");

  let done = false;
  let tries = 0;
  const MAX_TRIES = 200; // ~20 ثانية

  const timer = setInterval(() => {
    tries++;

    if (tries > MAX_TRIES) {
      clearInterval(timer);
      console.warn("[force_admin_home] gave up after max tries");
      return;
    }

    // تأكد أن frappe جاهز
    if (!window.frappe || !frappe.user || !frappe.get_route) return;

    // استثناء المستخدمين المحظورين (Super/Admin)
    try {
      const currentUser = frappe.session && frappe.session.user;
      if (BLOCKED_USERS.includes(currentUser)) {
        clearInterval(timer);
        return;
      }

      for (const r of BLOCKED_ROLES) {
        if (frappe.user.has_role(r)) {
          clearInterval(timer);
          return;
        }
      }
    } catch (e) {
      return;
    }

    // تحقق أن المستخدم Zakat Admin
    let isZakatAdmin = false;
    try {
      isZakatAdmin = frappe.user.has_role(ADMIN_ROLE);
    } catch (e) {
      return;
    }
    if (!isZakatAdmin) return;

    // إذا نحن بالفعل في الصفحة المستهدفة
    const route = frappe.get_route() || [];
    const routeStr = route.join("/").toLowerCase();
    const path = (window.location.pathname || "").toLowerCase();

    if (
      routeStr.includes(TARGET) ||
      path.endsWith("/app/" + TARGET)
    ) {
      clearInterval(timer);
      done = true;
      console.log("[force_admin_home] already on target ✅");
      return;
    }

    // تنفيذ التحويل مرة واحدة فقط
    if (!done) {
      done = true;
      clearInterval(timer);
      console.log(
        "[force_admin_home] redirecting →",
        TARGET,
        "from",
        route
      );
    //   if (localStorage.getItem("disable_admin_redirect") === "1") return;
      frappe.set_route(TARGET);
    }
  }, 100);
})();
