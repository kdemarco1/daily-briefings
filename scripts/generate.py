#!/usr/bin/env python3
"""SIGNAL: keyless source-feed selection for the existing GitHub Pages dashboard."""
import concurrent.futures as futures
import datetime as dt
from email.utils import parsedate_to_datetime
import html
import json
from pathlib import Path
import re
import sys
from urllib.parse import urljoin, urlsplit, urlunsplit, parse_qsl, urlencode
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
UTC = dt.timezone.utc
TITLES = {
    'space': 'SPACE | Daily Scientific Intelligence Briefing',
    'technology': 'TECHNOLOGY | Daily Technology & Cybersecurity Briefing',
    'world': 'WORLD EVENTS | Daily Geopolitical & Economic Briefing',
}
# Add narrowly scoped journals to the existing feed configuration.
ADDITIONS = {'space': ['https://www.aanda.org/articles/aa/rss/aa-rss.xml'],
             'technology': [], 'world': []}
RULES = {
 'space': [r'\b(detect\w*|discover\w*|observ\w*|measur\w*|confirm\w*|spectr\w*|evidence)\b.*\b(exoplanet\w*|black hole\w*|neutron star\w*|gravitational wave\w*|galax\w*|asteroid\w*|dark matter|dark energy|supernova\w*|cosmolog\w*)\b',
           r'\b(launch\w*|landed|docking|orbit insertion|sample return|deployment|first light)\b'],
 'technology': [r'\bcve-\d{4}-\d+\b|\b(active exploitation|actively exploited|known exploited|zero.day|remote code execution|security update|security advisory)\b',
                r'\b(benchmark\w*|technical report|research paper|open weights|model release)\b',
                r'\b(final rule|court ruling|export controls?|regulation enters into force|data breach|ransomware)\b'],
 'world': [r'\b(ceasefire|peace agreement|sanctions?|tariffs?|humanitarian access|aid corridor)\b',
           r'\b(interest rates?|policy rate|inflation|gdp|gross domestic product|monetary policy|economic outlook|emergency financing)\b']}
HYPE = re.compile(r'\b(you won.t believe|must.read|jaw.dropping|mind.blowing|game.chang(?:er|ing)|ultimate guide|top \d+|what to stream)\b', re.I)
ROUTINE = re.compile(r'\b(photo of the day|image of the day|webinar|call for papers|registration open|watch live|weekly roundup|meet the team|curiosity blog|podcast)\b', re.I)


def clean(text):
    return ' '.join(re.sub(r'<[^>]+>', ' ', html.unescape(text or '')).split())


def lname(tag):
    return tag.rsplit('}', 1)[-1]


def text(el, *names):
    for name in names:
        for child in el:
            if lname(child.tag) == name:
                value = clean(' '.join(child.itertext()))
                if value:
                    return value
    return ''


def timestamp(value):
    for parse in (lambda s: dt.datetime.fromisoformat(s.replace('Z', '+00:00')), parsedate_to_datetime):
        try:
            d = parse(value)
            return (d if d.tzinfo else d.replace(tzinfo=UTC)).astimezone(UTC)
        except (TypeError, ValueError, OverflowError, AttributeError):
            pass
    return None


def canonical(url):
    p = urlsplit(url)
    if p.scheme not in ('https', 'http') or not p.hostname or p.username or p.password:
        return ''
    query = [(k,v) for k,v in parse_qsl(p.query, keep_blank_values=True)
             if not k.lower().startswith('utm_') and k.lower() not in ('fbclid','gclid')]
    return urlunsplit((p.scheme.lower(),p.netloc.lower(),p.path.rstrip('/'),urlencode(query),''))


def classify(feed):
    host = (urlsplit(feed).hostname or '').removeprefix('www.')
    path = urlsplit(feed).path.lower()
    if host == 'nature.com':
        if 'natastron' in path: return 'Nature Astronomy', 'Journal feed', 4
        if 'natmachintell' in path: return 'Nature Machine Intelligence', 'Journal feed', 4
    hosts = {'aanda.org': ('Astronomy & Astrophysics','Journal feed',4),
             'arxiv.org': ('arXiv','Preprint repository',1),
             'nasa.gov': ('NASA','Agency publication',3),
             'esa.int': ('ESA','Agency publication',3),
             'cisa.gov': ('CISA','Official security source',4),
             'nist.gov': ('NIST','Agency publication',3),
             'microsoft.com': ('Microsoft','Vendor publication',2),
             'federalreserve.gov': ('Federal Reserve','Central bank publication',4),
             'ecb.europa.eu': ('European Central Bank','Central bank publication',4),
             'imf.org': ('International Monetary Fund','Institutional publication',3),
             'worldbank.org': ('World Bank','Institutional publication',3),
             'un.org': ('United Nations','Institutional publication',3)}
    for domain, meta in hosts.items():
        if host == domain or host.endswith('.'+domain): return meta
    return host, 'Source publication', 0


