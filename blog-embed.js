(() => {
  const section = document.getElementById('blog-section');
  const frame = document.getElementById('blog-frame');
  const handle = document.getElementById('blog-handle');
  const BLOG_URLS = { 2: '' };  // Blog Ⅱ external link (Blog Ⅰ = embedded blog)
  const go = e => { if (e) { e.preventDefault(); if (location.hash !== '#blog-EHLE') history.replaceState(null, '', '#blog-EHLE'); } section && section.scrollIntoView({ behavior: 'smooth', block: 'start' }); };
  handle && handle.addEventListener('click', go);
  document.querySelectorAll('#release-links a[data-blog]').forEach(a => {
    if (a.dataset.blog === '1' && section) { a.href = '#blog-EHLE'; a.classList.remove('empty-link'); a.addEventListener('click', go); return; }
    const url = BLOG_URLS[a.dataset.blog];
    if (url) { a.href = url; a.target = '_blank'; a.rel = 'noopener'; a.classList.remove('empty-link'); }
    else a.addEventListener('click', e => e.preventDefault());
  });
  if (!section || !frame) return;
  const isB1 = () => location.hash === '#blog-EHLE' || location.hash === '#blog1';
  if (isB1()) setTimeout(go, 300);
  addEventListener('hashchange', () => { if (isB1()) go(); });
  const fit = () => {
    try {
      const doc = frame.contentDocument;
      if (!doc || !doc.body) return;
      const pg = doc.querySelector('.page'); const h = pg ? Math.ceil(pg.getBoundingClientRect().bottom + doc.defaultView.scrollY) : Math.max(doc.documentElement.scrollHeight, doc.body.scrollHeight);
      if (h && Math.abs(frame.offsetHeight - h) > 2) frame.style.height = h + 'px';
    } catch (err) {}
  };
  frame.addEventListener('load', () => {
    fit();
    try { const d = frame.contentDocument; new ResizeObserver(fit).observe(d.querySelector('.page') || d.body); d.addEventListener('toggle', () => setTimeout(fit, 50), true); } catch (err) {}
    setTimeout(fit, 800); setTimeout(fit, 2500);
  });
  addEventListener('resize', fit);
})();
