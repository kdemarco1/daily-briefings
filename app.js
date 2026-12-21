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
// Track new and unseen stories in this browser.
(() => {
  'use strict';

  function startVisitTracker() {
    const feed = document.getElementById('feed');
    const updated = document.getElementById('updated');
    if (!feed || !updated || document.getElementById('visit-counts')) return;

    const counts = document.createElement('p');
    counts.id = 'visit-counts';
    counts.className = 'meta';
    counts.hidden = true;
    updated.after(counts);

    const prefix = 'daily-briefings:story:v1:';
    const history = new Map();
    let canSave = true;

    try {
      for (const name of Object.keys(localStorage)) {
        if (!name.startsWith(prefix)) continue;
        const value = Number(localStorage.getItem(name));
        if (Number.isFinite(value) && value !== 0) {
          history.set(name.slice(prefix.length), value > 0);
        }
      }
    } catch {
      canSave = false;
    }

    // Keep the starting point fixed while this page is open.
    let baseline = history.size ? new Set(history.keys()) : null;
    const visibleStories = new Map();
    const timers = new Map();

    function storyKey(link) {
      const url = new URL(link.href);
      for (const name of [...url.searchParams.keys()]) {
        if (/^(utm_|fbclid$|gclid$)/i.test(name)) url.searchParams.delete(name);
      }
      url.searchParams.sort();
      return url.hostname.replace(/^www\./, '') +
        url.pathname.replace(/\/$/, '') + url.search;
    }

    function save(key, seen) {
      if (canSave) {
        try {
          // Another tab may already have marked this headline seen.
          seen = seen || Number(localStorage.getItem(prefix + key)) > 0;
          localStorage.setItem(prefix + key, String(seen ? Date.now() : -Date.now()));
        } catch {
          canSave = false;
        }
      }
      history.set(key, seen);
    }

    function updateCounts() {
      let fresh = 0;
      let unseen = 0;
      for (const key of visibleStories.keys()) {
        if (!baseline.has(key)) fresh++;
        if (!history.get(key)) unseen++;
      }
      counts.hidden = visibleStories.size === 0;
      counts.textContent = canSave
        ? `${fresh} new since your last visit · ${unseen} unseen`
        : `${fresh} new this session · ${unseen} unseen`;
    }

    function markSeen(key) {
      const entry = visibleStories.get(key);
      if (!entry) return;
      save(key, true);
      entry.badge?.remove();
      observer?.unobserve(entry.heading);
      updateCounts();
    }

    function cancelTimer(heading) {
      clearTimeout(timers.get(heading));
      timers.delete(heading);
    }

    const observer = 'IntersectionObserver' in window
      ? new IntersectionObserver(entries => {
          for (const entry of entries) {
            const heading = entry.target;
            cancelTimer(heading);
            if (document.hidden || entry.intersectionRatio < 0.75) continue;
            timers.set(heading, setTimeout(() => {
              timers.delete(heading);
              if (!document.hidden && heading.isConnected) {
                markSeen(heading.dataset.visitKey);
              }
            }, 1500));
          }
        }, { threshold: [0, 0.75] })
      : null;

    function watchUnseen() {
      observer?.disconnect();
      for (const heading of timers.keys()) cancelTimer(heading);
      if (document.hidden) return;
      for (const [key, entry] of visibleStories) {
        if (!history.get(key)) observer?.observe(entry.heading);
      }
    }

    function scanFeed() {
      visibleStories.clear();
      for (const article of feed.querySelectorAll('article')) {
        const heading = article.querySelector('h2');
        const link = heading?.querySelector('a[href]');
        if (!link) continue;
        const key = storyKey(link);
        heading.dataset.visitKey = key;
        visibleStories.set(key, { article, heading });
      }

      // An empty or failed first load should not establish a baseline.
      const firstVisit = baseline === null && visibleStories.size > 0;
      if (firstVisit) baseline = new Set(visibleStories.keys());

      for (const [key, entry] of visibleStories) {
        if (!history.has(key)) save(key, firstVisit);
        entry.article.querySelector('.visit-marker')?.remove();
        if (history.get(key)) continue;
        const badge = document.createElement('span');
        badge.className = 'visit-marker';
        badge.textContent = baseline.has(key) ? ' · Unseen' : ' · New';
        entry.article.querySelector('.topic')?.append(badge);
        entry.badge = badge;
      }
      updateCounts();
      watchUnseen();
    }

    function onOpen(event) {
      if (event.button > 1) return;
      const heading = event.target.closest('a')?.closest('article')?.querySelector('h2');
      if (heading?.dataset.visitKey) markSeen(heading.dataset.visitKey);
    }

    feed.addEventListener('click', onOpen);
    feed.addEventListener('auxclick', onOpen);
    document.addEventListener('visibilitychange', watchUnseen);
    window.addEventListener('storage', event => {
      if (!event.key?.startsWith(prefix) || !event.newValue) return;
      const key = event.key.slice(prefix.length);
      const seen = Number(event.newValue) > 0;
      history.set(key, seen);
      if (seen) visibleStories.get(key)?.badge?.remove();
      updateCounts();
    });

    // The reader replaces the feed's direct children after loading or refreshing.
    new MutationObserver(scanFeed).observe(feed, { childList: true });
    scanFeed();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', startVisitTracker, { once: true });
  } else {
    startVisitTracker();
  }
})();
