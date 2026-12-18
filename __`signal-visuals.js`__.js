(() => {
  'use strict';
  const root = document.getElementById('articles');
  if (!root) return;
  const style = document.createElement('style');
  style.textContent = `
  :root{--space-color:#c9b5ff;--technology-color:#9ed5ff;--ai-color:#f4b4e8;--cybersecurity-color:#ffc48a;--world-color:#9be5c4}
  @media(prefers-color-scheme:light){:root{--space-color:#553594;--technology-color:#125f90;--ai-color:#893272;--cybersecurity-color:#8a450b;--world-color:#17684e}}
  :is([data-category=space],[data-signal-topic=space]){--topic-color:var(--space-color)}
  :is([data-category=technology],[data-signal-topic=technology]){--topic-color:var(--technology-color)}
  :is([data-category=ai],[data-signal-topic=ai]){--topic-color:var(--ai-color)}
  :is([data-category=cybersecurity],[data-signal-topic=cybersecurity]){--topic-color:var(--cybersecurity-color)}
  :is([data-category=world],[data-signal-topic=world]){--topic-color:var(--world-color)}
  nav button[data-category]{color:var(--topic-color,var(--fg));min-height:36px}
  nav button[data-category][aria-pressed=true]{border-color:var(--topic-color,var(--accent))}
  #articles section[data-signal-topic]>h2{color:var(--topic-color);border-inline-start:3px solid var(--topic-color);padding-inline-start:.55rem}
  #articles section[data-signal-topic] h3 a{color:var(--topic-color)}
  .signal-article-photo{margin:.55rem 0 .15rem;max-width:100%}
  .signal-article-photo img{display:block;width:min(100%,40rem);max-height:22rem;object-fit:contain;object-position:left center;border-radius:.5rem}
  .signal-article-photo figcaption{font-size:.75rem;color:var(--dim);margin-top:.2rem}
  `;
  document.head.append(style);
  const topics = new Map(Array.from(document.querySelectorAll('nav [data-category]'), t => [t.textContent.trim().toLowerCase(),t.dataset.category]));
  let images = new Map();
  const checked = new WeakSet();
  function https(value) {
    if (typeof value !== 'string' || !value.trim()) return null;
    try {const u = new URL(value); return u.protocol === 'https:' && !u.username && !u.password && !u.port ? u : null;}
    catch {return null;}
  }
  function key(u) {
    const v = new URL(u);
    v.hash = '';
    for (const k of [...v.searchParams.keys()]) if (/^(utm_|fbclid$|gclid$)/i.test(k)) v.searchParams.delete(k);
    v.searchParams.sort();
    return v.href.replace(/\/(?=\?|$)/,'');
  }
  function update() {
    const active = document.querySelector('nav [data-category][aria-pressed="true"]')?.dataset.category;
    for (const section of root.querySelectorAll('section')) {
      const heading = section.querySelector('h2');
      if (!heading) continue;
      const name = [...heading.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join('').trim().toLowerCase();
      const topic = topics.get(name) || (active !== 'all' ? active : undefined);
      if (!topic) continue;
      if (section.dataset.signalTopic !== topic) section.dataset.signalTopic = topic;
      if (active === 'all' || !active) continue;
      // Only one approved lead image in a topic view. No remote image on All.
      if (section.querySelector('.signal-article-photo')) continue;
      for (const article of section.querySelectorAll('article')) {
        if (checked.has(article)) continue;
        const headline = article.querySelector('h3 a');
        const link = https(headline?.href);
        const row = link && images.get(key(link));
        if (!row) continue;
        checked.add(article);
        const figure = document.createElement('figure');
        figure.className = 'signal-article-photo';
        const img = document.createElement('img');
        img.alt = row.alt; img.loading = 'lazy'; img.decoding = 'async'; img.referrerPolicy = 'no-referrer';
        img.addEventListener('error', () => figure.remove(), {once:true});
        const caption = document.createElement('figcaption'); caption.textContent = row.credit;
        figure.append(img, caption); img.src = row.image.href;
        const details = article.querySelector('details');
        if (details) article.insertBefore(figure, details); else article.append(figure);
        break;
      }
    }
  }
  new MutationObserver(update).observe(root, {childList:true,subtree:true});
  update();
  fetch('./article-images.json', {cache:'no-cache'}).then(r => r.ok ? r.json() : []).then(rows => {
    for (const row of Array.isArray(rows) ? rows.slice(0,100) : []) {
      const article = https(row?.article), image = https(row?.image);
      if (article && image && typeof row.alt === 'string' && row.alt.trim()
        && typeof row.credit === 'string' && row.credit.trim()) {
        images.set(key(article), {image, alt:row.alt.trim().slice(0,300), credit:row.credit.trim().slice(0,300)});
      }
    }
    update();
  }).catch(() => {}); // Colors and article text still work without an image list.
})();
