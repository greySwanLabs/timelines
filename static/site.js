// Timeline filters and the copy button. Everything else works without JavaScript.
function keepJumpLinkInView(link) {
  if (!link) return;
  const bar = link.closest('.wrap') || link.parentElement;
  if (bar && bar.scrollWidth > bar.clientWidth) {
    const lr = link.getBoundingClientRect(), br = bar.getBoundingClientRect();
    const left = bar.scrollLeft + (lr.left - br.left) - (bar.clientWidth - lr.width) / 2;
    if (bar.scrollTo) bar.scrollTo({ left: Math.max(0, left), behavior: 'instant' }); else bar.scrollLeft = Math.max(0, left);
  }
}
function startTimeline(root, useAddress) {
  const box = root.querySelector('.filters'); if (!box) return;
  const q = box.querySelector('[name=q]'), t = box.querySelector('[name=subject]'), chips = [...box.querySelectorAll('[name=india]')], f = { get value() { return (chips.find(c => c.checked) || chips[0]).value; }, set value(v) { (chips.find(c => c.value === v) || chips[0]).checked = true; } };
  const rows = [...root.querySelectorAll('.row')], count = root.querySelector('.count');
  const periods = [...root.querySelectorAll('details.era')], jumpLinks = [...root.querySelectorAll('.jump a[href^="#"]')];
  const openAllBtn = root.querySelector('.open-all');
  box.hidden = false;
  if (openAllBtn) openAllBtn.hidden = false;
  if (useAddress) { const p = new URLSearchParams(location.search); q.value = p.get('q') || ''; t.value = p.get('subject') || ''; f.value = p.get('india') || ''; }

  const setActivePeriod = (id) => {
    let active = null;
    for (const a of jumpLinks) {
      if (a.getAttribute('href') === '#' + id) { a.setAttribute('aria-current', 'location'); active = a; }
      else a.removeAttribute('aria-current');
    }
    return active;
  };
  const openForHash = () => {
    const raw = location.hash.slice(1);
    if (!raw) return null;
    let id = raw;
    try { id = decodeURIComponent(raw); } catch (e) { /* keep raw */ }
    const target = document.getElementById(id);
    if (!target) return null;
    const det = target.matches('details.era') ? target : target.closest('details.era');
    if (det) {
      det.open = true;
      const link = jumpLinks.find(a => a.getAttribute('href') === '#' + det.id);
      if (link) setActivePeriod(det.id);
    }
    return target;
  };

  const run = () => {
    const words = q.value.toLowerCase().split(/\s+/).filter(Boolean); let n = 0;
    for (const r of rows) {
      const text = (r.textContent + ' ' + r.dataset.more).toLowerCase();
      const ok = (!t.value || r.dataset.t === t.value) && (!f.value || r.dataset.f === f.value) && words.every(w => text.includes(w));
      r.hidden = !ok; if (ok) n++;
    }
    const filtering = Boolean(words.length || t.value || f.value);
    for (const e of root.querySelectorAll('.era')) {
      const has = Boolean(e.querySelector('.row:not([hidden])'));
      e.hidden = !has;
      if (filtering && has && 'open' in e) e.open = true;
    }
    count.textContent = n ? n + (n === 1 ? ' event' : ' events') : 'No event matches. Clear a filter to see more.';
    if (useAddress) { const p = new URLSearchParams(); if (q.value) p.set('q', q.value); if (t.value) p.set('subject', t.value); if (f.value) p.set('india', f.value); history.replaceState(null, '', p.toString() ? '?' + p : location.pathname + location.hash); }
  };

  box.addEventListener('input', run); box.addEventListener('submit', e => e.preventDefault()); run();

  if (openAllBtn) openAllBtn.addEventListener('click', () => {
    for (const e of periods) if (!e.hidden) e.open = true;
  });
  for (const a of jumpLinks) {
    a.addEventListener('click', () => {
      const id = a.getAttribute('href').slice(1);
      const det = document.getElementById(id);
      if (det && 'open' in det) det.open = true;
      const active = setActivePeriod(id);
      setTimeout(() => keepJumpLinkInView(active || a), 0);
    });
  }
  window.addEventListener('hashchange', () => { openForHash(); });
  // Direct links to a period or an event row on load open that section and scroll to it.
  if (location.hash) {
    const t0 = openForHash();
    if (t0) requestAnimationFrame(() => t0.scrollIntoView({ block: 'start' }));
  }
  // While scrolling, keep the visible period's link highlighted and horizontally in view.
  if ('IntersectionObserver' in window && periods.length) {
    let lastId = '';
    const io = new IntersectionObserver(entries => {
      for (const en of entries) {
        if (en.isIntersecting && en.target.id !== lastId) {
          lastId = en.target.id;
          const link = setActivePeriod(lastId);
          keepJumpLinkInView(link);
        }
      }
    }, { rootMargin: '-15% 0px -70% 0px', threshold: 0 });
    periods.forEach(e => io.observe(e));
  }
}
function startCopy(root) {
  const b = root.querySelector('.copy'); if (!b) return; b.hidden = false;
  b.addEventListener('click', async () => { try { await navigator.clipboard.writeText(b.dataset.url); b.textContent = 'Link copied'; } catch { b.textContent = 'Could not copy'; } setTimeout(() => b.textContent = 'Copy link', 2500); });
}
function startAnalytics(root) {
  root.addEventListener('click', event => {
    const link = event.target.closest('a[href]'); if (!link) return;
    const url = new URL(link.href, location.href);
    if (!['thebizdom.in', 'www.thebizdom.in'].includes(url.hostname)) return;
    if (typeof window.gtag === 'function') {
      window.gtag('event', 'outbound_click', {
        link_url: url.href,
        link_text: link.textContent.trim().slice(0, 100),
        link_domain: 'thebizdom.in',
        transport_type: 'beacon'
      });
    }
  });
}
if (!window.TIMELINES_PREVIEW) { startTimeline(document, true); startCopy(document); startAnalytics(document); }
