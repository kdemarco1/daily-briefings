(() => {
  'use strict';
  const LABELS = { space: 'Space', technology: 'Technology', ai: 'AI', cybersecurity: 'Cybersecurity', world: 'World Events' };
  const SHORT = { space: 'SPACE', technology: 'TECH', ai: 'AI', cybersecurity: 'SEC', world: 'WORLD' };
  const MAX = 30, SAVE_KEY = 'kdb-saved-v1';
  const ABBR = new Set(['jan','feb','mar','apr','jun','jul','aug','sep','sept','oct','nov','dec',
    'inc','corp','co','ltd','mr','mrs','ms','dr','st','vs','no','u.s','u.k','e.g','i.e','etc']);
  const $ = id => document.getElementById(id);
  let loading = false, data = null, showSaved = false;

  // ---- Saved stories (stored only in this browser) ----
  function readSaved() {
    try { const v = JSON.parse(localStorage.getItem(SAVE_KEY) || '[]'); return Array.isArray(v) ? v : []; }
    catch { return []; }
  }
  function writeSaved(list) { try { localStorage.setItem(SAVE_KEY, JSON.stringify(list.slice(0, 200))); } catch {} }
  const isSaved = href => readSaved().some(s => s.href === href);
  function toggleSaved(item) {
    const list = readSaved(), i = list.findIndex(s => s.href === item.href);
    if (i >= 0) list.splice(i, 1);
    else list.unshift({ href: item.href, headline: item.headline, topic: item.topic, time: item.time, summary: item.summary, image: item.image });
    writeSaved(list);
  }

  // ---- Helpers ----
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
  function link(href, text) {
    const a = el('a', text); a.href = href; a.target = '_blank'; a.rel = 'noopener noreferrer'; return a;
  }
  function describe(raw) {
    const text = String(raw || '').replace(/\s+/g, ' ').trim();
    const out = []; let start = 0;
    for (let i = 0; i < text.length && out.length < 2; i++) {
      const ch = text[i];
      if (ch !== '.' && ch !== '!' && ch !== '?') continue;
      if (text[i + 1] !== undefined && text[i + 1] !== ' ') continue;
      const word = text.slice(start, i).trim().split(' ').pop().replace(/^[("'“‘]+/, '').toLowerCase();
      if (ch === '.' && (ABBR.has(word) || word.length === 1 || /^\d+$/.test(word))) continue;
      const s = text.slice(start, i + 1).trim(); start = i + 1;
      if (!s || /^(read more|click here|watch now)\b/i.test(s)) continue;
      if (out.length === 1 && out[0].length + s.length > 300) break;
      out.push(s);
    }
    if (out.length) return out.join(' ');
    return text.length <= 220 ? text : text.slice(0, 220).replace(/\s+\S*$/, '') + '…';
  }
  function ago(ms) {
    if (!ms) return '';
    const mins = Math.round((Date.now() - ms) / 60000);
    if (mins < 60) return Math.max(mins, 1) + 'm ago';
    if (mins < 1440) return Math.round(mins / 60) + 'h ago';
    if (mins < 10080) return Math.round(mins / 1440) + 'd ago';
    return new Date(ms).toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
  }
  const host = href => { try { return new URL(href).hostname.replace(/^www\./, ''); } catch { return ''; } };

  // ---- Data ----
  function collect(json) {
    const seen = new Set(), items = [];
    for (const [topic, briefing] of Object.entries(json?.briefings || {})) {
      for (const story of Array.isArray(briefing?.developments) ? briefing.developments : []) {
        const url = safeUrl(Array.isArray(story?.sources) ? story.sources[0] : '');
        if (!url || typeof story.headline !== 'string' || !story.headline.trim()) continue;
        const key = url.hostname.replace(/^www\./, '') + url.pathname.replace(/\/$/, '');
        if (seen.has(key)) continue;
        seen.add(key);
        const text = typeof story.what_happened === 'string' ? story.what_happened.trim() : '';
        const img = safeUrl(story.image);
        items.push({
          topic, href: url.href, headline: story.headline.trim(),
          time: new Date(story.published_at || 0).getTime() || 0,
          summary: text && !/^(the feed supplied|the source published)/i.test(text) ? describe(text) : '',
          image: img && img.protocol === 'https:' ? img.href : ''
        });
      }
    }
    return items.sort((a, b) => b.time - a.time).slice(0, MAX);
  }

  // ---- Rendering ----
  function thumb(item) {
    const box = el('div', SHORT[item.topic] || '•', 'thumb');
    if (item.image) {
      const img = el('img'); img.alt = ''; img.loading = 'lazy'; img.decoding = 'async'; img.referrerPolicy = 'no-referrer';
      img.addEventListener('load', () => { if (img.naturalWidth >= 160) { box.textContent = ''; box.append(img); } }, { once: true });
      img.src = item.image; // stays a colored placeholder until a sharp-enough image loads
    }
    return box;
  }
  function starButton(item) {
  const star = el('button', '', 'star');
  star.type = 'button';
  const paint = () => {
    const on = isSaved(item.href);
    star.textContent = on ? '★' : '☆';
    star.setAttribute('aria-pressed', String(on));
    star.setAttribute('aria-label', (on ? 'Remove from saved: ' : 'Save for later: ') + item.headline);
  };
  star.addEventListener('click', () => { toggleSaved(item); paint(); updateSavedButton(); if (showSaved) render(); });
  paint();
  return star;
}
  function card(item) {
    const art = el('article', '', 'card ' + item.topic);
    const body = el('div');
    body.append(el('div', LABELS[item.topic] || item.topic, 'topic'));
    const h = el('h3'); h.append(link(item.href, item.headline)); body.append(h);
    body.append(el('div', [host(item.href), ago(item.time)].filter(Boolean).join(' · '), 'meta'));
    if (item.summary) body.append(el('p', item.summary, 'summary'));
    const side = el('div', '', 'side');
    side.append(thumb(item));
    const star = el('button', '', 'star'); star.type = 'button';
    const paint = () => {
      const on = isSaved(item.href);
      star.textContent = on ? '★' : '☆';
      star.setAttribute('aria-pressed', String(on));
      star.setAttribute('aria-label', (on ? 'Remove from saved: ' : 'Save for later: ') + item.headline);
    };
    star.addEventListener('click', () => { toggleSaved(item); paint(); updateSavedButton(); if (showSaved) render(); });
    paint(); side.append(star);
    art.append(body, side);
    return art;
  }
  function topStories(items) {
    const picks = [], used = new Set();
    for (const item of items) {
      if (used.has(item.topic)) continue;
      used.add(item.topic); picks.push(item);
      if (picks.length === 5) break;
    }
    return picks;
  }
  function updateSavedButton() {
    const n = readSaved().length, b = $('saved-toggle');
    b.textContent = (showSaved ? '★ Saved' : '☆ Saved') + (n ? ` (${n})` : '');
    b.setAttribute('aria-pressed', String(showSaved));
  }
  function render() {
    updateSavedButton();
    const feed = $('feed'), top = $('top'), list = $('top-list');
    if (showSaved) {
      const saved = readSaved();
      top.hidden = true;
      feed.replaceChildren(...saved.map(card));
      $('status').textContent = saved.length ? `${saved.length} saved ${saved.length === 1 ? 'story' : 'stories'}` : 'No saved stories yet. Tap ☆ on any story to save it.';
      return;
    }
    const items = collect(data);
    const picks = topStories(items), pickSet = new Set(picks.map(p => p.href));
    list.replaceChildren(...picks.map(item => {
      const li = el('li', '', item.topic);
      li.append(el('div', LABELS[item.topic] || item.topic, 'topic'), link(item.href, item.headline),
          el('div', [host(item.href), ago(item.time)].filter(Boolean).join(' · '), 'meta'), starButton(item));
      return li;
    }));
    top.hidden = picks.length < 2;
    const rest = top.hidden ? items : items.filter(i => !pickSet.has(i.href));
    feed.replaceChildren(...rest.map(card));
    $('status').textContent = items.length ? '' : 'No articles available right now.';
    const d = new Date(data?.last_checked_at || data?.generated_at || 0);
    const when = Number.isNaN(d.getTime()) || !d.getTime() ? '' : d.toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' });
    $('updated').textContent = items.length ? `${items.length} stories${when ? ' · updated ' + when : ''}` : '';
  }
  async function load() {
    if (loading) return;
    loading = true; $('refresh').disabled = true;
    if (!data) $('status').textContent = 'Loading articles…';
    try {
      const res = await fetch('data/latest.json?ts=' + Date.now(), { cache: 'no-store' });
      if (!res.ok) throw new Error('HTTP ' + res.status);
      data = await res.json();
      render();
    } catch {
      $('status').textContent = data ? 'Could not refresh. Showing the last loaded articles.' : 'Could not load articles.';
    } finally { loading = false; $('refresh').disabled = false; }
  }
  // ---- Light/dark theme (dark is the default; same storage key as before) ----
  const THEME_KEY = 'daily-briefings:theme';
  function applyTheme(theme) {
    document.documentElement.dataset.theme = theme;
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', theme === 'light' ? '#faf9f6' : '#101521');
    const btn = $('reader-theme');
    if (btn) {
      const label = theme === 'dark' ? 'Dark mode. Switch to light mode' : 'Light mode. Switch to dark mode';
      btn.setAttribute('aria-label', label);
      btn.title = label;
    }
  }
  applyTheme(document.documentElement.dataset.theme === 'light' ? 'light' : 'dark');
  $('reader-theme')?.addEventListener('click', () => {
    const next = document.documentElement.dataset.theme === 'light' ? 'dark' : 'light';
    applyTheme(next);
    try { localStorage.setItem(THEME_KEY, next); } catch {}
  });

  $('refresh').addEventListener('click', load);
  $('saved-toggle').addEventListener('click', () => { showSaved = !showSaved; render(); });
  load();
})();