def collect(feed, start, end):
    req = Request(feed, headers={'User-Agent':'SIGNAL-RSS/2.0','Accept':'application/rss+xml, application/atom+xml, application/xml, text/xml, */*'})
    with urlopen(req, timeout=15) as response:
        body = response.read(2_000_001)
    if len(body)>2_000_000: raise ValueError('Feed exceeds size limit')
    root = ET.fromstring(body)
    if lname(root.tag).lower() not in ('rss','feed','rdf'): raise ValueError('Not an RSS/Atom feed')
    org, kind, weight = classify(feed)
    out = []
    for el in root.iter():
        if lname(el.tag) not in ('item','entry'): continue
        published = timestamp(text(el,'pubDate','published','date','updated'))
        if not published or not start <= published <= end: continue
        title = text(el,'title')
        url = text(el,'link')
        if not url:
            url = next((ch.get('href','') for ch in el if lname(ch.tag)=='link' and ch.get('rel','alternate')=='alternate' and ch.get('href')), '')
        if not url or not title: continue
        url = urljoin(feed,url)
        if not canonical(url) or not urlsplit(url).path.strip('/'): continue
        out.append(dict(title=title, url=url, published=published, excerpt=text(el,'description','summary','encoded','content')[:520], org=org, kind=kind, weight=weight))
    return out


def rank(category,i):
    title, excerpt = i['title'], i['excerpt']
    if HYPE.search(title) or ROUTINE.search(title): return 0
    combined = title+' '+excerpt
    matches = sum(bool(re.search(rule,combined,re.I)) for rule in RULES[category])
    # Research in a specialist astronomy journal can be relevant without headline trigger words.
    astronomy_research = category=='space' and i['kind']=='Journal feed' and len(excerpt)>=100
    if not matches and not astronomy_research: return 0
    if category=='world' and re.search(r'\b(ceasefire|airstrike|casualt|territorial|battlefield)',combined,re.I):
        # A single institutional feed is not enough to establish sensitive conflict claims.
        return 0
    return 2+3*matches+i['weight']+bool(excerpt)+2*bool(re.search(r'\b(active exploitation|actively exploited|cve-\d{4}-\d+|first detection|policy rate)\b',combined,re.I))


def select(category,items):
    ranked = sorted(((rank(category,i),i) for i in items), key=lambda x:(x[0],x[1]['published']),reverse=True)
    seen_urls,seen_titles,counts,selected = set(),set(),{},[]
    for score,i in ranked:
        key=canonical(i['url']); title=re.sub(r'\W+',' ',i['title'].casefold()).strip()
        if score<=0 or not key or key in seen_urls or title in seen_titles or counts.get(i['org'],0)>=3: continue
        seen_urls.add(key); seen_titles.add(title); counts[i['org']]=counts.get(i['org'],0)+1
        selected.append(i)
        if len(selected)==7: break
    return selected


def development(i):
    citation = f"{i['org']}. ({i['published'].date().isoformat()}, UTC). {i['title']}."
    note = ('Preprint repository: peer review has not been established by this feed.' if i['kind']=='Preprint repository'
            else 'Source-feed excerpt; significance and claims have not been independently assessed.')
    return {'headline':i['title'], 'what_happened':i['excerpt'] or 'The feed supplied a headline only. Open the original source for details.',
            'why_it_matters':note, 'key_details':['Citation: '+citation,'Source type: '+i['kind']],
            'sources':[i['url']], 'confidence':'Preliminary'}


def main():
    now=dt.datetime.now(UTC); start=now-dt.timedelta(hours=24)
    feeds=json.loads((ROOT/'feeds.json').read_text(encoding='utf-8'))
    results={}; errors={}
    urls={u for c in TITLES for u in [*feeds.get(c,[]),*ADDITIONS[c]]}
    with futures.ThreadPoolExecutor(max_workers=8) as pool:
        tasks={pool.submit(collect,u,start,now):u for u in urls}
        for f in futures.as_completed(tasks):
            u=tasks[f]
            try: results[u]=f.result()
            except Exception as exc: errors[u]=f'{u}: {type(exc).__name__}: {exc}'
    output=dict(generated_at=now.isoformat(),window_start=start.isoformat(),window_end=now.isoformat(),briefings={})
    for c,title in TITLES.items():
        configured=list(dict.fromkeys([*feeds.get(c,[]),*ADDITIONS[c]]))
        entries=[i for u in configured for i in results.get(u,[])]
        selected=select(c,entries)
        status='published' if selected else 'no_new_feed_items' if any(u in results for u in configured) else 'unavailable'
        note={'published':'Source-feed digest ranked by source type and concrete topic signals. Links and claims are not independently verified.',
              'no_new_feed_items':'No items met the priority rules in the feeds that loaded. This is not a claim that nothing important happened.',
              'unavailable':'No configured feeds could be read for this category.'}[status]
        issues=[errors[u] for u in configured if u in errors]
        if issues: note+=' Some source feeds did not load.'
        output['briefings'][c]=dict(title=title,status=status,summary=[i['title'] for i in selected[:5]],
            developments=[development(i) for i in selected],monitoring=[],research=[],editorial_note=note,feed_errors=issues)
        print(c,status,len(selected),'selected;',len(issues),'feed errors')
        for issue in issues: print(issue)
    if not results:
        print('No feeds loaded; preserving the last published file.',file=sys.stderr)
        return 1
    dest=ROOT/'data'/'latest.json'; dest.parent.mkdir(exist_ok=True)
    tmp=dest.with_suffix('.tmp'); tmp.write_text(json.dumps(output,indent=2,ensure_ascii=False)+'\n',encoding='utf-8'); tmp.replace(dest)
    return 0


if __name__=='__main__':
    sys.exit(main())
