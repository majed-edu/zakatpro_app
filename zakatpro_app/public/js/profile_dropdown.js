document.addEventListener("DOMContentLoaded", function () {
  const controls = document.querySelectorAll(".topbar .controls");
  if (!controls || controls.length === 0) return;
  const lastControls = controls[controls.length - 1];
  const userBtn = lastControls.querySelector('.btn-profile') || lastControls.querySelector('.btn:last-child');
  if (!userBtn) return;

  const username = (userBtn.textContent || userBtn.innerText || '').trim();
  userBtn.classList.add("profile-btn");
  userBtn.setAttribute('aria-label', username || 'profile');
  userBtn.innerHTML = `
    <img src="https://ui-avatars.com/api/?name=${encodeURIComponent(username)}&background=10B981&color=fff&size=128"
         class="profile-avatar" alt="${username}">
  `;

  const menu = document.createElement("div");
  menu.className = "profile-menu";
  menu.innerHTML = `
    <div class="profile-name">${username}</div>
    <a href="/?cmd=web_logout">🚪 تسجيل الخروج</a>
  `;

  document.body.appendChild(menu);

  userBtn.addEventListener("click", (e)=>{
    e.stopPropagation();
    const rect = userBtn.getBoundingClientRect();
    menu.style.top = rect.bottom + 8 + "px";
    menu.style.right = "24px";
    menu.classList.toggle("open");
  });

  document.addEventListener("click", ()=> menu.classList.remove("open"));
});
