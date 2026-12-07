(() => {
  const section = document.getElementById('blog-section');
  const frame = document.getElementById('blog-frame');
  const handle = document.getElementById('blog-handle');
  // Both blogs open in the same embedded section, one at a time: #blog-EHLE and #blog-RopediaXHand
  const BLOGS = { 'blog-EHLE': ['blog/index.html', 'Ego Hands’ Last Exam blog'], 'blog-RopediaXHand': ['ropediaxhand/index.html', 'RopediaXHand blog'] };
  const KEY = { 1: 'blog-EHLE', 2: 'blog-RopediaXHand' };
  const hashId = () => location.hash.slice(1);
  let want = null;
  // The frame starts lazy-loading blog 1; drop the lazy flag before switching, or the deferred load can win the race
  const show = id => { const b = BLOGS[id]; if (!b || !frame) return; want = b[0]; frame.removeAttribute('loading'); if (frame.getAttribute('src') !== b[0]) { frame.setAttribute('src', b[0]); frame.title = b[1]; } };
  const open = (id, e) => { if (e) { e.preventDefault(); if (location.hash !== '#' + id) history.replaceState(null, '', '#' + id); } show(id); section && section.scrollIntoView({ behavior: 'smooth', block: 'start' }); };
  handle && handle.addEventListener('click', e => open(BLOGS[hashId()] ? hashId() : 'blog-EHLE', e));
  document.querySelectorAll('#release-links a[data-blog]').forEach(a => {
    const id = KEY[a.dataset.blog];
    if (!id || !section) { a.addEventListener('click', e => e.preventDefault()); return; }
    a.href = '#' + id; a.removeAttribute('target'); a.classList.remove('empty-link'); a.addEventListener('click', e => open(id, e));
  });
  if (!section || !frame) return;
  if (BLOGS[hashId()]) { show(hashId()); setTimeout(() => open(hashId()), 300); }
  addEventListener('hashchange', () => { if (BLOGS[hashId()]) open(hashId()); });
  const fit = () => {
    try {
      const doc = frame.contentDocument;
      if (!doc || !doc.body) return;
      const pg = doc.querySelector('.page'); const h = pg ? Math.ceil(pg.getBoundingClientRect().bottom + doc.defaultView.scrollY) : Math.max(doc.documentElement.scrollHeight, doc.body.scrollHeight);
      if (h && Math.abs(frame.offsetHeight - h) > 2) frame.style.height = h + 'px';
    } catch (err) {}
  };
  frame.addEventListener('load', () => {
    try { if (want && !frame.contentWindow.location.pathname.endsWith('/' + want)) { frame.src = new URL(want, location.href).href; return; } } catch (err) {}
    fit();
    try { const d = frame.contentDocument; new ResizeObserver(fit).observe(d.querySelector('.page') || d.body); d.addEventListener('toggle', () => setTimeout(fit, 50), true); } catch (err) {}
    setTimeout(fit, 800); setTimeout(fit, 2500);
  });
  addEventListener('resize', fit);
})();
