(() => {
  'use strict';
  const LABELS = { space: 'Space', technology: 'Technology', ai: 'AI', cybersecurity: 'Cybersecurity', world: 'World Events' };
  const MAX = 30;
  const ABBR = new Set(['jan','feb','mar','apr','jun','jul','aug','sep','sept','oct','nov','dec',
    'inc','corp','co','ltd','mr','mrs','ms','dr','st','vs','no','u.s','u.k','e.g','i.e','etc']);
  const $ = id => document.getElementById(id);
  let loading = false;

  function el(tag, text, className) {
    const n = document.createElement(tag);
    if (text) n.textContent = text;
    if (className) n.className = className;
    return n;
  }
  function safeUrl(value) {
    try { const u = new URL(value); return u.protocol === 'https:' || u.protocol === 'http:' ? u : null; }
    catch { return null; }
  }
function firstSentence(raw) {
  const text = String(raw || '').replace(/\s+/g, ' ').trim();
  const sentences = [];
  let start = 0;

  for (const match of text.matchAll(/([.!?])["'”’)]*(?=\s|$)/g)) {
    const end = match.index + match[0].length;
    const before = text.slice(start, match.index).trimEnd();
    const word = before.split(/\s+/).pop()?.replace(/^[("'“‘]+/, '').toLowerCase();

    if (match[1] === '.' &&
        (ABBR.has(word) || /^[a-z]$/i.test(word) || text[match.index - 1] === '.')) {
      continue;
    }

    const sentence = text.slice(start, end).trim();
    start = end;
    if (!sentence || /^(?:read more|click here|watch now|here['’]s (?:what|how|why))\b/i.test(sentence)) {
      continue;
    }
    sentences.push(sentence);
    if (sentences.length === 2) break;
  }

  if (sentences.length === 2 && sentences.join(' ').length <= 320) {
    return sentences.join(' ');
  }
  return sentences[0] || text;
}
  }
  function ago(iso) {
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return '';
    const mins = Math.round((Date.now() - d.getTime()) / 60000);
    if (mins < 60) return Math.max(mins, 1) + 'm ago';
    if (mins < 1440) return Math.round(mins / 60) + 'h ago';
    if (mins < 10080) return Math.round(mins / 1440) + 'd ago';
    return d.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
  }

  function collect(data) {
    const seen = new Set(), items = [];
    for (const [topic, briefing] of Object.entries(data.briefings || {})) {
      for (const story of Array.isArray(briefing?.developments) ? briefing.developments : []) {
        const url = safeUrl(Array.isArray(story?.sources) ? story.sources[0] : '');
        if (!url || typeof story.headline !== 'string' || !story.headline.trim()) continue;
        const key = url.hostname.replace(/^www\./, '') + url.pathname.replace(/\/$/, '');
        if (seen.has(key)) continue;
        seen.add(key);
        const time = new Date(story.published_at || 0).getTime() || 0;
        items.push({ topic, story, url, time });
      }
    }
    return items.sort((a, b) => b.time - a.time).slice(0, MAX);
  }

  function card({ topic, story, url, time }) {
    const host = url.hostname.replace(/^www\./, '');
    const art = el('article');
    art.append(el('div', LABELS[topic] || topic, 'topic ' + topic));
    const h = el('h2'); const a = el('a', story.headline);
    a.href = url.href; a.target = '_blank'; a.rel = 'noopener noreferrer';
    h.append(a); art.append(h);
    art.append(el('p', [host, time ? ago(story.published_at) : ''].filter(Boolean).join(' · '), 'meta'));
    const img = safeUrl(story.image);
    if (img && img.protocol === 'https:') {
      const fig = el('figure'); const pic = el('img');
      pic.src = img.href; pic.alt = ''; pic.loading = 'lazy'; pic.decoding = 'async'; pic.referrerPolicy = 'no-referrer';
      pic.addEventListener('load', () => {
  if (pic.naturalWidth < 400) {
    fig.remove();
    return;
  }
  pic.style.maxWidth = `${Math.floor(pic.naturalWidth / 1.5)}px`;
}, { once: true });
      pic.addEventListener('error', () => fig.remove(), { once: true });
      fig.append(pic, el('figcaption', 'Image: ' + host)); art.append(fig);
    }
    const text = typeof story.what_happened === 'string' ? story.what_happened.trim() : '';
    if (text && !/^(the feed supplied|the source published)/i.test(text)) art.append(el('p', firstSentence(text), 'summary'));
    const read = el('a', 'Read the full article at ' + host + ' →', 'read');
    read.href = url.href; read.target = '_blank'; read.rel = 'noopener noreferrer';
    art.append(read);
    return art;
  }

  async function load() {
    if (loading) return;
    loading = true; $('refresh').disabled = true; $('status').textContent = 'Loading articles…';
    try {
      const res = await fetch('data/latest.json?ts=' + Date.now(), { cache: 'no-store' });
      if (!res.ok) throw new Error('HTTP ' + res.status);
      const data = await res.json();
      const items = collect(data);
      $('feed').replaceChildren(...items.map(card));
      const d = new Date(data.last_checked_at || data.generated_at);
      $('updated').textContent = Number.isNaN(d.getTime()) ? '' :
        'Updated ' + d.toLocaleString(undefined, { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' });
      $('status').textContent = items.length ? '' : 'No articles available right now.';
    } catch {
      $('status').textContent = $('feed').children.length ? 'Could not refresh. Showing the last loaded articles.' : 'Could not load articles.';
    } finally { loading = false; $('refresh').disabled = false; }
  }
  $('refresh').addEventListener('click', load);
  load();
})();
