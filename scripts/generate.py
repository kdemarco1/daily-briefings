#!/usr/bin/env python3
"""SIGNAL: keyless source-feed selection for the existing GitHub Pages dashboard."""
import concurrent.futures as futures
import datetime as dt
from email.utils import parsedate_to_datetime
import html
import http.client
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
from urllib.parse import urljoin, urlsplit, urlunsplit, parse_qsl, urlencode, quote, unquote
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
UTC = dt.timezone.utc
TITLES = {
    'space': 'SPACE | Daily Scientific Intelligence Briefing',
    'technology': 'TECHNOLOGY | Daily Technology & Cybersecurity Briefing',
    'ai': 'AI | News',
    'cybersecurity': 'CYBERSECURITY | News and Advisories',
    'world': 'WORLD EVENTS | Daily Geopolitical & Economic Briefing',
}
# Publisher pages are used only to discover publisher-advertised RSS/Atom links.
PUBLISHERS = {
    'news.mit.edu': ('MIT News', 'https://news.mit.edu/topic/artificial-intelligence2', 'https://news.mit.edu/rss/topic/artificial-intelligence2'),
    'eso.org': ('European Southern Observatory', 'https://www.eso.org/public/news/', 'https://www.eso.org/public/news/feed/'),
    'thenewhumanitarian.org': ('The New Humanitarian', 'https://www.thenewhumanitarian.org/', 'https://www.thenewhumanitarian.org/rss/all.xml'),
    'quantamagazine.org': ('Quanta Magazine', 'https://www.quantamagazine.org/', 'https://api.quantamagazine.org/feed/'),
    'bbc.co.uk': ('BBC News', 'https://www.bbc.co.uk/news/world', 'https://feeds.bbci.co.uk/news/world/rss.xml'),
    'theguardian.com': ('The Guardian', 'https://www.theguardian.com/world', 'https://www.theguardian.com/world/rss'),
    'bleepingcomputer.com': ('BleepingComputer', 'https://www.bleepingcomputer.com/', 'https://www.bleepingcomputer.com/feed/'),
    'arstechnica.com': ('Ars Technica', 'https://arstechnica.com/', 'https://arstechnica.com/feed/'),
    'simonwillison.net': ('Simon Willison’s Weblog', 'https://simonwillison.net/', 'https://simonwillison.net/atom/everything/'),
    'servethehome.com': ('ServeTheHome', 'https://www.servethehome.com/', 'https://www.servethehome.com/feed/'),
    'techcrunch.com': ('TechCrunch', 'https://techcrunch.com/', 'https://techcrunch.com/feed/'),
    'nasa.gov': ('NASA', 'https://www.nasa.gov/', 'https://www.nasa.gov/feed/'),
    'universetoday.com': ('Universe Today', 'https://www.universetoday.com/', 'https://www.universetoday.com/feed/'),
    'space.com': ('Space.com', 'https://www.space.com/', 'https://www.space.com/feeds/all'),
    'spacenews.com': ('SpaceNews', 'https://spacenews.com/', 'https://spacenews.com/feed/'),
    'reuters.com': ('Reuters', 'https://www.reuters.com/technology/', None),
    'apnews.com': ('Associated Press', 'https://apnews.com/', None),
}
FOCUS = {
    'space': ('nasa.gov', 'universetoday.com', 'space.com', 'spacenews.com', 'eso.org', 'quantamagazine.org'),
    'technology': ('techcrunch.com', 'reuters.com', 'arstechnica.com', 'servethehome.com', 'quantamagazine.org'),
    'ai': ('techcrunch.com', 'reuters.com', 'simonwillison.net', 'arstechnica.com', 'news.mit.edu', 'quantamagazine.org'),
    'cybersecurity': ('techcrunch.com', 'reuters.com', 'bleepingcomputer.com', 'arstechnica.com'),
    'world': ('apnews.com', 'bbc.co.uk', 'theguardian.com', 'thenewhumanitarian.org'),
}

HYPE = re.compile(r"\b(you won.t believe|must.read|jaw.dropping|mind.blowing|game.chang(?:er|ing)|ultimate guide|top \d+|what to stream|changes everything|shocking truth)\b", re.I)
ROUTINE = re.compile(r'\b(photo of the day|image of the day|webinar|call for papers|registration open|watch live|weekly roundup|meet the team|podcast)\b', re.I)
PROMO = re.compile(r'\b(sponsored|advertorial|affiliate links?|press kit|limited.time offer)\b', re.I)
RESEARCH = r'\b(first detection|direct detection|detect\w*|measur\w*|constraint\w*|characteriz\w*|observed|spectroscop\w*|observational evidence)\b'
ASTRO = r'\b(exoplanet\w*|black holes?|neutron stars?|gravitational waves?|galax\w*|asteroid\w*|dark matter|dark energy|supernova\w*|cosmolog\w*|planetary atmosphere\w*|protoplanetary di(?:sk|sc)s?)\b'
METHOD = r'\b(spectra|spectroscopy|photometr\w*|telescope\w*|observatory|dataset\w*|experiment\w*|simulation\w*|survey data)\b'
MILESTONE = r'\b(successfully launched|launched into orbit|landed|docked|orbit insertion|first light|returned samples|completed (?:its |the )?flyby|spacecraft launch(?:es|ed)?|entered orbit)\b'
CVE = r'\bCVE-\d{4}-\d{4,}\b'
EXPLOIT = r'\b(actively exploited|active exploitation|known exploited|exploitation in the wild|exploited in the wild)\b'
NEGATIVE = r'\b(no (?:known |observed |confirmed |evidence of )?exploitation|no evidence (?:of|that)|not (?:known to be |being )?exploited|not confirmed|not been (?:observed|confirmed|exploited)|no active exploitation)\b'
DEFENSE = r'\b(patch\w*|fixed|workaround\w*|mitigation\w*)\b'
SEC_IMPACT = r'\b(remote code execution|privilege escalation|authentication bypass|critical vulnerability|arbitrary code execution)\b'
RESEARCH_TECH = r'\b(benchmark\w*|evaluation dataset|ablation|replicat\w*|technical report|research paper|open weights|model weights)\b'
ACTION = r'\b(adopt\w*|issu\w*|publish\w*|impos\w*|approv\w*|enact\w*|block\w*|uphold\w*|upheld|overturn\w*|suspend\w*|lift\w*|sign\w*|implement\w*|enters? into force|takes? effect|releases?|released)\b'
REG = r'\b(final rule|court ruling|court order|export controls?|antitrust|data protection|ai regulation|binding regulation)\b'
ECON = r'\b(interest rates?|policy rates?|inflation|consumer price index|gdp|gross domestic product|monetary policy decision)\b'
ECON_MOVE = r'\b(rose|fell|unchanged|held|holds|cut\w*|rais\w*|revis\w*|recorded|increas\w*|decreas\w*|basis points?|percentage points?)\b|\d+(?:\.\d+)?\s*%'
WORLD = r'\b(sanctions?|tariffs?|trade restrictions?|treaty|trade agreement|emergency financing)\b'
CONFLICT = r'\b(ceasefires?|air\s?strikes?|casualt\w*|territorial (?:gains?|control)|battlefield|death toll|military operations?|troop movements?)\b'
COMMENTARY = r'\b(opinion|editorial|explainer|what to know|everything you need to know|week in review|live blog)\b'


