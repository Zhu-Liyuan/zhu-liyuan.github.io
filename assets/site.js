function el(tag, className, ...children) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.append(...children);
  return node;
}

function link(text, href, className = '') {
  const anchor = el('a', className, text);
  anchor.href = href;
  return anchor;
}

function rich(parts) {
  return parts.map(part => typeof part === 'string' ? part : link(part.text, part.href));
}

function links(items, className) {
  return el('div', className, ...items.map(item => link(item.text, item.href)));
}

function heading(tag, text, legacyAnchor) {
  const title = el(tag, '', text);
  if (legacyAnchor) title.id = legacyAnchor;
  return title;
}

function profile(person) {
  const info = el('div', 'intro',
    heading('h1', person.name, person.legacyAnchor),
    ...person.bio.map(parts => el('p', '', ...rich(parts))),
    el('p', 'office', person.office),
    links(person.links, 'contacts')
  );
  const photo = el('img', 'portrait');
  Object.assign(photo, person.avatar, {fetchPriority: 'high'});
  return el('section', 'profile', info, photo);
}

function teaser(media) {
  if (media.src.endsWith('.mp4')) {
    const video = el('video', 'teaser');
    Object.assign(video, {src: media.src, poster: media.poster, muted: true,
      loop: true, playsInline: true, preload: 'none'});
    video.setAttribute('aria-label', media.alt);
    return video;
  }
  const image = el('img', 'teaser');
  Object.assign(image, {src: media.poster || media.src, alt: media.alt, loading: 'lazy'});
  if (media.src.endsWith('.gif')) {
    image.dataset.animation = media.src;
    image.dataset.poster = media.poster;
  }
  return image;
}

function publication(paper, owner) {
  const authors = el('p', 'authors');
  paper.authors.forEach(({name, href}, index) => {
    if (index) authors.append(', ');
    const author = href ? link(name, href) : name;
    authors.append(name.replace(/\*+$/, '') === owner ? el('strong', '', author) : author);
  });
  if (paper.authorNote) authors.append(' ', paper.authorNote);
  const title = paper.localProject ? link(paper.title, paper.localProject) : paper.title;
  const detail = el('div', 'paper-detail');
  if (paper.venue) detail.append(el('p', 'venue', ...rich(paper.venue)));
  detail.append(el('h3', '', title), authors);
  if (paper.summary) detail.append(el('p', 'summary', paper.summary));
  detail.append(links(paper.links, 'resources'));
  const article = el('article', 'paper', el('div', 'frame', teaser(paper.teaser)), detail);
  article.id = paper.slug;
  return article;
}

function record(id, group) {
  const section = el('section', 'record',
    heading('h2', group.heading, group.legacyAnchor),
    el('ul', '', ...group.items.map(parts => el('li', '', ...rich(parts))))
  );
  section.id = id;
  return section;
}

function motion(animations) {
  if (!animations.length) return;
  const preference = matchMedia('(prefers-reduced-motion: reduce)');
  const visible = new Set();
  function update() {
    for (const media of animations) {
      const playing = !preference.matches && !document.hidden && visible.has(media);
      if (media instanceof HTMLImageElement) {
        const src = playing ? media.dataset.animation : media.dataset.poster;
        if (media.getAttribute('src') !== src) media.src = src;
      } else if (playing) {
        media.play().catch(() => {});
      } else {
        media.pause();
      }
    }
  }
  const observer = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (entry.isIntersecting) visible.add(entry.target);
      else visible.delete(entry.target);
    }
    update();
  });
  for (const media of animations) observer.observe(media);
  preference.addEventListener('change', update);
  document.addEventListener('visibilitychange', update);
  update();
}

async function showPortfolio() {
  const response = await fetch('data/site.json');
  if (!response.ok) throw new Error('Portfolio data could not be loaded.');
  const data = await response.json();
  const sectionHead = el('div', 'section-head',
    heading('h2', data.research.heading, data.research.legacyAnchor),
    el('p', 'research-note', data.research.note)
  );
  const publications = el('section', 'research', sectionHead,
    ...data.publications.map(paper => publication(paper, data.profile.name)));
  publications.id = 'publications';
  const portfolio = document.getElementById('portfolio');
  portfolio.replaceChildren(profile(data.profile), publications,
    ...['awards', 'talks', 'experience', 'service'].map(id => record(id, data[id])));
  document.getElementById('footer-text').textContent = data.footer;
  motion(publications.querySelectorAll('video, img[data-animation]'));
  document.getElementById(location.hash.slice(1))?.scrollIntoView();
}

showPortfolio().catch(error => {
  console.error(error);
  document.getElementById('portfolio').replaceChildren(el('p', '',
    'The portfolio could not be loaded. ', link('View the site data', 'data/site.json'), '.'));
});
