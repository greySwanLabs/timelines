// Timeline filters and the copy button. Everything else works without JavaScript.
function startTimeline(root, useAddress) {
  const box = root.querySelector('.filters'); if (!box) return;
  const q = box.querySelector('[name=q]'), t = box.querySelector('[name=subject]'), chips = [...box.querySelectorAll('[name=india]')], f = { get value() { return (chips.find(c => c.checked) || chips[0]).value; }, set value(v) { (chips.find(c => c.value === v) || chips[0]).checked = true; } };
  const rows = [...root.querySelectorAll('.row')], count = root.querySelector('.count');
  box.hidden = false;
  if (useAddress) { const p = new URLSearchParams(location.search); q.value = p.get('q') || ''; t.value = p.get('subject') || ''; f.value = p.get('india') || ''; }
  const run = () => {
    const words = q.value.toLowerCase().split(/\s+/).filter(Boolean); let n = 0;
    for (const r of rows) {
      const text = (r.textContent + ' ' + r.dataset.more).toLowerCase();
      const ok = (!t.value || r.dataset.t === t.value) && (!f.value || r.dataset.f === f.value) && words.every(w => text.includes(w));
      r.hidden = !ok; if (ok) n++;
    }
    for (const e of root.querySelectorAll('.era')) e.hidden = !e.querySelector('.row:not([hidden])');
    count.textContent = n ? n + (n === 1 ? ' event' : ' events') : 'No event matches. Clear a filter to see more.';
    if (useAddress) { const p = new URLSearchParams(); if (q.value) p.set('q', q.value); if (t.value) p.set('subject', t.value); if (f.value) p.set('india', f.value); history.replaceState(null, '', p.toString() ? '?' + p : location.pathname + location.hash); }
  };
  box.addEventListener('input', run); box.addEventListener('submit', e => e.preventDefault()); run();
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
