// Sidebar toggle + overlay behavior
(function(){
	const TOGGLE_ID = 'app-sidebar-toggle';
	const SIDEBAR = '.sidebar';
	const OVERLAY = '.app-overlay';

	function showOverlay(show){
		let o = document.querySelector(OVERLAY);
		if(!o && show){ o = document.createElement('div'); o.className = 'app-overlay'; document.body.appendChild(o); }
		if(o){ if(show) o.classList.add('visible'); else o.classList.remove('visible'); }
	}

	function toggle(){
		const sb = document.querySelector(SIDEBAR);
		if(!sb) return;
		sb.classList.toggle('open');
		const open = sb.classList.contains('open');
		showOverlay(open);
		try{ localStorage.setItem('zakat_sidebar_open', open ? '1' : '0'); }catch(e){}
	}

	document.addEventListener('click', (e)=>{
		const overlay = document.querySelector(OVERLAY);
		if(overlay && e.target === overlay){ document.querySelector('.sidebar')?.classList.remove('open'); showOverlay(false); }
	});

	document.addEventListener('keydown', (e)=>{ if(e.key === 'Escape'){ document.querySelector('.sidebar')?.classList.remove('open'); showOverlay(false); } });

	document.addEventListener('DOMContentLoaded', ()=>{
		document.getElementById(TOGGLE_ID)?.addEventListener('click', toggle);
		const sb = document.querySelector(SIDEBAR);
		if(sb){ if(window.innerWidth > 880) sb.classList.add('open'); if(localStorage.getItem('zakat_sidebar_open') === '1') sb.classList.add('open'); }
	});
})();
// // General page utilities (sidebar behavior moved inline into template)
// (function(){
// 	document.addEventListener('DOMContentLoaded', function(){
// 		// placeholder for non-sidebar page JS if needed in future
// 		// sidebar toggle & styles handled inline in templates/_layout.html
// 	});
// })();
// Sidebar toggle + overlay behavior
(function(){
	const TOGGLE_ID = 'app-sidebar-toggle';
	const SIDEBAR_SELECTOR = '.sidebar';
	const OVERLAY_CLASS = 'app-overlay';

	function showOverlay(show){
		let overlay = document.querySelector('.' + OVERLAY_CLASS);
		if(show){
			if(!overlay){ overlay = document.createElement('div'); overlay.className = OVERLAY_CLASS; document.body.appendChild(overlay); }
			overlay.classList.add('visible');
		} else {
			if(overlay) overlay.classList.remove('visible');
		}
	}

	function toggleSidebar(){
		const sb = document.querySelector(SIDEBAR_SELECTOR);
		if(!sb) return;
		sb.classList.toggle('open');
		const open = sb.classList.contains('open');
		if(open) showOverlay(true); else showOverlay(false);
		localStorage.setItem('zakat_sidebar_open', open ? '1' : '0');
	}

	document.addEventListener('DOMContentLoaded', ()=>{
		const toggle = document.getElementById(TOGGLE_ID);
		if(toggle) toggle.addEventListener('click', toggleSidebar);

		// overlay click closes
		document.addEventListener('click', (e)=>{
			const overlay = document.querySelector('.' + OVERLAY_CLASS);
			if(overlay && e.target === overlay){
				const sb = document.querySelector(SIDEBAR_SELECTOR);
				if(sb && sb.classList.contains('open')){ sb.classList.remove('open'); showOverlay(false); localStorage.removeItem('zakat_sidebar_open'); }
			}
		});

		// restore state
		const sb = document.querySelector(SIDEBAR_SELECTOR);
		if(sb){
			if(window.innerWidth > 880) sb.classList.add('open');
			if(localStorage.getItem('zakat_sidebar_open') === '1') sb.classList.add('open');
		}

		// ESC to close
		document.addEventListener('keydown', (e)=>{ if(e.key === 'Escape'){ const sb = document.querySelector(SIDEBAR_SELECTOR); if(sb && sb.classList.contains('open')){ sb.classList.remove('open'); showOverlay(false); } } });
	});
})();
