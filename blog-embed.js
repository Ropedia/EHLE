(() => {
  // Fill in the two blog destinations here.
  const BLOG_URLS = { 1: '', 2: '' };  // Blog Ⅰ, Blog Ⅱ
  document.querySelectorAll('#release-links a[data-blog]').forEach(a => {
    const url = BLOG_URLS[a.dataset.blog];
    if (url) { a.href = url; a.target = '_blank'; a.rel = 'noopener'; a.classList.remove('empty-link'); }
    else a.addEventListener('click', e => e.preventDefault());
  });
})();
