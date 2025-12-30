(function(){
  // Inject a lightweight sidebar into any web page that doesn't already have one
  if (document.querySelector('.zakatpro-global-sidebar')) return;

  const cssLoaded = !!document.querySelector('link[href*="zakatpro_app/css/layout.css"]');

  function createSidebar(){
    const aside = document.createElement('aside');
    aside.className = 'zakatpro-global-sidebar sidebar';
    aside.setAttribute('role','navigation');
    aside.innerHTML = `
      <div class="brand sidebar-brand">
        <div class="logo">ز</div>
        <div>
          <h3>زكاة برو</h3>
          <p class="muted">لوحة الإدارة</p>
        </div>
      </div>
      <ul class="sidebar-menu nav-list">
        <li class="nav-item"><a href="/dashboard">🏠 لوحة التحكم</a></li>
        <li class="nav-item"><a href="#"> إدارة الزكاة</a></li>
        <li class="nav-item"><a href="#">👥 سجل المتبرعين</a></li>
        <li class="nav-item"><a href="#">📊 التقارير</a></li>
        <li class="nav-item spacer"></li>
        <li class="nav-item"><a href="/?cmd=web_logout" class="logout">🚪 تسجيل الخروج</a></li>
      </ul>
    `;
    document.body.appendChild(aside);

    const overlay = document.createElement('div');
    overlay.className = 'app-overlay';
    document.body.appendChild(overlay);

    const btn = document.createElement('button');
    btn.id = 'zakat-sidebar-toggle';
    btn.className = 'btn ghost';
    btn.style.position = 'fixed';
    btn.style.right = (parseInt(getComputedStyle(document.documentElement).getPropertyValue('--sidebar-width')||'260')+20) + 'px';
    btn.style.top = '12px';
    btn.style.zIndex = '100000';
    btn.innerText = '☰';
    document.body.appendChild(btn);

    btn.addEventListener('click', ()=>{
      aside.classList.toggle('open');
      overlay.classList.toggle('visible');
    });

    overlay.addEventListener('click', ()=>{ aside.classList.remove('open'); overlay.classList.remove('visible'); });
    document.addEventListener('keydown', (e)=>{ if(e.key === 'Escape'){ aside.classList.remove('open'); overlay.classList.remove('visible'); } });

    // show by default on wide screens
    if(window.innerWidth > 880) aside.classList.add('open');
  }

  // If CSS hasn't loaded yet, wait a moment
  if(!cssLoaded){
    window.addEventListener('load', createSidebar);
    setTimeout(createSidebar, 800);
  } else {
    createSidebar();
  }
})();