def has(pattern, value):
    return bool(re.search(pattern, value, re.I))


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
    try:
        p = urlsplit(url)
        hostname = p.hostname
    except ValueError:
        return ''
    if p.scheme not in ('https', 'http') or not hostname or p.username or p.password:
        return ''
    query = [(k,v) for k,v in parse_qsl(p.query, keep_blank_values=True)
             if not k.lower().startswith('utm_') and k.lower() not in ('fbclid','gclid')]
    return urlunsplit((p.scheme.lower(),p.netloc.lower(),p.path.rstrip('/'),urlencode(query),''))


def publisher_domain(url):
    host=(urlsplit(url).hostname or '').lower()
    if host=='bbc.com' or host.endswith('.bbc.com'): return 'bbc.co.uk'
    return next((domain for domain in PUBLISHERS if host==domain or host.endswith('.'+domain)), '')


class FeedLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls=[]

    def handle_starttag(self, tag, attrs):
        fields=dict(attrs)
        if (tag=='link' and 'alternate' in (fields.get('rel') or '').lower().split()
                and (fields.get('type') or '').lower().split(';')[0].strip() in ('application/rss+xml','application/atom+xml')
                and fields.get('href')):
            self.urls.append(fields['href'])


def publisher_items(domain, start, end, configured):
    name, page, candidate=PUBLISHERS[domain]
    trials=list(dict.fromkeys([*configured,*([candidate] if candidate else [])]))
    failures=[]
    def attempt(urls):
        for url in urls:
            try:
                rows=collect(url,start,end)
                return [i for i in rows if publisher_domain(i['url'])==domain]
            except Exception as exc:
                failures.append(f'{type(exc).__name__}: {exc}')
        return None
    rows=attempt(trials)
    if rows is not None: return rows
    req=Request(page,headers={'User-Agent':'SIGNAL-RSS/3.0','Accept':'text/html'})
    try:
        with urlopen(req,timeout=12) as response:
            base=response.geturl()
            raw=response.read(800_000).decode('utf-8',errors='replace')
        parser=FeedLinks(); parser.feed(raw)
        advertised=list(dict.fromkeys(urljoin(base,url) for url in parser.urls))
        valid=[u for u in advertised if u not in trials and canonical(u) and publisher_domain(u)==domain]
        rows=attempt(valid[:3])
        if rows is not None: return rows
    except Exception as exc:
        failures.append(f'{type(exc).__name__}: {exc}')
    explanation=failures[-1] if failures else 'No publisher-hosted RSS or Atom feed advertised on the supplied page'
    raise ValueError(f'{name}: {explanation}')


def classify(feed):
    host = (urlsplit(feed).hostname or '').removeprefix('www.')
    path = urlsplit(feed).path.lower()
    domain = 'bbc.co.uk' if host == 'feeds.bbci.co.uk' else publisher_domain(feed)
    if domain == 'news.mit.edu':
        return 'MIT News', 'University publication', 3
    if domain == 'eso.org':
        return 'European Southern Observatory', 'Observatory publication', 3
    if domain=='simonwillison.net':
        return PUBLISHERS[domain][0], 'Practitioner blog', 1
    if domain and domain!='nasa.gov':
        return PUBLISHERS[domain][0], 'Publisher reporting', 2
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


def doi_for(entry, url):
    candidates = [text(entry, 'doi'), url if (urlsplit(url).hostname or '').lower() in ('doi.org','dx.doi.org') else '', text(entry, 'identifier','guid','id')]
    for value in candidates:
        value = unquote(value.strip())
        value = re.sub(r'^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)', '', value, flags=re.I)
        if re.fullmatch(r'10\.\d{4,9}/[^\s<>"?#]+', value, re.I):
            return value
    return ''


def attribution(entry):
    names=[]
    for child in entry:
        tag=lname(child.tag)
        if tag not in ('author','creator'): continue
        name=(text(child,'name') or clean(child.text)) if tag=='author' else clean(' '.join(child.itertext()))
        if not name: continue
        # RSS author may be an email with a display name; do not publish private addresses.
        if '@' in name:
            match=re.search(r'\(([^()@]+)\)\s*$',name)
            name=match.group(1).strip() if match else ''
        if name and name not in names: names.append(name)
    return names

class ArticleImages(HTMLParser):
    def __init__(self):
        super().__init__()
        self.inline = []
        self.social = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == 'img':
            self.inline.append((values.get('src'), values.get('width')))
        if tag == 'meta' and (values.get('property') or values.get('name') or '').lower() in (
            'og:image', 'og:image:secure_url', 'twitter:image', 'twitter:image:src'
        ):
            self.social.append((values.get('content'), None))


