// Injected in every frame. Cosmetics for the demo recording + overlay API (top frame only).
(() => {
  const css = `#pendo-base,._pendo-backdrop,[id^="pendo-"],._pendo-step-container,#launcher,.lc_text-widget,iframe[src*="modalsupport"],
  #hl_help_widget,#helpDeskCtrlAdvBR,.ms_widget,[class*="hdctrl_"],div[class*="support-widget"]{display:none!important}`;
  const addCss = () => { if (document.head && !document.getElementById('__demo_css')) { const s = document.createElement('style'); s.id = '__demo_css'; s.textContent = css; document.head.appendChild(s); } };
  const REPL = [[/Test Snapshot Pools?/g, 'Demo Pool Service'], [/Test Snapshot/g, 'Demo Pool Service']];
  const fix = (root) => {
    const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    let n; while ((n = w.nextNode())) { let t = n.nodeValue, o = t; for (const [a, b] of REPL) t = t.replace(a, b); if (t !== o) n.nodeValue = t; }
  };
  const hideJunk = () => {
    for (const e of document.querySelectorAll('button,a,div,span')) {
      if (e.children.length > 3) continue; const t = (e.innerText || '').trim();
      if (/^LEARN ABOUT /i.test(t) || /^What's new/i.test(t)) { (e.closest('button,a')||e).style.visibility = 'hidden'; }
    }
    if (window.top === window) for (const e of document.querySelectorAll('body *')) {
      if (e.closest('#__ov')) continue; const cs = getComputedStyle(e); if (cs.position !== 'fixed') continue;
      const r = e.getBoundingClientRect(); if (r.width > 0 && r.width < 110 && r.height < 110 && r.right > innerWidth - 140 && r.bottom > innerHeight - 140) e.style.visibility = 'hidden';
    }
  };
  const hideTest = () => { for (const a of document.querySelectorAll('a[data-tour="opp-card-name"]')) { if ((a.innerText||'').trim() === 'test') { const x = a.closest('[role="group"]'); if (x && x.getBoundingClientRect().height < 250 && x.getBoundingClientRect().height > 40) x.style.display = 'none'; } } };
  const hideLearn = () => { for (const h of document.querySelectorAll("div")) { if (h.shadowRoot && /LEARN ABOUT/i.test(h.shadowRoot.textContent || "")) { const r = h.getBoundingClientRect(); if (r.height < 80) h.style.visibility = "hidden"; else for (const e of h.shadowRoot.querySelectorAll("button,a,div")) if (/^\s*LEARN ABOUT/i.test(e.textContent || "") && e.getBoundingClientRect().height < 80) e.style.visibility = "hidden"; } } for (const e of document.querySelectorAll('button,a,div,span')) { const t = e.innerText || ''; if (t.length < 45 && /^\s*LEARN ABOUT/i.test(t)) e.style.visibility = 'hidden'; } };
  const hideDemo = () => {
    for (const e of document.querySelectorAll('span,div,p')) {
      if (e.children.length > 2) continue; const t = (e.innerText || '').trim();
      if (t === 'Try again') { (e.closest('.cursor-pointer') || e).style.visibility = 'hidden'; }
      if (t === 'No Phone Number Added') { let x = e; while (x.parentElement && !/Purchase/i.test(x.innerText || '') ) x = x.parentElement; if (x && x.getBoundingClientRect().height < 160) x.style.display = 'none'; }
    }
    for (const e of document.querySelectorAll('svg[class*="F04438"]')) e.style.visibility = 'hidden';
    for (const e of document.querySelectorAll('svg[class*="error"],svg[class*="red"],[class*="text-error"] svg,[class*="text-red"] svg')) if (e.getBoundingClientRect().width < 30) e.style.visibility = 'hidden';
  };
  setInterval(() => { hideJunk(); hideTest(); hideLearn(); hideDemo(); }, 500);
  const start = () => {
    addCss(); if (document.body) fix(document.body);
    new MutationObserver(ms => { addCss(); for (const m of ms) { for (const x of m.addedNodes) { if (x.nodeType === 3) { let t = x.nodeValue; for (const [a, b] of REPL) t = t.replace(a, b); if (t !== x.nodeValue) x.nodeValue = t; } else if (x.nodeType === 1) fix(x); } if (m.type === 'characterData') { const x = m.target; let t = x.nodeValue; for (const [a, b] of REPL) t = t.replace(a, b); if (t !== x.nodeValue) x.nodeValue = t; } } })
      .observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
  if (window.top !== window) return;

  const ensure = () => {
    if (document.getElementById('__ov')) return;
    const st = document.createElement('style');
    st.textContent = `
    #__ov{position:fixed;inset:0;pointer-events:none;z-index:2147483646;font-family:Jost,Inter,sans-serif}
    #__cur{position:absolute;opacity:0;transition-property:transform,opacity;left:0;top:0;width:34px;height:34px;margin:-17px 0 0 -17px;border-radius:50%;background:rgba(255,255,255,.45);border:2.5px solid rgba(8,118,251,.9);box-shadow:0 2px 8px rgba(0,0,0,.3);transition:transform .9s cubic-bezier(.45,.05,.25,1);will-change:transform}
    .__rip{position:absolute;width:16px;height:16px;margin:-8px 0 0 -8px;border-radius:50%;border:3px solid #0876fb;animation:__r .6s ease-out forwards}
    @keyframes __r{from{transform:scale(.4);opacity:1}to{transform:scale(3.2);opacity:0}}
    .__hl{position:absolute;border:3px solid #0876fb;border-radius:12px;box-shadow:0 0 0 9999px rgba(10,20,50,.28),0 0 0 6px rgba(8,118,251,.25);transition:all .55s cubic-bezier(.45,.05,.25,1);opacity:0}
    .__tag{position:absolute;background:#0b1f4b;color:#fff;font:600 14px/1.3 Inter,sans-serif;padding:8px 12px;border-radius:9px;max-width:300px;text-align:center;transition:all .55s cubic-bezier(.45,.05,.25,1);opacity:0;box-shadow:0 6px 18px rgba(0,0,0,.25)}
    .__tag b{color:#7cc0ff;font-weight:700}
    #__chip{position:absolute;left:12px;bottom:52px;max-width:196px;background:rgba(11,31,75,.92);color:#fff;font:600 14px Inter,sans-serif;padding:8px 14px;border-radius:9px;opacity:0;transition:opacity .5s}
    #__card{position:absolute;inset:0;opacity:0;transition:opacity .6s}
    `;
    document.head.appendChild(st);
    const ov = document.createElement('div'); ov.id = '__ov';
    ov.innerHTML = `<div id="__card"></div><div class="__hl" id="__hl"></div><div class="__tag" id="__tag"></div><div id="__chip"></div>
    <div id="__cur"></div>`;
    document.documentElement.appendChild(ov);
  };
  window.__ov = {
    ensure,
    curShow(v) { ensure(); document.getElementById('__cur').style.opacity = v ? 1 : 0; },
    cur(x, y, ms = 900) { ensure(); const c = document.getElementById('__cur'); c.style.transitionDuration = ms + 'ms'; c.style.transform = `translate(${x}px,${y}px)`; },
    rip(x, y) { ensure(); const r = document.createElement('div'); r.className = '__rip'; r.style.left = x + 'px'; r.style.top = y + 'px'; document.getElementById('__ov').appendChild(r); setTimeout(() => r.remove(), 700); },
    hl(r, label, side = 'below') {
      ensure(); const h = document.getElementById('__hl'), t = document.getElementById('__tag'), p = 8;
      if (!r) { h.style.opacity = 0; t.style.opacity = 0; return; }
      Object.assign(h.style, { left: r.x - p + 'px', top: r.y - p + 'px', width: r.width + 2 * p + 'px', height: r.height + 2 * p + 'px', opacity: 1 });
      if (label) { t.innerHTML = label; t.style.opacity = 1; const tw = t.offsetWidth; let lx = Math.max(16, Math.min(innerWidth - tw - 16, r.x + r.width / 2 - tw / 2));
        t.style.left = lx + 'px'; t.style.top = (side === 'above' ? r.y - p - 12 - t.offsetHeight : r.y + r.height + p + 12) + 'px'; } else t.style.opacity = 0;
    },
    chip(text) { ensure(); const c = document.getElementById('__chip'); if (!text) { c.style.opacity = 0; return; } c.textContent = text; c.style.opacity = 1; },
    card(html) { ensure(); const c = document.getElementById('__card'); if (!html) { c.style.opacity = 0; setTimeout(() => { if (c.style.opacity === '0') c.innerHTML = ''; }, 700); return; } c.innerHTML = html; requestAnimationFrame(() => c.style.opacity = 1); },
  };
})();
