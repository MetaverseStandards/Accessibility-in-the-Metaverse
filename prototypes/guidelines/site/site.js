// Source file. build.py copies it to site/. Both parts add to pages that also work without scripts:
// glossary terms are links, and the criteria page lists everything.

// ---------- glossary tooltips ----------
// Follows WCAG 1.4.13: Esc closes the tooltip, the pointer can move onto it, and it stays until the person moves away.
// Screen readers get the same text from each link's aria-describedby, so the visible copy is hidden from them.
(() => {
  const tip = document.createElement('div');
  tip.className = 'tooltip';
  tip.hidden = true;
  tip.setAttribute('aria-hidden', 'true');
  document.body.append(tip);
  let owner = null, timer = 0;

  const place = (link, x) => {
    // A link that wraps has one box per line. Use the line under the pointer, or the first.
    const boxes = [...link.getClientRects()];
    const box = (x && boxes.find(b => x.x >= b.left && x.x <= b.right && x.y >= b.top && x.y <= b.bottom)) || boxes[0];
    const page = document.documentElement, gap = 6, edge = 16;
    const left = Math.max(edge, Math.min(box.left, page.clientWidth - tip.offsetWidth - edge));
    const below = box.bottom + gap + tip.offsetHeight <= page.clientHeight || box.top < tip.offsetHeight + gap;
    tip.style.left = left + scrollX + 'px';
    tip.style.top = (below ? box.bottom + gap : box.top - gap - tip.offsetHeight) + scrollY + 'px';
  };
  const show = (link, pointer) => {
    clearTimeout(timer);
    if (owner === link) return;
    owner = link;
    tip.innerHTML = document.getElementById(link.getAttribute('aria-describedby')).innerHTML;
    tip.style.left = tip.style.top = '0';
    tip.hidden = false;
    place(link, pointer);
  };
  const hide = () => { clearTimeout(timer); owner = null; tip.hidden = true; };
  const hideSoon = () => {
    clearTimeout(timer);
    timer = setTimeout(() => { if (owner !== document.activeElement || !owner.matches(':focus-visible')) hide(); }, 250);
  };

  for (const link of document.querySelectorAll('a.term')) {
    link.addEventListener('pointerenter', e => {
      if (e.pointerType === 'touch') return; // a tap follows the link to the glossary
      clearTimeout(timer);
      timer = setTimeout(() => show(link, e), 150);
    });
    link.addEventListener('pointerleave', hideSoon);
    link.addEventListener('focus', () => { if (link.matches(':focus-visible')) show(link); });
    link.addEventListener('blur', hide);
  }
  tip.addEventListener('pointerenter', () => clearTimeout(timer));
  tip.addEventListener('pointerleave', hideSoon);
  document.addEventListener('keydown', e => { if (e.key === 'Escape') hide(); });
  addEventListener('resize', () => { if (owner) place(owner); }); // zooming in to read it must not close it
})();

// ---------- search and filters on the criteria page ----------
(() => {
  const form = document.getElementById('filters');
  if (!form) return;
  const keys = ['topic', 'need', 'resp', 'label', 'exp'];
  const items = [...document.querySelectorAll('.results li[data-topic]')];
  const groups = [...document.querySelectorAll('.results .group')];
  const count = document.getElementById('count'), none = document.getElementById('none');
  let announce = 0;

  const apply = () => {
    const data = new FormData(form);
    const words = data.get('q').toLowerCase().split(/\s+/).filter(Boolean);
    const chosen = keys.map(k => [k, data.getAll(k)]).filter(([, v]) => v.length);
    let shown = 0;
    for (const li of items) {
      const ok = words.every(w => li.dataset.words.includes(w))
        && chosen.every(([k, values]) => li.dataset[k].split('|').some(v => values.includes(v)));
      li.hidden = !ok;
      shown += ok;
    }
    for (const g of groups) g.hidden = !g.querySelector('li[data-topic]:not([hidden])');
    none.hidden = shown > 0;
    // Wait for a pause in typing, so a screen reader hears one count, not one per letter.
    clearTimeout(announce);
    announce = setTimeout(() => { count.textContent = `Showing ${shown} of ${items.length} criteria`; }, 300);
    // Keep the choices in the address, so they survive Back and can be shared.
    const url = new URLSearchParams();
    if (words.length) url.set('q', data.get('q').trim());
    for (const [k, values] of chosen) for (const v of values) url.append(k, v);
    const query = url.toString();
    history.replaceState(null, '', location.pathname + (query ? '?' + query : '') + location.hash);
  };

  const start = new URLSearchParams(location.search);
  form.reset(); // some browsers restore old choices; the address decides instead
  form.elements.q.value = start.get('q') || '';
  for (const box of form.querySelectorAll('input[type=checkbox]')) box.checked = start.getAll(box.name).includes(box.value);
  if (matchMedia('(max-width: 59.99rem)').matches) form.querySelector('details').open = false;
  form.hidden = false;
  form.addEventListener('input', apply);
  form.addEventListener('submit', e => e.preventDefault());
  form.addEventListener('reset', () => setTimeout(apply));
  apply();
})();