def image_choices(candidates, base=''):
    sizes = {}
    for value, width in candidates:
        if not value:
            continue
        url = urljoin(base, html.unescape(value.strip()))
        if not url.startswith('https://') or not canonical(url):
            continue
        if re.search(r'(?:^|[/_.-])(?:logo|favicon|avatar|placeholder|default|tracking|pixel)(?:[/_.-]|$)', urlsplit(url).path, re.I):
            continue
        size = int(width) if str(width).isascii() and str(width).isdigit() and len(str(width)) < 7 else 0
        if size and size < 400:
            continue
        sizes[url] = max(sizes.get(url, 0), size)
    return sorted(sizes, key=sizes.get, reverse=True)[:5]


def feed_images(entry, base):
    candidates = []
    for child in entry.iter():
        tag = lname(child.tag)
        url = child.get('url') or child.get('href') or ''
        kind = (child.get('type') or child.get('medium') or '').lower()
        if tag in ('content', 'thumbnail', 'enclosure') and (
            tag == 'thumbnail' or 'image' in kind or re.search(r'\.(?:jpe?g|png|webp|gif)(?:\?|$)', url, re.I)
        ):
            candidates.append((url, child.get('width')))
    for child in entry:
        if lname(child.tag) in ('encoded', 'description', 'summary', 'content'):
            parser = ArticleImages()
            parser.feed(''.join(child.itertext()))
            candidates.extend(parser.inline)
    return image_choices(candidates, base)


def space_images(row):
    """Use only this entry's media and the original article's lead-image metadata."""
    sources = row.get('sources') or []
    url = sources[0] if sources else ''
    images = image_choices([(u, None) for u in [row.get('image'), *row.get('images', [])]])
    if url.startswith('https://') and publisher_domain(url):
        try:
            req = Request(url, headers={'User-Agent': 'DailyBriefings/1.0', 'Accept': 'text/html'})
            with urlopen(req, timeout=4) as response:
                final = response.geturl()
                if publisher_domain(final) == publisher_domain(url) and urlsplit(final).path.strip('/') and response.headers.get_content_type() == 'text/html':
                    head = response.read(300_000).decode('utf-8', errors='replace').split('</head>', 1)[0]
                    parser = ArticleImages()
                    parser.feed(head)
                    images = list(dict.fromkeys(image_choices(parser.social, final) + images))
        except (OSError, ValueError, http.client.HTTPException):
            pass
    return images[:6]

def image_for(el):
    """Pick the largest https image the publisher put in this feed item."""
    found = []
    for child in el.iter():
        tag = lname(child.tag)
        url = (child.get('url') or child.get('href') or '').strip()
        if tag not in ('content', 'thumbnail', 'enclosure', 'link') or not url.startswith('https://'):
            continue
        kind = (child.get('type') or child.get('medium') or '').lower()
        if tag == 'link' and child.get('rel') != 'enclosure':
            continue
        if tag == 'thumbnail' or 'image' in kind or re.search(r'\.(jpe?g|png|webp)(\?|$)', url, re.I):
            try:
                width = int(child.get('width') or 0)
            except ValueError:
                width = 0
            found.append((width or (150 if tag == 'thumbnail' else 600), url))
    for name in ('encoded', 'description', 'summary', 'content'):
        for child in el:
            if lname(child.tag) == name:
                for src in re.findall(r'<imghttps://[^"\']+', ''.join(child.itertext()), re.I):
                    found.append((500, html.unescape(src)))
    found = [(w, u) for w, u in found if not re.search(r'(pixel|tracking|spacer|1x1|gravatar|avatar|logo)', u, re.I)]
    return max(found)[1] if found else ''
def collect(feed, start, end):
    req = Request(feed, headers={'User-Agent':'SIGNAL-RSS/2.0','Accept':'application/rss+xml, application/atom+xml, application/xml, text/xml, */*'})
    limit=16_000_000 if (urlsplit(feed).hostname or '') in ('cisa.gov','www.cisa.gov') else 2_000_000
    with urlopen(req, timeout=15) as response:
        body = response.read(limit+1)
    if len(body)>limit: raise ValueError(f'Feed exceeds {limit:,}-byte size limit')
    root = ET.fromstring(body)
    if lname(root.tag).lower() not in ('rss','feed','rdf'): raise ValueError('Not an RSS/Atom feed')
    org, kind, weight = classify(feed)
    out = []
    for el in root.iter():
        if lname(el.tag) not in ('item','entry'): continue
        published = timestamp(text(el,'pubDate','published','date'))
        # An update timestamp is not evidence of a material new development.
        if not published or published > end or (start is not None and published < start): continue
        title = text(el,'title')
        url = text(el,'link')
        if not url:
            url = next((ch.get('href','') for ch in el if lname(ch.tag)=='link' and ch.get('rel','alternate')=='alternate' and ch.get('href')), '')
        if not url or not title: continue
        url = urljoin(feed,url)
        if not canonical(url) or not urlsplit(url).path.strip('/'): continue
        images = feed_images(el, url)
        out.append(dict(title=title, url=url, published=published,
                        excerpt=text(el,'description','summary','encoded','content')[:1400],
                        org=org, kind=kind, weight=weight, authors=attribution(el), doi=doi_for(el,url), image=image_for(el), images=images,
                        venue=text(el,'publicationName','journalTitle') or org))
    return out


