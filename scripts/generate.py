#!/usr/bin/env python3
"""Collect recent feed entries, synthesize with an AI API, and validate citations."""
import datetime as dt
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request
from urllib.parse import urlparse
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
UTC = dt.timezone.utc
NOW = dt.datetime.now(UTC)
WINDOW = NOW - dt.timedelta(hours=24)
# Official feeds and specialist reporting; additional sources may be configured in feeds.json.
DEFAULT_FEEDS = {
    'space': [
        'https://www.nasa.gov/feed/',
        'https://www.esa.int/rssfeed/Our_Activities/Space_Science',
        'https://www.esa.int/rssfeed/Our_Activities/Space_Exploration',
        'https://www.nature.com/natastron.rss',
        'https://export.arxiv.org/rss/astro-ph',
    ],
    'technology': [
        'https://www.cisa.gov/cybersecurity-advisories/all.xml',
        'https://www.microsoft.com/en-us/security/blog/feed/',
        'https://www.nist.gov/news-events/news/rss.xml',
        'https://www.nature.com/natmachintell.rss',
        'https://export.arxiv.org/rss/cs.AI',
    ],
    'world': [
        'https://www.imf.org/en/News/RSS',
        'https://www.worldbank.org/en/news/all?format=rss',
        'https://www.un.org/en/rss.xml',
        'https://www.federalreserve.gov/feeds/press_all.xml',
        'https://www.ecb.europa.eu/rss/press.html',
    ],
}
TITLES = {
    'space': 'SPACE | Daily Scientific Intelligence Briefing',
    'technology': 'TECHNOLOGY | Daily Technology & Cybersecurity Briefing',
    'world': 'WORLD EVENTS | Daily Geopolitical & Economic Briefing',
}

def get(url, timeout=18):
    req = urllib.request.Request(url, headers={'User-Agent': 'DailyIntelligenceBriefing/1.0 (+research dashboard)', 'Accept': 'application/rss+xml, application/atom+xml, application/xml, text/xml, */*'})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.read(2_000_000)

def txt(el, names):
    for child in el.iter():
        if child.tag.rsplit('}', 1)[-1] in names and child.text and child.text.strip():
            return child.text.strip()
    return ''

def dateparse(value):
    if not value:
        return None
    from email.utils import parsedate_to_datetime
    try:
        return parsedate_to_datetime(value).astimezone(UTC)
    except (ValueError, TypeError, OverflowError):
        pass
    try:
        return dt.datetime.fromisoformat(value.replace('Z', '+00:00')).astimezone(UTC)
    except (ValueError, TypeError):
        return None

def collect(category, urls):
    items, errors = [], []
    for url in urls:
        try:
            root = ET.fromstring(get(url))
            entries = [el for el in root.iter() if el.tag.rsplit('}', 1)[-1] in ('item', 'entry')]
            for el in entries[:40]:
                title = txt(el, {'title'})
                link = txt(el, {'link'})
                if not link:
                    for ch in el:
                        if ch.tag.rsplit('}', 1)[-1] == 'link' and ch.attrib.get('href'):
                            link = ch.attrib['href']
                            if ch.attrib.get('rel', 'alternate') == 'alternate':
                                break
                published = dateparse(txt(el, {'pubDate', 'published', 'updated', 'date'}))
                if not published or not WINDOW <= published <= NOW + dt.timedelta(minutes=15):
                    continue
                if not link.startswith('https://') and not link.startswith('http://'):
                    continue
                summary = re.sub('<[^>]*>', ' ', txt(el, {'description', 'summary', 'content'}))[:700]
                if title:
                    items.append({'title': title[:250], 'url': link, 'published': published.isoformat(), 'summary': summary, 'feed': url})
        except Exception as exc:
            errors.append(f'{url}: {type(exc).__name__}: {str(exc)[:160]}')
    unique = {item['url']: item for item in items}
    return sorted(unique.values(), key=lambda x: x['published'], reverse=True)[:75], errors

def build_briefing(category, items, prior):
    """Transparent feed digest: no AI, invented analysis, or external credentials."""
    previous_urls = {u for d in prior.get('developments', []) for u in d.get('sources', [])}
    fresh = [i for i in items if i['url'] not in previous_urls]
    # A deterministic editorial queue. This is a feed digest, not significance verification.
    selected = fresh[:7]
    developments = []
    for i in selected:
        summary = re.sub(r'\s+', ' ', i.get('summary', '')).strip()
        developments.append({
            'headline': i['title'],
            'what_happened': summary if summary else 'The source published this item during the reporting window. Open the original link for details.',
            'why_it_matters': 'Significance has not been independently assessed. Review the original publication before drawing conclusions.',
            'key_details': ['Feed publication time (UTC): ' + i['published'], 'Source feed: ' + i['feed']],
            'sources': [i['url']],
            'confidence': 'Preliminary',
        })
    return {
        'summary': [d['headline'] for d in developments[:5]],
        'developments': developments,
        'monitoring': [],
        'research': [],
        'editorial_note': 'Automated source-feed digest only. No AI model, full-article verification, independent corroboration, or significance ranking. All items are preliminary; click original sources to assess claims.',
    }

def main():
    DATA.mkdir(exist_ok=True)
    config = ROOT / 'feeds.json'
    feeds = json.loads(config.read_text()) if config.exists() else DEFAULT_FEEDS
    result = {'generated_at': NOW.isoformat(), 'window_start': WINDOW.isoformat(), 'window_end': NOW.isoformat(), 'briefings': {}}
    previous_path = DATA / 'latest.json'
    previous = json.loads(previous_path.read_text()) if previous_path.exists() else {}
    for cat in TITLES:
        entries, errors = collect(cat, feeds.get(cat, []))
        base = {'title': TITLES[cat], 'status': 'unavailable', 'summary': [], 'developments': [], 'monitoring': [], 'research': [], 'editorial_note': '', 'feed_items': len(entries), 'feed_errors': errors}
        if not entries:
            base['editorial_note'] = 'No recent eligible feed items were retrieved. This does not establish that no significant events occurred.'
        else:
            try:
                generated = build_briefing(cat, entries, previous.get('briefings', {}).get(cat, {}))
                base.update(generated)
                base['status'] = 'published' if generated['developments'] else 'no_new_feed_items'
                if not generated['developments']:
                    base['editorial_note'] = 'No new items selected from the available feeds; this does not imply no significant developments occurred. ' + base['editorial_note']
            except Exception as exc:
                base['editorial_note'] = f'Briefing generation unavailable: {type(exc).__name__}: {str(exc)[:180]}. No unverified stories published.'
        result['briefings'][cat] = base
        print(cat, base['status'], 'items', len(entries), 'feed errors', len(errors))
    temp = DATA / 'latest.tmp'
    temp.write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n')
    temp.replace(previous_path)
    # Fail workflow when any category unavailable so maintainers are alerted.
    if any(v['status'] == 'unavailable' for v in result['briefings'].values()):
        sys.exit(1)

if __name__ == '__main__':
    main()
