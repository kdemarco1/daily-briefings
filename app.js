(() => {
  'use strict';
  const categories = { space: 'Space', technology: 'Technology', ai: 'AI', cybersecurity: 'Cybersecurity', world: 'World Events' };
  const byId = id => document.getElementById(id);
  const buttons = Array.from(document.querySelectorAll('[data-category]'));
  let selected = 'all', data = null, loading = false, error = '';
  const ABBR = new Set(['jan','feb','mar','apr','jun','jul','aug','sep','sept','oct','nov','dec',
    'inc','corp','co','ltd','mr','mrs','ms','dr','st','vs','no','u.s','u.k','e.g','i.e','etc']);

  function node(tag, value, className) {
    const el = document.createElement(tag);
    if (value) el.textContent = value;
    if (className) el.className = className;
    return el;
  }
  const list = value => Array.isArray(value) ? value : [];
  function webUrl(value) {
    try { const url = new URL(value); return /^https?:$/.test(url.protocol) && !url.username && !url.password ? url : null; }
    catch { return null; }
  }
  function anchor(url, text) {
    const link = node('a', text); link.href = url.href; link.target = '_blank'; link.rel = 'noopener noreferrer'; return link;
  }
  function date(value) {
    if (!value) return '';
    const d = new Date(value);
    return Number.isNaN(d.getTime()) ? '' : d.toLocaleString(undefined, {month:'short', day:'numeric', hour:'numeric', minute:'2-digit'});
  }

  // One complete sentence from the feed description; skips abbreviations like "Dec." and "Inc."
  function firstSentence(raw) {
    const text = raw.replace(/\s+/g, ' ').trim();
    for (let i = 0; i < text.length; i++) {
      const ch = text[i];
      if (ch !== '.' && ch !== '!' && ch !== '?') continue;
      const next = text[i + 1];
      if (next !== undefined && next !== ' ') continue;
      const word = text.slice(0, i).split(' ').pop().toLowerCase();
      if (ch === '.' && (ABBR.has(word) || word.length === 1 || /^\d+$/.test(word))) continue;
      const candidate = text.slice(0, i + 1);
      if (candidate.length >= 40) return candidate;
    }
    return text.length <= 220 ? text : text.slice(0, 220).replace(/\s+\S*$/, '') + '…';
  }

  function makeArticle(entry) {
    if (!entry || typeof entry.headline !== 'string' || !entry.headline.trim()) return null;
    const urls = list(entry.sources).map(webUrl).filter(Boolean);
    if (!urls.length) return null;
    const article = node('article');
    const heading = node('h3'); heading.append(anchor(urls[0], entry.headline)); article.append(heading);
    const keys = list(entry.key_details).filter(x => typeof x === 'string');
    const citation = keys.find(x => x.startsWith('Citation: '))?.slice(10);
    const day = entry.published_at?.slice(0,10) || citation?.match(/\b\d{4}-\d{2}-\d{2}\b/)?.[0];
    const host = urls[0].hostname.replace(/^www\./, '');
    article.append(node('div', [host, day, entry.coverage === 'saved' ? 'Previously published' : entry.coverage === 'earlier' ? 'Earlier coverage' : '', keys.some(x => x.includes('Preprint repository')) ? 'Preprint' : ''].filter(Boolean).join(' · '), 'meta'));
    const excerpt = typeof entry.what_happened === 'string' ? entry.what_happened.trim() : '';
    if (excerpt && !/^(the feed supplied|the source published)/i.test(excerpt)) {
      article.append(node('p', firstSentence(excerpt)));
    }
    const details = node('details'); details.append(node('summary', 'Citation & links'));
    if (citation) details.append(node('p', citation));
    const links = node('ul');
    urls.forEach((url, i) => { const item = node('li'); item.append(anchor(url, /^(dx\.)?doi\.org$/.test(url.hostname) ? 'DOI record' : i === 0 ? 'Original article' : url.hostname)); links.append(item); });
    details.append(links); article.append(details); return article;
  }

  function render() {
    for (const button of buttons) button.setAttribute('aria-pressed', String(button.dataset.category === selected));
    const root = byId('articles'); root.replaceChildren();
    const updated = date(data?.generated_at);
    byId('updated').textContent = updated ? 'Updated ' + updated : '';
    byId('status').textContent = loading ? 'Loading articles…' : error || (!updated && !data?.briefings ? 'No published articles yet.' : '');
    if (!data?.briefings) return;
    let shown = 0, missing = false;
    for (const [key, label] of Object.entries(categories)) {
      if (selected !== 'all' && selected !== key) continue;
      const briefing = data.briefings[key];
      const section = node('section');
      const heading = node('h2', label);
      section.append(heading);
      const rows = list(briefing?.developments).map(makeArticle).filter(Boolean);

      if (selected === 'all') {
        rows.splice(3);
        for (const row of rows) row.querySelector('details')?.remove();
        const tab = buttons.find(button => button.dataset.category === key);
        if (tab) {
          const more = node('button', 'See all');
          more.type = 'button';
          more.setAttribute('aria-label', `See all ${label} stories`);
          more.addEventListener('click', () => { tab.click(); tab.focus(); window.scrollTo({ top: 0 }); });
          heading.append(more);
        }
      }

      if (rows.length) {
        section.append(...rows);
        shown += rows.length;
      } else {
        if (briefing?.status === 'unavailable') missing = true;
        section.append(node('p', briefing?.status === 'unavailable' ? 'Source feeds unavailable.' : 'No articles selected.', 'empty'));
      }
      root.append(section);
    }
    if (selected === 'all' && !shown && !loading && !error) byId('status').textContent = missing ? 'No articles to show. Some feeds were unavailable.' : 'No articles selected.';
  }

  async function load() {
    if (loading) return;
    loading = true; error = ''; byId('refresh').disabled = true; render();
    try {
      const res = await fetch('data/latest.json?ts=' + Date.now(), {cache:'no-store'});
      if (!res.ok) throw new Error('HTTP ' + res.status);
      const result = await res.json();
      if (!result || typeof result.briefings !== 'object' || !result.briefings) throw new Error('Invalid briefing data');
      data = result;
    } catch { error = data ? 'Could not refresh. Showing the last loaded articles.' : 'Could not load published articles.'; }
    finally { loading = false; byId('refresh').disabled = false; render(); }
  }

  buttons.forEach(btn => btn.addEventListener('click', () => { selected = btn.dataset.category; render(); }));
  byId('refresh').addEventListener('click', load); load();
})();