# News readers need reported outcomes, not academic wording or promotional claims.
TECH_AI = r'\b(ai|artificial intelligence|language models?|openai|anthropic|chatgpt|gemini|claude|llms?|copilot)\b'
TECH_RELEASE = r'\b(launch(?:es|ed)?|releas(?:e|es|ed)|rolls? out|rolled out|open.sourc(?:es|ed)|now available|ships?)\b'
TECH_RELEASE_SUBJECT = r'\b(models?|weights|agents?|apis?|tools?|platforms?|chips?|assistants?|features?)\b'
TECH_SECURITY = r'\b(data breach|cyberattack|ransomware|stolen data|data leak|security breach|hack(?:ed|ing)?|unauthorized access|customer data)\b'
TECH_SECURITY_ACTION = r'\b(confirm(?:s|ed)?|disclos(?:es|ed)|report(?:s|ed)?|expos(?:es|ed)|stole|stolen|disrupt(?:s|ed)|notifi(?:es|ed)|investigat(?:es|ed|ing)|affected|hack(?:ed)|breached)\b'
TECH_POLICY = r'\b(antitrust|export (?:controls?|restrictions?)|privacy|data protection|ai (?:law|regulation)|court|lawsuit|regulator\w*|competition (?:watchdog|authority))\b'
TECH_POLICY_ACTION = r'\b(fines?|fined|sues?|sued|files?|filed|blocks?|blocked|adopts?|adopted|bans?|banned|approves?|approved|opens? (?:an? )?(?:formal )?(?:investigation|probe)|orders?|ordered|rules?|ruled|settles?|settled)\b'
TECH_INFRA = r'\b(data cent(?:er|re)s?|semiconductor\w*|ai chips?|gpu\w*|chip factories|cloud infrastructure|fabrication plant)\b'
TECH_INFRA_ACTION = r'\b(invest(?:s|ed)?|build(?:s|ing)?|opens?|opened|halts?|halted|expands?|expanded|acquires?|acquired|signs?|signed|award(?:s|ed)?)\b'
TECH_CONCRETE = r'\b(gpu\w*|megawatts?|gigawatts?|chips?|capacity|construction|contract|production|investment|availability|api|open weights|released|launch(?:es|ed)?|rollout)\b|[$€£]\s*\d'
TECH_SPECULATION = r'\b(rumou?rs?|reportedly (?:plans?|could|may|mulls?)|could launch|may launch|in talks|teases?|previews?|expected to (?:launch|release)|is planning to)\b'
TECH_LOW_VALUE = r'\b(deals? of the day|discounts?|best (?:laptops|phones|gadgets|apps)|buying guide|hands.on review|coupon\w*|gift guide|giveaway\w*|funding roundup)\b'


def tech_news_priority(title, excerpt):
    lead=title+' '+excerpt[:800]
    if has(TECH_LOW_VALUE,title) or has(TECH_SPECULATION,title): return 0,''
    # Headline signals avoid promoting unrelated CVEs and keywords in article boilerplate.
    if has(TECH_SECURITY,title) and has(TECH_SECURITY_ACTION,lead):
        return 11,'Reported cyber incident, disclosure, or response'
    if has(TECH_POLICY,title) and has(TECH_POLICY_ACTION,title):
        return 10,'Reported court, regulatory, or enforcement action'
    if has(TECH_AI,lead) and has(TECH_RELEASE_SUBJECT,title) and has(TECH_RELEASE,title) and not has(TECH_SPECULATION,lead):
        return 9,'Reported AI model, product, or developer-tool release'
    if has(TECH_INFRA,title) and has(TECH_INFRA_ACTION,title) and has(TECH_CONCRETE,lead):
        return 8,'Reported chip, data center, or cloud infrastructure development'
    return 0,''


TECH_FAMILY = ('technology', 'ai', 'cybersecurity')


LIVE = r'\b(?:business|politics|news|updates?) live\b|\blive (?:updates?|coverage|blog)\b'
SPACE_BEAT = r'\b(?:spacecraft|rockets?|satellites?|spaceports?|space stations?|lunar|orbital|NASA|ESA|exoplanets?)\b'
TECH_BEAT = r'\b(?:semiconductors?|microchips?|chips?|GPUs?|data cent(?:er|re)s?|cloud computing|cybersecurity|software|broadband|internet)\b'
EVENT = r'\b(?:launch(?:es|ed)?|delay(?:s|ed)?|ban(?:s|ned)?|restrict(?:s|ed)?|impos(?:es|ed)|approv(?:es|ed)|fund(?:s|ed)|halt(?:s|ed)?|sign(?:s|ed)?|deploy(?:s|ed)?|releas(?:es|ed)|discover(?:s|ed)?|cut(?:s)?|award(?:s|ed)?|lift(?:s|ed)?|adopt(?:s|ed)?|land(?:s|ed)?|dock(?:s|ed)?|takes? effect)\b'
DISASTER = r'\b(?:earthquakes?|tsunamis?|wildfires?|flood(?:s|ing)?|cyclones?|hurricanes?|typhoons?)\b'
EMERGENCY = r'\b(?:mass evacuations?|evacuation orders?|orders? (?:mandatory |mass )?evacuations?|state of emergency|national emergency)\b'
TREATY = r'\b(?:treaty|trade agreement|trade deal)\b'
IN_FORCE = r'\b(?:ratif(?:y|ies|ied)|takes? effect|enters? into force|signed|signs?)\b'


