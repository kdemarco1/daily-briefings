(() => {
  'use strict';
  const LABELS = { space: 'Space', technology: 'Technology', ai: 'AI', cybersecurity: 'Cybersecurity', world: 'World Events' };
  const SHORT = { space: 'SPACE', technology: 'TECH', ai: 'AI', cybersecurity: 'SEC', world: 'WORLD' };
  const MAX = 30, SAVE_KEY = 'kdb-saved-v1', THEME_KEY = 'daily-briefings:theme';
  const ABBR = new Set(['jan','feb','mar','apr','jun','jul','aug','sep','sept','oct','nov','dec',
    'inc','corp','co','ltd','mr','mrs','ms','dr','st','vs','no','u.s','u.k','e.g','i.e','etc']);
  const $ = id => document.getElementById(id);
  const setText = (id, t) => { const n = $(id); if (n) n.textContent = t; };
  let loading = false, data = null, showSaved = false;

  // ---- Saved stories (kept in this browser) ----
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

  // ---- Data: every story, newest first, no duplicates ----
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

  // ---- Cards ----
  function thumb(item) {
    const box = el('div', '', 'thumb');
    const label = el('span', SHORT[item.topic] || '•');
    box.append(label);
    if (item.image) {
      const img = el('img');
      img.alt = '';
      img.decoding = 'async';
      img.referrerPolicy = 'no-referrer';
      img.hidden = true;
      img.addEventListener('load', () => {
        if (img.naturalWidth >= 160) { img.hidden = false; label.remove(); }
        else img.remove();
      }, { once: true });
      img.addEventListener('error', () => img.remove(), { once: true });
      box.append(img);
      img.src = item.image;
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
    side.append(thumb(item), starButton(item));
    art.append(body, side);
    return art;
  }

  function updateSavedButton() {
    const b = $('saved-toggle');
    if (!b) return;
    const n = readSaved().length;
    b.textContent = (showSaved ? '★ Saved' : '☆ Saved') + (n ? ` (${n})` : '');
    b.setAttribute('aria-pressed', String(showSaved));
  }
  function render() {
    updateSavedButton();
    const feed = $('feed');
    if (!feed) return;
    if (showSaved) {
      const saved = readSaved();
      feed.replaceChildren(...saved.map(card));
      setText('status', saved.length ? `${saved.length} saved ${saved.length === 1 ? 'story' : 'stories'}` : 'No saved stories yet. Tap ☆ on any story to save it.');
      return;
    }
    const items = collect(data);
    feed.replaceChildren(...items.map(card));
    setText('status', items.length ? '' : 'No articles available right now.');
    const d = new Date(data?.last_checked_at || data?.generated_at || 0);
        const when = !d.getTime() || Number.isNaN(d.getTime())
      ? ''
      : d.toLocaleString(undefined, {
          month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit'
        });
    setText('updated', items.length ? `${items.length} stories${when ? ' · updated ' + when : ''}` : '');
  }
  let lastCheck = 0;

  async function load() {
    if (loading) return;
    loading = true;

    const button = $('refresh');
    if (button) button.disabled = true;
    setText('status', data ? 'Checking for updates…' : 'Loading articles…');

    try {
      const res = await fetch('data/latest.json?ts=' + Date.now(), {
        cache: 'no-store'
      });
      if (!res.ok) throw new Error('HTTP ' + res.status);

      const next = await res.json();
      if (!next?.briefings || typeof next.briefings !== 'object' ||
          Array.isArray(next.briefings)) {
        throw new Error('The published feed is missing its briefings.');
      }

      const previousLinks = data
        ? new Set(collect(data).map(item => item.href))
        : null;

      data = next;
      render();
      lastCheck = Date.now();

      const checkedAt = new Date(lastCheck).toLocaleTimeString(undefined, {
        hour: 'numeric', minute: '2-digit'
      });
      const items = collect(data);
      let message = `Checked at ${checkedAt}`;

      if (!items.length) {
        message += ' · No published stories available.';
      } else if (previousLinks) {
        const added = items.filter(item => !previousLinks.has(item.href)).length;
        message += added
          ? ` · ${added} new ${added === 1 ? 'story' : 'stories'}`
          : ' · No new stories';
      }

      if (showSaved) {
        // Keep the saved-story count or empty-state instructions visible.
        const savedStatus = $('status')?.textContent;
        if (savedStatus) message += ' · ' + savedStatus;
      }
      setText('status', message);
    } catch (err) {
      console.error('Daily Briefings:', err);
      setText('status', showSaved
        ? 'Could not refresh the live feed. Your saved stories are still available.'
        : data
          ? 'Could not refresh. Showing the last loaded articles.'
          : 'Could not load articles. Check your connection and tap Refresh.');
    } finally {
      loading = false;
      if (button) button.disabled = false;
    }
  }

  // ---- Light/dark theme (dark is the default) ----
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

  $('refresh')?.addEventListener('click', load);
  $('saved-toggle')?.addEventListener('click', () => { showSaved = !showSaved; render(); });
    function refreshOnReturn() {
    if (!document.hidden && Date.now() - lastCheck >= 60_000) {
      load();
    }
  }

  document.addEventListener('visibilitychange', refreshOnReturn);
  window.addEventListener('pageshow', refreshOnReturn);
  load();
})();
