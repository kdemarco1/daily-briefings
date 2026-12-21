(() => {
  'use strict';
  const labels = { space: 'Space', technology: 'Technology', ai: 'AI', cybersecurity: 'Cybersecurity', world: 'World Events' };
  const abbreviations = new Set('jan feb mar apr jun jul aug sep sept oct nov dec inc corp co ltd mr mrs ms dr st vs no u.s u.k e.g i.e etc'.split(' '));
  const byId = id => document.getElementById(id);
  let loading = false;

  function element(tag, text, className) {
    const node = document.createElement(tag);
    if (text) node.textContent = text;
    if (className) node.className = className;
    return node;
  }

  function safeUrl(value) {
    try {
      const url = new URL(value);
      return ['https:', 'http:'].includes(url.protocol) ? url : null;
    } catch { return null; }
  }

  function summary(raw) {
    const text = raw.replace(/\s+/g, ' ').trim();
    const sentences = [];
    let start = 0;
    for (const match of text.matchAll(/([.!?])["'”’)]*(?=\s|$)/g)) {
      const end = match.index + match[0].length;
      const word = text.slice(start, match.index).trimEnd().split(/\s+/).pop().replace(/^[("'“‘]+/, '').toLowerCase();
      if (match[1] === '.' && (abbreviations.has(word) || /^[a-z]$/i.test(word) || text[match.index - 1] === '.')) continue;
      const sentence = text.slice(start, end).trim();
      start = end;
      if (!sentence || /^(?:read more|click here|watch now|here['’]s (?:what|how|why))\b/i.test(sentence)) continue;
      sentences.push(sentence);
      if (sentences.length === 2) break;
    }
    const joined = sentences.join(' ');
    return joined && joined.length <= 320 ? joined : sentences[0] || text;
  }

  function ago(time) {
    const minutes = Math.max(1, Math.round((Date.now() - time) / 60000));
    if (minutes < 60) return minutes + 'm ago';
    if (minutes < 1440) return Math.round(minutes / 60) + 'h ago';
    if (minutes < 10080) return Math.round(minutes / 1440) + 'd ago';
    return new Date(time).toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
  }

  function collect(data) {
    const seen = new Set();
    const items = [];
    for (const [topic, briefing] of Object.entries(data.briefings || {})) {
      for (const story of Array.isArray(briefing?.developments) ? briefing.developments : []) {
        const url = safeUrl(story?.sources?.[0]);
        if (!url || typeof story.headline !== 'string' || !story.headline.trim()) continue;
        const key = url.hostname.replace(/^www\./, '') + url.pathname.replace(/\/$/, '');
        if (seen.has(key)) continue;
        seen.add(key);
        items.push({ topic, story, url, time: Date.parse(story.published_at) || 0 });
      }
    }
    return items.sort((a, b) => b.time - a.time).slice(0, 30);
  }

  function picture(story, host) {
    const candidates = [...new Set([story.image, ...(Array.isArray(story.images) ? story.images : [])])]
      .map(safeUrl).filter(url => url?.protocol === 'https:');
    if (!candidates.length) return null;
    const figure = element('figure');
    const img = element('img');
    img.alt = '';
    img.loading = 'lazy';
    img.decoding = 'async';
    img.referrerPolicy = 'no-referrer';
    const next = () => {
      const candidate = candidates.shift();
      if (candidate) img.src = candidate.href;
      else figure.remove();
    };
    img.addEventListener('error', next);
    img.addEventListener('load', () => {
      if (img.naturalWidth < 400) next();
      else img.style.maxWidth = 'min(100%, ' + img.naturalWidth + 'px)';
    });
    figure.append(img, element('figcaption', 'Image via ' + host));
    next();
    return figure;
  }

  function link(text, url, className) {
    const anchor = element('a', text, className);
    anchor.href = url.href;
    anchor.target = '_blank';
    anchor.rel = 'noopener noreferrer';
    return anchor;
  }

  function card({ topic, story, url, time }) {
    const host = url.hostname.replace(/^www\./, '');
    const article = element('article');
    const heading = element('h2');
    heading.append(link(story.headline, url));
    article.append(element('div', labels[topic] || topic, 'topic ' + topic), heading,
      element('p', [host, time ? ago(time) : ''].filter(Boolean).join(' · '), 'meta'));
    const figure = picture(story, host);
    if (figure) article.append(figure);
    const text = typeof story.what_happened === 'string' && story.what_happened.trim();
    if (text && !/^(the feed supplied|the source published)/i.test(text)) article.append(element('p', summary(text), 'summary'));
    article.append(link('Read the full article at ' + host + ' →', url, 'read'));
    return article;
  }

  async function load() {
    if (loading) return;
    loading = true;
    const button = byId('refresh');
    const status = byId('status');
    const feed = byId('feed');
    if (button) button.disabled = true;
    status.textContent = 'Loading articles…';
    try {
      const response = await fetch('data/latest.json?ts=' + Date.now(), { cache: 'no-store' });
      if (!response.ok) throw new Error('HTTP ' + response.status);
      const data = await response.json();
      const items = collect(data);
      feed.replaceChildren(...items.map(card));
      const date = new Date(data.last_checked_at || data.generated_at);
      byId('updated').textContent = Number.isNaN(date.getTime()) ? '' : 'Updated ' +
        date.toLocaleString(undefined, { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' });
      status.textContent = items.length ? '' : 'No articles available right now.';
    } catch (error) {
      console.error('Could not load the news feed', error);
      status.textContent = feed.children.length ? 'Could not refresh. Showing the last loaded articles.' : 'Could not load articles.';
    } finally {
      loading = false;
      if (button) button.disabled = false;
    }
  }
  function start() {
    byId('refresh')?.addEventListener('click', load);
    load();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start, { once: true });
  else start();
})();