def world_route(item):
    title = item['title']
    lead = title + '. ' + item.get('excerpt', '')[:300]
    if any(rx.search(title) for rx in (HYPE, ROUTINE, PROMO)):
        return None
    if any(has(p, title) for p in (LIVE, COMMENTARY, TECH_SPECULATION, TECH_LOW_VALUE)):
        return None
    if '?' in title or has(r"\b(could|might|proposal|proposes?|urges?|calls? for|threatens? to|talks over|polls?|would|if approved)\b", title):
        return None
    if has(r"\b(disputed|unverified|unconfirmed|claims?|denies|alleges?|no evidence|not independently verified)\b", lead):
        return None

    disruption = r"\b(disrupts?|disrupted|shuts? down|shut down|knocks? out|restores?|restored|cuts? off|reopens?|reopened|resumes?|resumed|closes?|closed|halts?|halted|blocks?|blocked|without power|without water)\b"
    if has(TECH_SECURITY, title) and has(TECH_SECURITY_ACTION, title):
        return 'technology'
    if has(EVENT, title) or has(TECH_POLICY_ACTION, title) or has(disruption, title):
        if has(SPACE_BEAT, title):
            return 'space'
        if has(TECH_AI, title):
            return 'ai'
        if has(TECH_BEAT, title):
            return 'technology'

    hazard = r"\b(landslides?|drought|famine|outbreak|blackouts?|earthquakes?|wildfires?|floods?|flooding|tsunamis?|cyclones?|hurricanes?|typhoons?)\b"
    relief = r"\b(aid|relief supplies|humanitarian|refugees?|vaccination|evacuation|border crossings?|hospitals?)\b"
    lifeline = r"\b(ports?|shipping|straits?|canals?|trade routes?|exports?|imports?|grain|fuel shipments?|power grids?|drinking water|water supply|electricity)\b"
    impact = r"\b(evacuat\w*|displac\w*|stranded|shelter|state of emergency|without (?:power|water|food)|kills?|killed|destroys?|destroyed)\b"
    relief_action = r"\b(arrives?|arrived|reaches?|reached|delivered|begins?|began|regains?|regained)\b"
    if has(hazard, title) and (has(impact, lead) or has(disruption, lead)):
        return 'world'
    if has(r'\b(crossings?|corridors?|convoys?)\b', title) and has(disruption, title) and has(relief, item.get('excerpt', '')[:300]):
        return 'world'
    if has(relief, title) and (has(disruption, title) or has(relief_action, title)):
        return 'world'
    if has(lifeline, title) and (has(disruption, title) or has(r"\b(export ban|embargo)\b", title) and has(IN_FORCE, title)):
        return 'world'
    if has(r"\b(ceasefire|truce)\b", title) and has(r"\b(takes? effect|enters? into force|begins?|began|expires?|expired|ends?|ended)\b", title):
        return 'world'
    if has(r"\b(fighting|war|strikes?|shelling|conflict)\b", title) and has(r"\b(displac\w*|evacuat\w*|without power|without water)\b", title):
        return 'world'
    return None


AI_SUBJECT = r'\b(?:ai|artificial intelligence|machine learning|deep learning|neural networks?|(?:language|reasoning|diffusion|foundation) models?|llms?)\b'
SCIENCE_SUBJECT = r'\b(?:fusion|superconduct\w*|quantum\w*|batter(?:y|ies)|photonic\w*|materials science|solid.state electrolytes?)\b'
FINDING = r'\b(?:finds?|found|detect(?:s|ed|ion)?|discover(?:s|ed|y)?|observ(?:es?|ed|ation)|measur(?:es?|ed|ement)|demonstrat(?:es?|ed|ion)|replicat(?:es?|ed|ion)|outperform(?:s|ed)?|reveals?|identified|identifies|improv(?:es|ed)|reduc(?:es|ed)|fail(?:s|ed)?)\b'
EVIDENCE = r'\b(?:study|researchers?|scientists?|experiments?|evaluat\w*|benchmarks?|datasets?|trials?|measurements?|observations?|peer.reviewed|telescope\w*|spectra|replication)\b'


def tech_section(i):
    title, excerpt = i['title'], i['excerpt']
    lead = title+' '+excerpt[:800]
    if (has(TECH_SECURITY,title) and has(TECH_SECURITY_ACTION,lead)) or (
        has(CVE,lead) and has(r'\b(CVE|vulnerabilit\w*|security advisory|security update|patch\w*)\b',title)
    ):
        return 'technology'
    if has(AI_SUBJECT, title) and has(FINDING, title) and has(EVIDENCE, lead): return 'ai'
    if publisher_domain(i['url']) in ('news.mit.edu', 'quantamagazine.org') and has(AI_SUBJECT, lead) and has(EVIDENCE, lead):
        return 'ai'
    if publisher_domain(i['url'])=='simonwillison.net': return 'ai'
    if (has(TECH_AI,title) and not has(TECH_INFRA,title)) or (
        has(TECH_AI,excerpt) and has(TECH_RELEASE_SUBJECT,title) and has(TECH_RELEASE,title) and not has(TECH_INFRA,title)
    ):
        return 'ai'
    return 'technology'


