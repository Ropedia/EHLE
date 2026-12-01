(() => {
  const $ = id => document.getElementById(id);
  const dialog = $('viewer');
  const playObserver = new IntersectionObserver(items => items.forEach(item => {
    const v = item.target;
    if (item.isIntersecting) { if (!v.src) v.src = v.dataset.src; v.play().catch(() => {}); } else v.pause();
  }), { rootMargin: '200px 0px' });
  function sourceName(s) { return s && s.startsWith('Ropedia internal') ? 'Ropedia internal' : s; }
  let data = null;
  let blind = null;
  let galleryScroll = 0;
  let opener = null;
  let detailKind = null;
  let detailCategory = 0;
  let detailRecord = 0;

  const descriptions = {
    1: 'No hand is visible. A reliable system should report none.',
    2: 'Only one wearer hand is visible. Watch for an invented second hand.',
    3: 'A bystander enters the view. Ownership must stay with the correct person.',
    4: 'A hand-like shape appears. Check whether it is mistaken for a real hand.',
    5: 'The hands cross. Anatomical left and right should not swap.',
    6: 'One hand covers the other. Follow both identities through the overlap.',
    7: 'An object blocks the hand. Watch what remains visible.',
    8: 'A hand enters or leaves the image boundary.',
    9: 'The visible hands occupy only a small part of the image.',
    10: 'Gloves change the appearance of the hands.',
    11: 'Exposure or image quality makes the hand harder to see.',
    12: 'The wearer moves through the scene while hands change visibility.',
    13: 'Rapid viewpoint changes and blur reduce visual detail.'
  };

  async function loadData() {
    if (data && blind) return;
    const [catalogResponse, blindResponse] = await Promise.all([
      fetch('gallery-data.json'),
      fetch('blind-review-data.json')
    ]);
    data = await catalogResponse.json();
    blind = await blindResponse.json();
    blind.entries = (blind.entries || []).filter(entry => (entry.source || entry.dataset) !== 'EgoDex');
    renderHub();
  }

  function openDialog() {
    opener = document.activeElement;
    if (!dialog.open) dialog.showModal();
    window.__hands?.seek(window.__drawingState?.time || 0);
  }

  function makeCard({ title, poster, meta, number, className = '', onClick }) {
    const card = document.createElement('button');
    card.type = 'button';
    card.className = `hub-card ${className}`;
    card.style.setProperty('--i', String(number));
    card.setAttribute('aria-label', `Open ${title}`);
    const visual = document.createElement('span');
    visual.className = 'hub-card-visual';
    let image;
    if (poster.endsWith('.mp4')) {
      image = document.createElement('video');
      image.dataset.src = poster;
      image.muted = true; image.loop = true; image.autoplay = true; image.playsInline = true;
      image.preload = 'none';
      image.setAttribute('aria-hidden', 'true');
      playObserver.observe(image);
    } else {
      image = document.createElement('img');
      image.src = poster; image.alt = '';
      image.loading = number < 10 ? 'eager' : 'lazy';
    }
    visual.append(image);
    const titleNode = document.createElement('span');
    titleNode.className = 'hub-card-title';
    const challenge = document.createElement('span');
    challenge.className = 'hub-challenge';
    challenge.textContent = `CHALLENGING: ${title}`;
    const dataset = document.createElement('span');
    dataset.className = 'hub-dataset';
    dataset.textContent = meta;
    titleNode.append(challenge, dataset);
    card.append(visual, titleNode);
    card.onclick = onClick;
    return card;
  }

  let tagCycleTimers = [];
  function startTagCycle(cards, tags) {
    // Hover linkage both ways; no automatic cycling.
    const grid = cards.length ? cards[0].parentElement : null;
    const tagsOf = card => card.dataset.tags.split(',').map(Number);
    const clear = () => {
      cards.forEach(card => card.classList.remove('is-lit', 'is-dim'));
      tags.forEach(tag => tag.classList.remove('is-lit'));
      if (grid) grid.classList.remove('is-focusing');
    };
    cards.forEach(card => {
      card.addEventListener('pointerenter', () => {
        clear();
        card.classList.add('is-lit');
        const lit = tagsOf(card);
        tags.forEach((tag, k) => tag.classList.toggle('is-lit', lit.includes(k)));
      });
      card.addEventListener('pointerleave', clear);
    });
    tags.forEach((tag, k) => {
      tag.addEventListener('pointerenter', () => {
        clear();
        tag.classList.add('is-lit');
        if (grid) grid.classList.add('is-focusing');
        cards.forEach(card => {
          const on = tagsOf(card).includes(k);
          card.classList.toggle('is-lit', on);
          card.classList.toggle('is-dim', !on);
        });
      });
      tag.addEventListener('pointerleave', clear);
      tag.addEventListener('click', () => {
        const first = cards.find(card => tagsOf(card).includes(k));
        if (!first) return;
        first.scrollIntoView({ behavior: 'smooth', block: 'center' });
        first.classList.remove('is-flash'); void first.offsetWidth; first.classList.add('is-flash');
        setTimeout(() => first.classList.remove('is-flash'), 1400);
      });
    });
  }

  function dsHtml(name) {
    return String(name).replace(/[&<>]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
  }

  function tagRowOf(lines) {
    const row = document.createElement('div');
    row.className = 'hub-tags';
    const tags = [];
    lines.forEach(names => {
      const line = document.createElement('div');
      line.className = 'hub-tag-line';
      names.forEach(name => {
        const tag = document.createElement('span');
        tag.className = 'hub-tag';
        tag.innerHTML = dsHtml(name);
        line.append(tag);
        tags.push(tag);
      });
      row.append(line);
    });
    return [row, tags];
  }

  function renderHub() {
    const host = $('gallery-content');
    host.replaceChildren();
    tagCycleTimers.forEach(clearInterval); tagCycleTimers = [];

    const benchmarkSection = document.createElement('section');
    benchmarkSection.className = 'hub-section';
    const benchmarkGrid = document.createElement('div');
    benchmarkGrid.className = 'hub-grid';
    const tagRow = document.createElement('div');
    tagRow.className = 'hub-tags';
    const tagLines = [document.createElement('div'), document.createElement('div')];
    tagLines.forEach(line => { line.className = 'hub-tag-line'; tagRow.append(line); });
    const firstLine = Math.ceil(data.categories.length / 2);
    const tags = data.categories.map((category, i) => {
      const tag = document.createElement('span');
      tag.className = 'hub-tag';
      tag.textContent = category.title;
      tagLines[i < firstLine ? 0 : 1].append(tag);
      return tag;
    });
    const benchmarkCards = [];
    let number = 0;
    data.categories.forEach((category, categoryIndex) => category.examples.forEach((example, recordIndex) => {
      number += 1;
      const card = makeCard({
        title: category.title,
        poster: example.filmVideo || example.annotatedWeb || example.gtPoster || example.poster,
        meta: '',
        number,
        className: 'benchmark-card',
        onClick: () => openBenchmark(categoryIndex, recordIndex)
      });
      const loopVideo = card.querySelector('video');
      if (loopVideo) loopVideo.poster = example.gtPoster || example.poster;
      card.querySelector('.hub-challenge').textContent = `${category.title}`;
      card.querySelector('.hub-dataset').remove();
      card.dataset.category = String(categoryIndex);
      card.dataset.tags = String(categoryIndex);
      benchmarkCards.push(card);
      benchmarkGrid.append(card);
    }));
    benchmarkSection.append(tagRow, benchmarkGrid);
    startTagCycle(benchmarkCards, tags);
    host.append(benchmarkSection);

    const methodSection = document.createElement('section');
    methodSection.className = 'hub-section review-section';
    const groups = ['by_hard_case', 'lightwheel', 'genrobot', 'xperience10m', 'egodex'];
    methodSection.innerHTML = '<div class="hub-section-head"><h3 class="vs-title">II. <span class="vt-w">Ropedia</span><span class="vt-x">X</span>Hand<span class="vt-vs">VS</span><span class="vt-w">Other methods</span></h3><p class="gallery-lead">Blind review: the same clip annotated by Ropedia, Perceptron and NVIDIA EgoHand, next to the dataset\'s own labels.</p></div>';
    const caseName = t => t.replace(/\s*\(.*\)\s*$/, '');
    const reviewEntries = groups.flatMap(group => (blind.entries || []).filter(entry => entry.group === group));
    const datasetNames = [...new Set(reviewEntries.map(e => e.source || e.dataset))];
    const caseNames = [...new Set(reviewEntries.map(e => caseName(e.title)))];
    const [reviewTagRow, reviewTags] = tagRowOf([datasetNames, caseNames.slice(0, Math.ceil(caseNames.length / 2)), caseNames.slice(Math.ceil(caseNames.length / 2))]);
    reviewTagRow.classList.add('review-tags');
    reviewTags.slice(0, datasetNames.length).forEach(t => t.classList.add('is-dataset'));
    const reviewCards = [];
    const grid = document.createElement('div');
    grid.className = 'hub-grid review-grid';
    let methodNumber = 0;
    groups.forEach(group => (blind.entries || []).filter(entry => entry.group === group).forEach(entry => {
      methodNumber += 1;
      grid.append(makeCard({
        title: entry.title,
        poster: entry.gridUniform || entry.gridPreview || entry.grid,
        meta: entry.dataset,
        number: methodNumber,
        className: 'review-card',
        onClick: () => openComparison(entry)
      }));
      const reviewCard = grid.lastElementChild;
      const quad = document.createElement('span');
      quad.className = 'quad-labels';
      quad.setAttribute('aria-hidden', 'true');
      [['Ropedia<span class="gx">X</span>Hand', 'is-ours'], ['Perceptron', ''], ['NVIDIA EgoHand', ''], [dsHtml(entry.source || entry.dataset), '']].forEach(([text, cls], i) => {
        const tag = document.createElement('span');
        tag.className = `quad-label q${i} ${cls}`;
        tag.innerHTML = text;
        quad.append(tag);
      });
      const quadVisual = reviewCard.querySelector('.hub-card-visual');
      quadVisual.append(quad);
      const lines = reviewCard.querySelector('.hub-card-title');
      lines.innerHTML = '';
      const ds = document.createElement('span'); ds.className = 'hub-line-dataset'; ds.innerHTML = '';
      ds.insertAdjacentHTML('beforeend', dsHtml(entry.source || entry.dataset));
      const cap = document.createElement('span'); cap.className = 'hub-line-caption'; cap.textContent = caseName(entry.title);
      lines.append(ds, cap);
      reviewCard.dataset.tags = `${datasetNames.indexOf(entry.source || entry.dataset)},${datasetNames.length + caseNames.indexOf(caseName(entry.title))}`;
      reviewCards.push(reviewCard);
    }));
    methodSection.append(reviewTagRow, grid);
    startTagCycle(reviewCards, reviewTags);
    host.append(methodSection);
  }

  function showHub() {
    $('gallery-screen').hidden = false;
    $('detail-screen').hidden = true;
    $('back-gallery').hidden = true;
    dialog.scrollTo({ top: galleryScroll, behavior: 'instant' });
  }

  function mediaCard(label, source, poster, note, className, fallback = '') {
    const figure = document.createElement('figure');
    figure.className = `new-media-card ${className}`;
    const caption = document.createElement('figcaption');
    caption.innerHTML = `<strong>${label}</strong><small>${note}</small>`;
    const stage = document.createElement('div');
    stage.className = 'new-media-stage';
    const video = document.createElement('video');
    video.src = source;
    video.poster = poster;
    video.controls = true;
    video.muted = true;
    video.playsInline = true;
    video.preload = 'metadata';
    if (fallback) video.addEventListener('error', () => {
      if (!video.dataset.fallback) {
        video.dataset.fallback = '1';
        video.src = fallback;
        video.load();
      }
    }, { once: true });
    video.addEventListener('loadeddata', () => video.play().catch(() => {}), { once: true });
    stage.append(video);
    figure.append(caption, stage);
    return figure;
  }

  function fmtTime(t) { t = Math.max(0, t || 0); return `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}`; }

  function syncedPlayer(items, className) {
    const pair = document.createElement('div');
    pair.className = `bx-pair ${className}`;
    const videos = items.map(([label, src, poster, labelClass]) => {
      const card = document.createElement('figure');
      card.className = 'bx-card';
      const name = document.createElement('figcaption');
      name.className = `bx-label ${labelClass || ''}`;
      name.innerHTML = label;
      const stage = document.createElement('div');
      stage.className = 'bx-stage';
      const video = document.createElement('video');
      video.src = src; if (poster) video.poster = poster;
      video.muted = true; video.playsInline = true; video.preload = 'auto';
      stage.append(video);
      card.append(name, stage);
      pair.append(card);
      return video;
    });
    const master = videos[0], followers = videos.slice(1);
    const bar = document.createElement('div');
    bar.className = 'bx-bar';
    const play = document.createElement('button');
    play.type = 'button'; play.className = 'bx-play'; play.setAttribute('aria-label', 'Play or pause');
    const track = document.createElement('input');
    track.type = 'range'; track.min = 0; track.max = 1000; track.value = 0; track.className = 'bx-track';
    track.setAttribute('aria-label', 'Seek');
    const time = document.createElement('span');
    time.className = 'bx-time'; time.textContent = '0:00 / 0:00';
    bar.append(play, track, time);
    let seeking = false;
    const all = fn => videos.forEach(fn);
    const playAll = () => all(v => v.play().catch(() => {}));
    const setIcon = () => { play.textContent = master.paused ? '▶' : '❚❚'; };
    play.onclick = () => { if (master.paused) playAll(); else all(v => v.pause()); };
    master.addEventListener('play', setIcon); master.addEventListener('pause', setIcon);
    master.addEventListener('timeupdate', () => {
      const d = master.duration || 0;
      if (!seeking && d) track.value = String(Math.round(master.currentTime / d * 1000));
      track.style.setProperty('--p', `${d ? master.currentTime / d * 100 : 0}%`);
      time.textContent = `${fmtTime(master.currentTime)} / ${fmtTime(d)}`;
      followers.forEach(v => { if (Math.abs(v.currentTime - master.currentTime) > 0.12) v.currentTime = master.currentTime; });
    });
    master.addEventListener('ended', () => { all(v => { v.currentTime = 0; }); playAll(); });
    track.addEventListener('input', () => {
      seeking = true;
      const t = (master.duration || 0) * Number(track.value) / 1000;
      all(v => { v.currentTime = t; });
      track.style.setProperty('--p', `${Number(track.value) / 10}%`);
    });
    track.addEventListener('change', () => { seeking = false; });
    let ready = 0;
    all(v => v.addEventListener('canplay', () => { if (++ready === videos.length) playAll(); }, { once: true }));
    setIcon();
    return [pair, bar];
  }

  function detailShell(host, captionHtml, positionText, items, className, sideHtml) {
    const head = document.createElement('div');
    head.className = 'bx-head';
    const title = document.createElement('h2');
    title.id = 'detail-title'; title.tabIndex = -1; title.className = 'bx-caption';
    title.innerHTML = captionHtml;
    const position = document.createElement('span');
    position.className = 'bx-position';
    position.innerHTML = positionText;
    head.append(title, position);
    const [pair, bar] = syncedPlayer(items, className);
    const navigation = document.createElement('div');
    navigation.className = 'detail-simple-nav bx-nav';
    const prev = document.createElement('button');
    const next = document.createElement('button');
    prev.className = next.className = 'simple-nav-button';
    prev.textContent = '← Previous';
    next.textContent = 'Next →';
    prev.onclick = () => moveDetail(-1);
    next.onclick = () => moveDetail(1);
    navigation.append(prev, next);
    const layout = document.createElement('div');
    layout.className = 'bx-layout';
    const main = document.createElement('div');
    main.className = 'bx-main';
    main.append(pair, bar);
    const side = document.createElement('aside');
    side.className = 'bx-side';
    side.innerHTML = sideHtml || '';
    layout.append(main, side);
    host.append(head, layout, navigation);
    title.focus({ preventScroll: true });
  }

  function renderBenchmarkDetail(host) {
    const category = data.categories[detailCategory];
    const example = category.examples[detailRecord];
    detailShell(host, `${category.title}`, `${detailRecord + 1} / ${category.examples.length}`, [
      ['Recording', example.rawWeb || example.raw, example.poster],
      ['Annotation', example.annotatedWeb || example.annotated, example.gtPoster || example.poster, 'is-green']
    ], 'bx-two', `<p class="bx-kicker">What to look for</p><p class="bx-lead">${descriptions[category.id] || ''}</p>
      <dl class="bx-meta"><dt>GT annotations</dt><dd>Boxes, left/right, ownership, visibility and 21-joint hand keypoints.</dd>
      <dt>Source</dt><dd>${(example.source === 'Xperience-10M' || example.source === 'Ropedia internal (gen2v2)') ? '<span class="ehle">Ego Hands’ Last Exam</span>' : dsHtml(example.source)}</dd>
      <dt>Clip</dt><dd>101 frames · 20 fps · 5 s hard moment</dd></dl>`);
  }

  function entryHasPanels() { const p = detailCategory && detailCategory.panels; return !!(p && p.ours && p.perceptron && p.egohand && p.gt); }

  function renderComparisonDetail(host) {
    const entry = detailCategory;
    const panels = entry.panels || {};
    const sc = entry.scores || {};
    const row = (name, key, cls = '') => sc[key] ? `<li class="${cls}"><span>${name}</span><b>${Number(sc[key]).toFixed(2)}</b></li>` : '';
    const sideHtml = `<p class="bx-kicker">What to look for</p><p class="bx-lead">${entry.description || ''}</p>
      <p class="bx-kicker">Blind review score <small>(1–5, 3 graders)</small></p><ul class="bx-scores">${row('Ropedia<span class="gx">X</span>Hand', 'grade_ours', 'is-ours')}${row('Perceptron', 'grade_perceptron')}${row('NVIDIA EgoHand', 'grade_nvidia_egohand')}${row(dsHtml(entry.source || entry.dataset), 'grade_dataset_labels')}</ul>
      <dl class="bx-meta"><dt>Dataset</dt><dd>${dsHtml(entry.source || entry.dataset)}</dd></dl>`;
    detailShell(host, `${entry.title}`, `${dsHtml(entry.source || entry.dataset)}`, [
      ['Ropedia<span class="gx">X</span>Hand', panels.ours, '', 'is-green'],
      ['Perceptron', panels.perceptron],
      ['NVIDIA EgoHand', panels.egohand],
      [dsHtml(entry.source || entry.dataset), panels.gt]
    ], 'bx-four', sideHtml);
  }

  function renderDetail() {
    const host = $('detail-screen');
    host.replaceChildren();
    $('gallery-screen').hidden = true;
    $('detail-screen').hidden = false;
    $('back-gallery').hidden = false;
    const header = document.createElement('div');
    header.className = 'detail-simple-head';
    const kicker = document.createElement('p');
    kicker.className = 'gallery-kicker';
    const title = document.createElement('h2');
    title.id = 'detail-title';
    title.tabIndex = -1;
    const position = document.createElement('span');
    position.className = 'detail-simple-position';
    const media = document.createElement('div');
    media.className = 'new-detail-media';
    const context = document.createElement('aside');
    context.className = 'new-detail-context';

    if (detailKind === 'benchmark') {
      renderBenchmarkDetail(host);
      return;
    } else if (entryHasPanels()) {
      renderComparisonDetail(host);
      return;
    } else {
      const entry = detailCategory;
      kicker.textContent = `${entry.dataset.toUpperCase()} / METHOD COMPARISON`;
      title.textContent = entry.title;
      position.textContent = entry.dataset;
      const stage = document.createElement('div');
      stage.className = 'compare-stage';
      const video = document.createElement('video');
      video.src = entry.grid;
      video.muted = true; video.loop = true; video.autoplay = true; video.playsInline = true; video.controls = true;
      video.addEventListener('loadeddata', () => video.play().catch(() => {}), { once: true });
      stage.append(video);
      const legend = document.createElement('div');
      legend.className = 'compare-legend';
      legend.innerHTML = `<p class="new-detail-description">${entry.description}</p>`;
      media.className = 'compare-media';
      media.append(stage, legend);
    }
    header.append(kicker, title, position);
    const layout = document.createElement('div');
    layout.className = detailKind === 'benchmark' ? 'new-detail-layout' : 'compare-layout';
    if (detailKind === 'benchmark') layout.append(media, context); else layout.append(media);
    host.append(header, layout);
    const navigation = document.createElement('div');
    navigation.className = 'detail-simple-nav';
    const prev = document.createElement('button');
    const next = document.createElement('button');
    prev.className = next.className = 'simple-nav-button';
    prev.textContent = '← Previous';
    next.textContent = 'Next →';
    prev.onclick = () => moveDetail(-1);
    next.onclick = () => moveDetail(1);
    navigation.append(prev, next);
    host.append(navigation);
    title.focus({ preventScroll: true });
  }

  function openBenchmark(category, record) {
    galleryScroll = dialog.scrollTop;
    detailKind = 'benchmark';
    detailCategory = category;
    detailRecord = record;
    openDialog();
    renderDetail();
    dialog.scrollTo({ top: 0, behavior: 'instant' });
  }

  function openComparison(entry) {
    galleryScroll = dialog.scrollTop;
    detailKind = 'comparison';
    detailCategory = entry;
    openDialog();
    renderDetail();
    dialog.scrollTo({ top: 0, behavior: 'instant' });
  }

  function moveDetail(step) {
    if (detailKind === 'comparison') {
      const entries = blind.entries;
      const index = entries.indexOf(detailCategory);
      detailCategory = entries[(index + step + entries.length) % entries.length];
    } else {
      const all = data.categories.flatMap((category, categoryIndex) => category.examples.map((_, recordIndex) => ({ categoryIndex, recordIndex })));
      const index = all.findIndex(item => item.categoryIndex === detailCategory && item.recordIndex === detailRecord);
      const next = all[(index + step + all.length) % all.length];
      detailCategory = next.categoryIndex;
      detailRecord = next.recordIndex;
    }
    renderDetail();
  }

  $('back-gallery').onclick = () => {
    showHub();
    dialog.scrollTo({ top: galleryScroll, behavior: 'instant' });
  };
  $('close-viewer').onclick = () => dialog.close();
  dialog.addEventListener('close', () => opener?.focus?.({ preventScroll: true }));
  document.addEventListener('xhand:open-case', async () => {
    openDialog();
    await loadData();
    showHub();
  });
  $('release-gallery').onclick = async () => {
    openDialog();
    await loadData();
    showHub();
  };
  $('x-entry').onclick = async () => {
    openDialog();
    await loadData();
    showHub();
  };
  loadData();
})();
