(() => {
  const DESC = {1:'No hand is visible. A reliable system should report none.',2:'Only one wearer hand is visible. Watch for an invented second hand.',3:'A bystander enters the view. Ownership must stay with the correct person.',4:'A hand-like shape appears. Check whether it is mistaken for a real hand.',5:'The hands cross. Anatomical left and right should not swap.',6:'One hand covers the other. Follow both identities through the overlap.',7:'An object blocks the hand. Watch what remains visible.',8:'A hand enters or leaves the image boundary.',9:'The visible hands occupy only a small part of the image.',10:'Gloves change the appearance of the hands.',11:'Exposure or image quality makes the hand harder to see.',12:'The wearer moves through the scene while hands change visibility.',13:'Rapid viewpoint changes and blur reduce visual detail.'};
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
  const ds = n => n === 'Xperience-10M' ? '<span class="ehle">Ego Hands’ Last Exam</span>' : esc(n);
  let cases = [], card, vid, img, cur = null, hideT = null, curFrame = null, raf = 0;
  const catalog = window.__xhandCatalogPromise || (window.__xhandCatalogPromise = fetch('gallery-data.json').then(r => r.json()));
  catalog.then(data => {
    cases = data.categories.flatMap(c => c.examples.map(e => ({ ...e, categoryId: c.id, categoryTitle: c.title })));
  }).catch(() => {});
  function build() {
    card = document.createElement('div');
    card.id = 'film-hover';
    card.setAttribute('aria-hidden', 'true');
    card.innerHTML = '<div class="fh-media"><img alt=""><video muted loop playsinline preload="none"></video></div><div class="fh-body"><div class="fh-top"><span class="fh-title"></span></div><p class="fh-desc"></p><p class="fh-hint">Click to open in gallery ↗</p></div>';
    document.body.append(card);
    vid = card.querySelector('video'); img = card.querySelector('img');
  }
  function place(frame) {
    const r = frame.getBoundingClientRect(), W = card.offsetWidth || 340, H = card.offsetHeight || 300, m = 14;
    let x = r.left + r.width / 2 - W / 2;
    x = Math.max(m, Math.min(innerWidth - W - m, x));
    let y = r.top - H - m;
    if (y < m) y = r.bottom + m;
    if (y + H > innerHeight - m) y = Math.max(m, innerHeight - H - m);
    card.style.left = x + 'px'; card.style.top = y + 'px';
  }
  function show(frame) {
    const frames = [...document.querySelectorAll('#film-frames .orbit-frame')];
    const item = cases[frames.indexOf(frame) % (cases.length || 1)];
    if (!item) return;
    if (!card) build();
    clearTimeout(hideT);
    if (cur !== item) {
      cur = item;
      card.querySelector('.fh-title').textContent = item.categoryTitle;
      card.querySelector('.fh-desc').textContent = DESC[item.categoryId] || item.description || '';
      img.src = item.gtPoster || item.poster || '';
      const src = item.filmVideo || item.annotatedWeb || item.preview;
      if (src && vid.getAttribute('src') !== src) { vid.src = src; }
      vid.currentTime = 0; vid.play().catch(() => {});
    }
    curFrame = frame; place(frame);
    card.classList.add('on');
    cancelAnimationFrame(raf);
    const follow = () => { if (curFrame && card.classList.contains('on')) { place(curFrame); raf = requestAnimationFrame(follow); } };
    raf = requestAnimationFrame(follow);
  }
  function hide() {
    if (!card) return;
    hideT = setTimeout(() => { card.classList.remove('on'); curFrame = null; cancelAnimationFrame(raf); vid.pause(); }, 60);
  }
  document.addEventListener('pointerover', e => {
    if (e.pointerType === 'touch') return;
    const f = e.target.closest && e.target.closest('.orbit-frame');
    if (f) show(f);
  });
  document.addEventListener('pointerout', e => {
    const f = e.target.closest && e.target.closest('.orbit-frame');
    if (f && !(e.relatedTarget && f.contains(e.relatedTarget))) hide();
  });
  document.addEventListener('click', e => { if (e.target.closest && e.target.closest('.orbit-frame')) hide(); }, true);
  addEventListener('scroll', () => hide(), { passive: true });
})();