def priority(category,i):
    title, excerpt = i['title'], i['excerpt']
    lead=title+' '+excerpt[:800]
    journal=i['kind']=='Journal feed'
    authoritative=i['weight']>=3
    domain=publisher_domain(i['url'])
    specialist=domain in FOCUS['space']
    reporting=i['kind']=='Publisher reporting' and bool(domain)
    if i.get('world_feed', False):
        if world_route(i) != category:
            return 0, ''
        return 9, ('Major international development' if category == 'world'
                   else 'World reporting with a direct topic overlap')
    if category == 'world':
        return 0, ''
    if PROMO.search(title) or ROUTINE.search(title) or has(COMMENTARY,title): return 0,''
    score=0
    reason=''
    if category=='space':
        research_signal=(has(FINDING,title) and has(EVIDENCE,lead)) or has(RESEARCH,title) or (has(ASTRO,title) and has(RESEARCH,excerpt) and has(METHOD,excerpt))
        if domain in ('eso.org', 'quantamagazine.org') and has(r'\b(stars?|astronomers?|cosmos|planets?)\b', title) and has(FINDING, lead) and has(METHOD, lead):
            score, reason = 15, 'Astronomy result tied to a reported observation'
        elif has(ASTRO,lead) and research_signal and (journal or authoritative or specialist or i['kind']=='Preprint repository'):
            score=15 if i['kind']!='Preprint repository' else 9
            if has(r'\b(first detection|direct detection|first measurement)\b',title): score+=2
            reason='Astronomy finding or measurement'
        elif (authoritative or specialist) and has(MILESTONE,title): score,reason=10,'Reported mission milestone'
        elif domain=='spacenews.com' and has(r'\b(contract award\w*|launch contract|launch license|spectrum allocation|satellite procurement)\b',lead) and has(ACTION,lead): score,reason=8,'Reported space industry or regulatory action'
    elif category in TECH_FAMILY:
        if tech_section(i)!=category: return 0,''
        if i['kind'] in ('Journal feed','Preprint repository'):
            return 0,''
        if reporting:
            score,reason=tech_news_priority(title,excerpt)
            if has(TECH_LOW_VALUE,title) or has(TECH_SPECULATION,title): return 0,''
        subject = AI_SUBJECT if category == 'ai' else SCIENCE_SUBJECT
        if domain in ('news.mit.edu', 'quantamagazine.org') and category == 'ai' and has(subject, lead) and has(EVIDENCE, lead) and has(FINDING, lead) and not has(TECH_SPECULATION, title):
            score, reason = 15, 'AI research finding described in the headline or feed summary'
        if reporting and has(subject, lead) and has(FINDING, title) and has(EVIDENCE, lead):
            score, reason = 15, 'Reported research result with an evidence signal'
        if not score and domain=='simonwillison.net' and category=='ai' and i['kind']=='Practitioner blog':
            if (has(r'\b(local inference|locally|open.weight|open models?|quantiz\w*|gguf|llama\.cpp|ollama|vram|mlx)\b',lead)
                and has(r'\b(model\w*|inference|benchmark\w*|llm\w*|weights|tokens?|vram)\b',lead)
                and has(r'\b(releases?|released|tests?|tested|benchmarks?|measured|results?|tokens/sec|runs? on)\b',lead)
                and not has(TECH_SPECULATION,title) and not has(TECH_LOW_VALUE,title)):
                score,reason=8,'Practitioner coverage of a local or open-model development'
        if not score and category=='technology' and domain=='servethehome.com':
            if (has(r'\b(mini.?pcs?|workstation\w*|nas|servers?|storage|ssd\w*|networking|switch\w*|ethernet)\b',title)
                and has(r'\b(review|test\w*|benchmark\w*|measur\w*)\b',lead)
                and has(r'\b(throughput|idle power|power consumption|watts?|temperature\w*|latency|[0-9.]+\s*(gbps|gbe|mb/s|gb/s))\b',lead)
                and not has(TECH_LOW_VALUE,title) and not has(TECH_SPECULATION,title)):
                score,reason=8,'Hands-on hardware coverage with performance or power details'
        if not score and category=='technology' and domain=='arstechnica.com':
            if (has(r'\b(windows|linux|macos|operating system\w*|networking|enterprise software|filesystems?)\b',title)
                and has(r'\b(releases?|released|ships?|rolls? out|gains?|drops? support|ends? support|removes?|deprecates?)\b',title)
                and not has(TECH_LOW_VALUE,title) and not has(TECH_SPECULATION,title)):
                score,reason=8,'Reported operating-system or infrastructure change'
        advisory=i['kind'] in ('Vendor publication','Official security source','Agency publication') or reporting
        if advisory and has(CVE,lead) and (has(CVE,title) or has(r'\b(vulnerabilit\w*|security advisory|security update|patch\w*)\b',title)):
            if has(EXPLOIT,lead) and not has(NEGATIVE,lead): score,reason=13,'CVE with reported active exploitation'
            elif has(SEC_IMPACT,lead) and has(DEFENSE,lead) and score<10: score,reason=10,'CVE with stated impact and remediation'
        if not score and category=='ai' and reporting and has(TECH_AI,title) and has(r'\b(open weights|model weights|benchmark|evaluation|dataset)\b',lead) and has(r'\b(publishes|published|releases|released|finds|found|evaluates)\b',title):
            score,reason=8,'Reported AI evaluation or release of research materials'
        if not score and (authoritative or reporting) and has(REG,title) and has(ACTION,title):
            score,reason=10,'Reported regulatory or court action'
    if not score: return 0,''
    # Style is a penalty, not evidence that the reporting is false.
    score-=4 if HYPE.search(title) else 0
    if has(r'\b(curiosity blog|mission diary|weekly mission update)\b',title): score-=4
    if score<6: return 0,''
    return score,reason


def browse_priority(category, item):
    """Limited secondary rule: recognizable topic plus a usable source excerpt."""
    title, excerpt = item['title'], item['excerpt']
    domain = publisher_domain(item['url'])
    if item.get('world_feed') or category == 'world': return 0,''
    if domain not in FOCUS[category] or len(excerpt.strip()) < 45:
        return 0,''
    if item['kind'] not in ('Publisher reporting','Practitioner blog','Agency publication'):
        return 0,''
    if any(rx.search(title) for rx in (HYPE, PROMO, ROUTINE)) or has(COMMENTARY,title) or has(TECH_LOW_VALUE,title) or has(TECH_SPECULATION,title):
        return 0,''
    lead=title+' '+excerpt[:800]
    if category in TECH_FAMILY and tech_section(item)!=category:
        return 0,''
    if category=='space' and has(r'\b(spacecraft|mission|satellites?|moon|mars|telescope\w*|asteroid\w*|comet\w*|astronom\w*|planet\w*|rockets?|orbit\w*|galax\w*)\b',title):
        return 5,'Additional space reporting'
    if category=='ai' and has(TECH_AI,lead) and has(r'\b(models?|agents?|inference|benchmark\w*|weights|tools?|training|deployment|regulation)\b',lead):
        return 5,'Additional AI reporting'
    if category=='technology' and has(r'\b(software|hardware|cloud|network\w*|storage|chips?|linux|windows|macos|browsers?|platforms?|smartphones?|startups?|data cent(?:er|re)s?|operating systems?)\b',lead):
        return 5,'Additional technology reporting'
    return 0,''


def development(i):
    author=', '.join(i.get('authors',[])[:8])
    if len(i.get('authors',[]))>8: author+=' et al.'
    venue=i.get('venue') or i['org']; date=i['published'].date().isoformat()
    citation=f"{author or i['org']} ({date}). {i['title'].rstrip('.')}."
    if author or venue!=i['org']: citation+=f' {venue}.'
    links=[i['url']]; doi=i.get('doi','')
    if doi:
        resolver='https://doi.org/'+quote(doi,safe='/()[]:;._-+')
        citation+=f' DOI: {doi}.'
        if (urlsplit(i['url']).hostname or '').lower() not in ('doi.org','dx.doi.org'):
            links.append(resolver)
        else:
            links=[resolver]
    note=('Preprint: the feed does not establish peer review.' if i['kind']=='Preprint repository'
          else 'Source-feed metadata only; no independent verification or significance assessment.')
    excerpt=i['excerpt']
    if len(excerpt)>520: excerpt=excerpt[:517].rsplit(' ',1)[0]+'...'
    return {'headline':i['title'], 'what_happened':excerpt or 'The feed supplied a headline only. Open the source for details.',
            'why_it_matters':note, 'key_details':['Citation: '+citation,'Date basis: feed publication date (UTC).',
            'Source type: '+i['kind'],'Selected for: '+i['selection_reason']],
            'sources':links, 'image':i.get('image',''), 'images':i.get('images', []), 'confidence':'Preliminary'}
OG_TOPICS = ('space', 'world', 'technology', 'ai', 'cybersecurity')
OG_LIMIT = 25


def page_image(url):
    """Read the article's own preview image (og:image / twitter:image)."""
    try:
        req = Request(url, headers={'User-Agent': 'Mozilla/5.0 (DailyBriefings)', 'Accept': 'text/html'})
        with urlopen(req, timeout=8) as response:
            if 'html' not in (response.headers.get('Content-Type') or 'html'):
                return ''
            page = response.read(400_000).decode('utf-8', errors='replace')
    except Exception:
        return ''
    for tag in re.findall(r'<meta\b[^>]*>', page, re.I):
        if re.search(r'(property|name)\s*=\s*["\'](og:image(:secure_url)?|twitter:image(:src)?)["\']', tag, re.I):
            found = re.search(r'content\s*=\s*["\']([^"\']+)', tag, re.I)
            if found:
                src = urljoin(url, html.unescape(found.group(1).strip()))
                if src.startswith('https://') and not re.search(r'(logo|default|placeholder|1x1|pixel)', src, re.I):
                    return src
    return ''


def add_page_images(output):
    """Fill in missing photos from article pages, starting with Space and World Events."""
    wanted = []
    for topic in OG_TOPICS:
        for story in output['briefings'].get(topic, {}).get('developments', []):
            if not story.get('image') and story.get('sources'):
                wanted.append(story)
    wanted = wanted[:OG_LIMIT]
    if not wanted:
        return
    with futures.ThreadPoolExecutor(max_workers=6) as pool:
        for story, image in zip(wanted, pool.map(lambda s: page_image(s['sources'][0]), wanted)):
            if image:
                story['image'] = image
    print('page images added:', sum(1 for s in wanted if s.get('image')), 'of', len(wanted))

def main():
    now=dt.datetime.now(UTC); start=now-dt.timedelta(hours=24)
    dest=ROOT/'data'/'latest.json'
    try:
        prior=json.loads(dest.read_text(encoding='utf-8'))
        prior=prior.get('briefings',{}) if isinstance(prior,dict) else {}
        if not isinstance(prior,dict): prior={}
    except (OSError, ValueError):
        prior={}
    used=(set(),set(),set())
    def remember(url,title,doi=''):
        used[0].add(canonical(url))
        used[1].add(re.sub(r'\W+',' ',title.casefold()).strip())
        if doi: used[2].add(doi.casefold())
    def carry_forward(category, count, fresh_only=False):
        tab=prior.get(category,{})
        if not isinstance(tab,dict): return []
        rows=tab.get('developments',[])
        if not isinstance(rows,list): return []
        kept=[]
        for old in rows:
            if len(kept)>=count: break
            if not isinstance(old,dict): continue
            published = timestamp(old.get('published_at'))
            if fresh_only and (not published or not start <= published <= now): continue
            title=old.get('headline'); urls=old.get('sources'); keys=old.get('key_details',[])
            if not isinstance(title,str) or not isinstance(urls,list) or not urls or not isinstance(urls[0],str): continue
            key=canonical(urls[0]); title_key=re.sub(r'\W+',' ',title.casefold()).strip()
            keys=[x for x in keys if isinstance(x,str)] if isinstance(keys,list) else []
            dois=[unquote(urlsplit(u).path.lstrip('/')).casefold() for u in urls if isinstance(u,str) and canonical(u) and (urlsplit(u).hostname or '') in ('doi.org','dx.doi.org')]
            if not key or key in used[0] or title_key in used[1] or any(d in used[2] for d in dois): continue
            if PROMO.search(title) or ROUTINE.search(title) or has(COMMENTARY,title) or (category in TECH_FAMILY and (has(TECH_LOW_VALUE,title) or has(TECH_SPECULATION,title) or any(x in ('Source type: Journal feed','Source type: Preprint repository') for x in keys))): continue
            remember(urls[0],title)
            used[2].update(dois)
            kept.append(dict(old,key_details=list(dict.fromkeys(keys+['Earlier coverage: saved from an earlier update.'])),coverage='saved'))
        return kept
    feeds=json.loads((ROOT/'feeds.json').read_text(encoding='utf-8'))
    results={}; errors={}
    paused={
        'https://www.esa.int/rssfeed/Our_Activities/Space_Exploration',
        'https://export.arxiv.org/rss/astro-ph',
        'https://www.imf.org/en/News/RSS',
        'https://www.worldbank.org/en/news/all?format=rss',
    }
    def supports(c):
        sources=list(feeds.get(c,[]))
        if c in ('ai','cybersecurity'):
            sources+=feeds.get('technology',[])
        return [u for u in dict.fromkeys(sources) if u not in paused and not publisher_domain(u)
                and (c not in TECH_FAMILY or classify(u)[1] not in ('Journal feed','Preprint repository'))]
    urls={u for c in TITLES for u in supports(c)}
    overrides={d:[u for c in TITLES for u in feeds.get(c,[]) if publisher_domain(u)==d] for d in PUBLISHERS}
    with futures.ThreadPoolExecutor(max_workers=8) as pool:
        tasks={pool.submit(collect,u,None,now):u for u in urls}
        tasks.update({pool.submit(publisher_items,d,None,now,overrides[d]):d for d in PUBLISHERS})
        for f in futures.as_completed(tasks):
            u=tasks[f]
            try: results[u]=f.result()
            except Exception as exc: errors[u]=f'{u}: {type(exc).__name__}: {exc}'
    output=dict(generated_at=now.isoformat(),window_start=start.isoformat(),window_end=now.isoformat(),briefings={})
    world_sources = list(dict.fromkeys([*FOCUS['world'], *supports('world')]))
    world_entries = [dict(item, world_feed=True) for u in world_sources for item in results.get(u, [])]
    topics = ('ai', 'space', 'technology', 'world')
    selected = {topic: [] for topic in topics}
    sources_by_topic = {}
    ranked = []
    for c in topics:
        sources = [*FOCUS[c], *supports(c)]
        if c == 'technology':
            sources += [*FOCUS['cybersecurity'], *supports('cybersecurity')]
        configured = list(dict.fromkeys(sources))
        sources_by_topic[c] = list(dict.fromkeys(configured + world_sources))
        entries = [i for u in configured if c != 'world' and u not in world_sources for i in results.get(u, [])]
        entries.extend(i for i in world_entries if world_route(i) == c)
        for item in entries:
            published = item['published']
            if published > now or (c == 'world' and published < start):
                continue
            score, reason = priority(c, item)
            if not score:
                score, reason = browse_priority(c, item)
            if score:
                ranked.append((score, published, c, item, reason))

    ranked.sort(key=lambda candidate: candidate[:2], reverse=True)
    remaining = 30

    def take(candidates, coverage):
        nonlocal remaining
        for score, published, topic, item, reason in candidates:
            if remaining == 0:
                break
            if topic == 'world' and len(selected['world']) >= 2:
                continue
            key = canonical(item['url'])
            title_key = re.sub(r'\W+', ' ', item['title'].casefold()).strip()
            doi = item.get('doi', '').casefold()
            if not key or key in used[0] or title_key in used[1] or (doi and doi in used[2]):
                continue
            remember(item['url'], item['title'], doi)
            row = development(dict(item, selection_reason=reason))
            selected[topic].append(dict(row, published_at=published.isoformat(), coverage=coverage))
            remaining -= 1

    fresh = [candidate for candidate in ranked if candidate[1] >= start]
    # Keep room for up to two qualifying current world stories.
    take((row for row in fresh if row[2] == 'world'), 'fresh')
    take((row for row in fresh if row[2] != 'world'), 'fresh')

    def take_saved(fresh_only):
        nonlocal remaining
        for source in ('ai', 'space', 'technology', 'cybersecurity'):
            topic = 'technology' if source == 'cybersecurity' else source
            rows = carry_forward(source, remaining, fresh_only)
            selected[topic].extend(rows)
            remaining -= len(rows)

    take_saved(fresh_only=True)
    take((row for row in ranked if row[1] < start), 'earlier')
    take_saved(fresh_only=False)

    for c in topics:
        title = TITLES[c]
        developments = selected[c]
        configured = sources_by_topic[c]
        if c == 'space':
            with futures.ThreadPoolExecutor(max_workers=4) as pool:
                for row, images in zip(developments, pool.map(space_images, developments)):
                    row['images'] = images
                    row['image'] = next(iter(images), '')
        developments.sort(
            key=lambda row: timestamp(row.get('published_at') or '')
            or dt.datetime.min.replace(tzinfo=UTC),
            reverse=True,
        )
        status='published' if developments else 'no_new_feed_items' if any(u in results for u in configured) else 'unavailable'
        note={'published':'Source-feed digest ranked by concrete evidence signals and source type. Citation metadata comes from feeds. Linked pages and claims are not independently verified.',
              'no_new_feed_items':'No items met the priority rules in the feeds that loaded. This is not a claim that nothing important happened.',
              'unavailable':'No configured feeds could be read for this category.'}[status]
        if any(x['coverage'] != 'fresh' for x in developments): note+=' Includes earlier coverage; see original publication dates.'
        issues=[errors[u] for u in configured if u in errors]
        missing=[PUBLISHERS[d][0] for d in FOCUS[c] if d in errors]
        if missing: note+=' Preferred feeds unavailable: '+', '.join(missing)+'.'
        if any(u in errors for u in configured if u not in FOCUS[c]): note+=' Some supporting feeds did not load.'
        output['briefings'][c]=dict(title=title,status=status,summary=[i['headline'] for i in developments[:5]],
            developments=developments,monitoring=[],research=[],editorial_note=note,feed_errors=issues)
        print(c, status, len(developments), 'published;', len(issues), 'feed errors')
        for u in configured:
            if u in results: print('  ',u,':',len(results[u]),'usable dated entries')
        for issue in issues: print(issue)
    if not results and not any(v['developments'] for v in output['briefings'].values()):
        print('No feeds or saved articles available; preserving the existing file.',file=sys.stderr)
        return 1
            add_page_images(output)
    dest.parent.mkdir(exist_ok=True)
    tmp=dest.with_suffix('.tmp'); tmp.write_text(json.dumps(output,indent=2,ensure_ascii=False)+'\n',encoding='utf-8'); tmp.replace(dest)
    return 0


if __name__=='__main__':
    sys.exit(main())
