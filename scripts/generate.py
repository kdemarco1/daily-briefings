#!/usr/bin/env python3
"""Kris' Daily Briefings: keyless RSS news collection for the GitHub Pages site."""
import concurrent.futures as futures
import datetime as dt
from email.utils import parsedate_to_datetime
import html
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
# How many stories each topic gets (more Space, Tech, and AI; fewer World Events).
PER_TOPIC = {'space': 8, 'technology': 7, 'ai': 7, 'cybersecurity': 5, 'world': 3}
TITLES = {
    'space': 'SPACE | Daily Scientific Intelligence Briefing',
    'technology': 'TECHNOLOGY | Daily Technology & Cybersecurity Briefing',
    'ai': 'AI | News',
    'cybersecurity': 'CYBERSECURITY | News and Advisories',
    'world': 'WORLD EVENTS | Daily Geopolitical & Economic Briefing',
}
# Publisher pages are used only to discover publisher-advertised RSS/Atom links.
PUBLISHERS = {
    # Space
    'nasaspaceflight.com': ('NASASpaceflight', 'https://www.nasaspaceflight.com/', 'https://www.nasaspaceflight.com/feed/'),
    'spaceflightnow.com': ('Spaceflight Now', 'https://spaceflightnow.com/', 'https://spaceflightnow.com/feed/'),
    'phys.org': ('Phys.org', 'https://phys.org/space-news/', 'https://phys.org/rss-feed/space-news/'),
    'skyandtelescope.org': ('Sky & Telescope', 'https://skyandtelescope.org/', 'https://skyandtelescope.org/feed/'),
    # Technology
    'theverge.com': ('The Verge', 'https://www.theverge.com/', 'https://www.theverge.com/rss/index.xml'),
    'theregister.com': ('The Register', 'https://www.theregister.com/', 'https://www.theregister.com/headlines.atom'),
    'technologyreview.com': ('MIT Technology Review', 'https://www.technologyreview.com/', 'https://www.technologyreview.com/feed/'),
    # AI
    'deepmind.google': ('Google DeepMind', 'https://deepmind.google/discover/blog/', 'https://deepmind.google/blog/rss.xml'),
    'openai.com': ('OpenAI', 'https://openai.com/news/', 'https://openai.com/news/rss.xml'),
    'huggingface.co': ('Hugging Face', 'https://huggingface.co/blog', 'https://huggingface.co/blog/feed.xml'),
    # Cybersecurity
    'therecord.media': ('The Record', 'https://therecord.media/', 'https://therecord.media/feed'),
    'krebsonsecurity.com': ('Krebs on Security', 'https://krebsonsecurity.com/', 'https://krebsonsecurity.com/feed/'),
    'securityweek.com': ('SecurityWeek', 'https://www.securityweek.com/', 'https://www.securityweek.com/feed/'),
    # World Events
    'npr.org': ('NPR', 'https://www.npr.org/sections/world/', 'https://feeds.npr.org/1004/rss.xml'),
    # Existing sources
    'news.mit.edu': ('MIT News', 'https://news.mit.edu/topic/artificial-intelligence2', 'https://news.mit.edu/rss/topic/artificial-intelligence2'),
    'eso.org': ('European Southern Observatory', 'https://www.eso.org/public/news/', 'https://www.eso.org/public/news/feed/'),
    'thenewhumanitarian.org': ('The New Humanitarian', 'https://www.thenewhumanitarian.org/', 'https://www.thenewhumanitarian.org/rss/all.xml'),
    'quantamagazine.org': ('Quanta Magazine', 'https://www.quantamagazine.org/', 'https://api.quantamagazine.org/feed/'),
    'bair.berkeley.edu': ('Berkeley AI Research', 'https://bair.berkeley.edu/blog/', 'https://bair.berkeley.edu/blog/feed.xml'),
    'chandra.cfa.harvard.edu': ('Chandra X-ray Center', 'https://chandra.cfa.harvard.edu/press/', 'https://chandra.cfa.harvard.edu/press/xml/'),
    'news.un.org': ('UN News', 'https://news.un.org/en/', 'https://news.un.org/feed/subscribe/en/news/all/rss.xml'),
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
    'space': ('nasa.gov', 'universetoday.com', 'space.com', 'spacenews.com', 'eso.org', 'quantamagazine.org',
              'chandra.cfa.harvard.edu', 'nasaspaceflight.com', 'spaceflightnow.com', 'phys.org', 'skyandtelescope.org'),
    'technology': ('techcrunch.com', 'reuters.com', 'arstechnica.com', 'servethehome.com', 'quantamagazine.org',
                   'theverge.com', 'theregister.com', 'technologyreview.com'),
    'ai': ('techcrunch.com', 'reuters.com', 'simonwillison.net', 'arstechnica.com', 'news.mit.edu', 'quantamagazine.org',
           'bair.berkeley.edu', 'technologyreview.com', 'theverge.com', 'deepmind.google', 'openai.com', 'huggingface.co'),
    'cybersecurity': ('techcrunch.com', 'reuters.com', 'bleepingcomputer.com', 'arstechnica.com',
                      'therecord.media', 'krebsonsecurity.com', 'securityweek.com', 'theregister.com'),
    'world': ('apnews.com', 'bbc.co.uk', 'theguardian.com', 'thenewhumanitarian.org', 'news.un.org', 'npr.org'),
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
ACTION = r'\b(adopt\w*|issu\w*|publish\w*|impos\w*|approv\w*|enact\w*|block\w*|uphold\w*|upheld|overturn\w*|suspend\w*|lift\w*|sign\w*|implement\w*|enters? into force|takes? effect|releases?|released)\b'
REG = r'\b(final rule|court ruling|court order|export controls?|antitrust|data protection|ai regulation|binding regulation)\b'
ECON = r'\b(interest rates?|policy rates?|inflation|consumer price index|gdp|gross domestic product|monetary policy decision)\b'
ECON_MOVE = r'\b(rose|fell|unchanged|held|holds|cut\w*|rais\w*|revis\w*|recorded|increas\w*|decreas\w*|basis points?|percentage points?)\b|\d+(?:\.\d+)?\s*%'
WORLD = r'\b(sanctions?|tariffs?|trade restrictions?|treaty|trade agreement|emergency financing)\b'
CONFLICT = r'\b(ceasefires?|air\s?strikes?|casualt\w*|territorial (?:gains?|control)|battlefield|death toll|military operations?|troop movements?)\b'
COMMENTARY = r'\b(opinion|editorial|explainer|what to know|everything you need to know|week in review|live blog)\b'
QUOTE = '(?:"|\')'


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
    query = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True)
             if not k.lower().startswith('utm_') and k.lower() not in ('fbclid', 'gclid')]
    return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path.rstrip('/'), urlencode(query), ''))


def publisher_domain(url):
    host = (urlsplit(url).hostname or '').lower()
    if host.removeprefix('www.') in {
        'chandra.harvard.edu', 'chandra.cfa.harvard.edu', 'xrtpub.harvard.edu',
        'xrtpub.cfa.harvard.edu', 'chandra.si.edu',
    }:
        return 'chandra.cfa.harvard.edu'
    if host == 'bbc.com' or host.endswith('.bbc.com'):
        return 'bbc.co.uk'
    return next((domain for domain in PUBLISHERS if host == domain or host.endswith('.' + domain)), '')


class FeedLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if (tag == 'link' and 'alternate' in (fields.get('rel') or '').lower().split()
                and (fields.get('type') or '').lower().split(';')[0].strip() in ('application/rss+xml', 'application/atom+xml')
                and fields.get('href')):
            self.urls.append(fields['href'])


def publisher_items(domain, start, end, configured):
    name, page, candidate = PUBLISHERS[domain]
    trials = list(dict.fromkeys([*configured, *([candidate] if candidate else [])]))
    failures = []

    def attempt(urls):
        for url in urls:
            try:
                rows = collect(url, start, end)
                return [i for i in rows if publisher_domain(i['url']) == domain]
            except Exception as exc:
                failures.append(f'{type(exc).__name__}: {exc}')
        return None

    rows = attempt(trials)
    if rows is not None:
        return rows
    req = Request(page, headers={'User-Agent': 'SIGNAL-RSS/3.0', 'Accept': 'text/html'})
    try:
        with urlopen(req, timeout=12) as response:
            base = response.geturl()
            raw = response.read(800_000).decode('utf-8', errors='replace')
        parser = FeedLinks()
        parser.feed(raw)
        advertised = list(dict.fromkeys(urljoin(base, url) for url in parser.urls))
        valid = [u for u in advertised if u not in trials and canonical(u) and publisher_domain(u) == domain]
        rows = attempt(valid[:3])
        if rows is not None:
            return rows
    except Exception as exc:
        failures.append(f'{type(exc).__name__}: {exc}')
    explanation = failures[-1] if failures else 'No publisher-hosted RSS or Atom feed advertised on the supplied page'
    raise ValueError(f'{name}: {explanation}')


def classify(feed):
    host = (urlsplit(feed).hostname or '').removeprefix('www.')
    path = urlsplit(feed).path.lower()
    domain = 'bbc.co.uk' if host == 'feeds.bbci.co.uk' else publisher_domain(feed)
    if domain == 'simonwillison.net':
        return PUBLISHERS[domain][0], 'Practitioner blog', 1
    if domain and domain != 'nasa.gov':
        return PUBLISHERS[domain][0], 'Publisher reporting', 2
    if host == 'nature.com':
        if 'natastron' in path:
            return 'Nature Astronomy', 'Journal feed', 4
        if 'natmachintell' in path:
            return 'Nature Machine Intelligence', 'Journal feed', 4
    hosts = {'aanda.org': ('Astronomy & Astrophysics', 'Journal feed', 4),
             'arxiv.org': ('arXiv', 'Preprint repository', 1),
             'nasa.gov': ('NASA', 'Agency publication', 3),
             'esa.int': ('ESA', 'Agency publication', 3),
             'cisa.gov': ('CISA', 'Official security source', 4),
             'nist.gov': ('NIST', 'Agency publication', 3),
             'microsoft.com': ('Microsoft', 'Vendor publication', 2),
             'federalreserve.gov': ('Federal Reserve', 'Central bank publication', 4),
             'ecb.europa.eu': ('European Central Bank', 'Central bank publication', 4),
             'imf.org': ('International Monetary Fund', 'Institutional publication', 3),
             'worldbank.org': ('World Bank', 'Institutional publication', 3),
             'un.org': ('United Nations', 'Institutional publication', 3)}
    for domain, meta in hosts.items():
        if host == domain or host.endswith('.' + domain):
            return meta
    return host, 'Source publication', 0


def doi_for(entry, url):
    candidates = [text(entry, 'doi'),
                  url if (urlsplit(url).hostname or '').lower() in ('doi.org', 'dx.doi.org') else '',
                  text(entry, 'identifier', 'guid', 'id')]
    for value in candidates:
        value = unquote(value.strip())
        value = re.sub(r'^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)', '', value, flags=re.I)
        if re.fullmatch(r'10\.\d{4,9}/[^\s<>"?#]+', value, re.I):
            return value
    return ''


def attribution(entry):
    names = []
    for child in entry:
        tag = lname(child.tag)
        if tag not in ('author', 'creator'):
            continue
        name = (text(child, 'name') or clean(child.text)) if tag == 'author' else clean(' '.join(child.itertext()))
        if not name:
            continue
        # RSS author may be an email with a display name; do not publish private addresses.
        if '@' in name:
            match = re.search(r'\(([^()@]+)\)\s*$', name)
            name = match.group(1).strip() if match else ''
        if name and name not in names:
            names.append(name)
    return names


# ---------------------------------------------------------------- images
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
        if tag == 'thumbnail' or 'image' in kind or re.search(r'\.(?:jpe?g|png|webp)(?:\?|$)', url, re.I):
            try:
                width = int(child.get('width') or 0)
            except ValueError:
                width = 0
            found.append((width or (150 if tag == 'thumbnail' else 600), url))
    pattern = r'<img\b' + r'[^>]*?' + r'\bsrc\s*=\s*' + QUOTE + r'(https://.+?)' + QUOTE
    for name in ('encoded', 'description', 'summary', 'content'):
        for child in el:
            if lname(child.tag) == name:
                for src in re.findall(pattern, ''.join(child.itertext()), re.I):
                    found.append((500, html.unescape(src)))
    found = [(w, u) for w, u in found if not re.search(r'pixel|tracking|spacer|1x1|gravatar|avatar|logo', u, re.I)]
    return max(found)[1] if found else ''


OG_TOPICS = ('space', 'technology', 'ai', 'cybersecurity', 'world')
OG_LIMIT = 30


def page_image(url):
    """Read the article's own preview image (og:image / twitter:image)."""
    try:
        req = Request(url, headers={'User-Agent': 'Mozilla/5.0 (DailyBriefings)', 'Accept': 'text/html'})
        with urlopen(req, timeout=8) as response:
            page = response.read(400_000).decode('utf-8', errors='replace')
    except Exception:
        return ''
    name_rule = r'(?:property|name)\s*=\s*' + QUOTE + r'(?:og:image(?::secure_url)?|twitter:image(?::src)?)' + QUOTE
    content_rule = r'content\s*=\s*' + QUOTE + r'(.+?)' + QUOTE
    for tag in re.findall(r'<meta\b.*?>', page, re.I | re.S):
        if re.search(name_rule, tag, re.I):
            found = re.search(content_rule, tag, re.I)
            if found:
                src = urljoin(url, html.unescape(found.group(1).strip()))
                if src.startswith('https://') and not re.search(r'logo|default|placeholder|1x1|pixel', src, re.I):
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
        print('page images: no stories needed a photo')
        return
    with futures.ThreadPoolExecutor(max_workers=6) as pool:
        for story, image in zip(wanted, pool.map(lambda s: page_image(s['sources'][0]), wanted)):
            if image:
                story['image'] = image
    print('page images added:', sum(1 for s in wanted if s.get('image')), 'of', len(wanted))


# ---------------------------------------------------------------- feeds
def collect(feed, start, end):
    req = Request(feed, headers={'User-Agent': 'SIGNAL-RSS/2.0',
                                 'Accept': 'application/rss+xml, application/atom+xml, application/xml, text/xml, */*'})
    limit = 16_000_000 if (urlsplit(feed).hostname or '') in ('cisa.gov', 'www.cisa.gov') else 2_000_000
    with urlopen(req, timeout=15) as response:
        body = response.read(limit + 1)
    if len(body) > limit:
        raise ValueError(f'Feed exceeds {limit:,}-byte size limit')
    root = ET.fromstring(body)
    if lname(root.tag).lower() not in ('rss', 'feed', 'rdf'):
        raise ValueError('Not an RSS/Atom feed')
    org, kind, weight = classify(feed)
    out = []
    for el in root.iter():
        if lname(el.tag) not in ('item', 'entry'):
            continue
        published = timestamp(text(el, 'pubDate', 'published', 'date'))
        # An update timestamp is not evidence of a material new development.
        if not published or published > end or (start is not None and published < start):
            continue
        title = text(el, 'title')
        url = text(el, 'link')
        if not url:
            url = next((ch.get('href', '') for ch in el
                        if lname(ch.tag) == 'link' and ch.get('rel', 'alternate') == 'alternate' and ch.get('href')), '')
        if not url or not title:
            continue
        url = urljoin(feed, url)
        if not canonical(url) or not urlsplit(url).path.strip('/'):
            continue
        out.append(dict(title=title, url=url, published=published,
                        excerpt=text(el, 'description', 'summary', 'encoded', 'content')[:1400],
                        org=org, kind=kind, weight=weight, authors=attribution(el), doi=doi_for(el, url),
                        image=image_for(el),
                        venue=text(el, 'publicationName', 'journalTitle') or org))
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
TECH_FAMILY = ('technology', 'ai', 'cybersecurity')


def tech_news_priority(title, excerpt):
    lead = title + ' ' + excerpt[:800]
    if has(TECH_LOW_VALUE, title) or has(TECH_SPECULATION, title):
        return 0, ''
    if has(TECH_SECURITY, title) and has(TECH_SECURITY_ACTION, lead):
        return 11, 'Reported cyber incident, disclosure, or response'
    if has(TECH_POLICY, title) and has(TECH_POLICY_ACTION, title):
        return 10, 'Reported court, regulatory, or enforcement action'
    if has(TECH_AI, lead) and has(TECH_RELEASE_SUBJECT, title) and has(TECH_RELEASE, title) and not has(TECH_SPECULATION, lead):
        return 9, 'Reported AI model, product, or developer-tool release'
    if has(TECH_INFRA, title) and has(TECH_INFRA_ACTION, title) and has(TECH_CONCRETE, lead):
        return 8, 'Reported chip, data center, or cloud infrastructure development'
    return 0, ''


def tech_section(i):
    title, excerpt = i['title'], i['excerpt']
    lead = title + ' ' + excerpt[:800]
    if (has(TECH_SECURITY, title) and has(TECH_SECURITY_ACTION, lead)) or (
            has(CVE, lead) and has(r'\b(CVE|vulnerabilit\w*|security advisory|security update|patch\w*)\b', title)):
        return 'cybersecurity'
    if publisher_domain(i['url']) == 'simonwillison.net':
        return 'ai'
    if (has(TECH_AI, title) and not has(TECH_INFRA, title)) or (
            has(TECH_AI, excerpt) and has(TECH_RELEASE_SUBJECT, title) and has(TECH_RELEASE, title) and not has(TECH_INFRA, title)):
        return 'ai'
    return 'technology'


def priority(category, i):
    title, excerpt = i['title'], i['excerpt']
    lead = title + ' ' + excerpt[:800]
    journal = i['kind'] == 'Journal feed'
    authoritative = i['weight'] >= 3
    domain = publisher_domain(i['url'])
    specialist = domain in FOCUS['space']
    reporting = i['kind'] == 'Publisher reporting' and bool(domain)
    if PROMO.search(title) or ROUTINE.search(title) or has(COMMENTARY, title):
        return 0, ''
    if domain in ('bair.berkeley.edu', 'news.mit.edu', 'quantamagazine.org') and category == 'ai':
        subject = r'\b(models?|learning|training|inference|reasoning|robotics|neural networks?|agents?|benchmarks?)\b'
        result = r'\b(we (?:show|find|introduce|demonstrate|evaluate)|experiments?|measured|outperforms?|reduc(?:es|ed)|improves?|fails?|failure modes?|results show)\b'
        if has(subject, lead) and has(result, lead) and not has(TECH_SPECULATION, title):
            return 15, 'Reported AI research method and result'
    if domain in ('chandra.cfa.harvard.edu', 'eso.org', 'quantamagazine.org') and category == 'space':
        targets = r'\b(black holes?|neutron stars?|supernovae?|supernovas?|galaxies|galaxy|stars?|exoplanets?|pulsars?|quasars?)\b'
        observations = r'\b(detect\w*|observ\w*|discover\w*|measur\w*|reveals?|finds?|found|confirms?|confirmed|imaged|identified)\b'
        if has(targets, lead) and has(observations, lead):
            return 15, 'Reported astronomical observation'
    if domain in ('news.un.org', 'thenewhumanitarian.org') and category == 'world':
        subject = r'\b(aid|food|water|hospitals?|refugees?|civilians?|earthquakes?|floods?|flooding|ports?|crossings?)\b'
        consequence = r'\b(reopens?|reopened|resumes?|resumed|delivered|arrived|evacuated|displaced|cut off|restored|without clean water)\b'
        if has(subject, lead) and has(consequence, title) and not has(r'\b(claims?|alleged|disputed|could|might)\b', title):
            return 12, 'Reported change in humanitarian access or essential services'
        return 0, ''
    score = 0
    reason = ''
    if category == 'space':
        research_signal = has(RESEARCH, title) or (has(ASTRO, title) and has(RESEARCH, excerpt) and has(METHOD, excerpt))
        if has(ASTRO, lead) and research_signal and (journal or authoritative or specialist or i['kind'] == 'Preprint repository'):
            score = 10 if journal else 8 if authoritative else 6
            if has(r'\b(first detection|direct detection|first measurement)\b', title):
                score += 2
            reason = 'Astronomy finding or measurement'
        elif (authoritative or specialist) and has(MILESTONE, title):
            score, reason = 10, 'Reported mission milestone'
        elif domain == 'spacenews.com' and has(r'\b(contract award\w*|launch contract|launch license|spectrum allocation|satellite procurement)\b', lead) and has(ACTION, lead):
            score, reason = 8, 'Reported space industry or regulatory action'
    elif category in TECH_FAMILY:
        if tech_section(i) != category:
            return 0, ''
        if i['kind'] in ('Journal feed', 'Preprint repository'):
            return 0, ''
        if reporting:
            score, reason = tech_news_priority(title, excerpt)
            if has(TECH_LOW_VALUE, title) or has(TECH_SPECULATION, title):
                return 0, ''
        if not score and domain == 'simonwillison.net' and category == 'ai' and i['kind'] == 'Practitioner blog':
            if (has(r'\b(local inference|locally|open.weight|open models?|quantiz\w*|gguf|llama\.cpp|ollama|vram|mlx)\b', lead)
                    and has(r'\b(model\w*|inference|benchmark\w*|llm\w*|weights|tokens?|vram)\b', lead)
                    and has(r'\b(releases?|released|tests?|tested|benchmarks?|measured|results?|tokens/sec|runs? on)\b', lead)
                    and not has(TECH_SPECULATION, title) and not has(TECH_LOW_VALUE, title)):
                score, reason = 8, 'Practitioner coverage of a local or open-model development'
        if not score and category == 'technology' and domain == 'servethehome.com':
            if (has(r'\b(mini.?pcs?|workstation\w*|nas|servers?|storage|ssd\w*|networking|switch\w*|ethernet)\b', title)
                    and has(r'\b(review|test\w*|benchmark\w*|measur\w*)\b', lead)
                    and has(r'\b(throughput|idle power|power consumption|watts?|temperature\w*|latency|[0-9.]+\s*(gbps|gbe|mb/s|gb/s))\b', lead)
                    and not has(TECH_LOW_VALUE, title) and not has(TECH_SPECULATION, title)):
                score, reason = 8, 'Hands-on hardware coverage with performance or power details'
        if not score and category == 'technology' and domain == 'arstechnica.com':
            if (has(r'\b(windows|linux|macos|operating system\w*|networking|enterprise software|filesystems?)\b', title)
                    and has(r'\b(releases?|released|ships?|rolls? out|gains?|drops? support|ends? support|removes?|deprecates?)\b', title)
                    and not has(TECH_LOW_VALUE, title) and not has(TECH_SPECULATION, title)):
                score, reason = 8, 'Reported operating-system or infrastructure change'
        advisory = i['kind'] in ('Vendor publication', 'Official security source', 'Agency publication') or reporting
        if advisory and has(CVE, lead) and (has(CVE, title) or has(r'\b(vulnerabilit\w*|security advisory|security update|patch\w*)\b', title)):
            if has(EXPLOIT, lead) and not has(NEGATIVE, lead):
                score, reason = 13, 'CVE with reported active exploitation'
            elif has(SEC_IMPACT, lead) and has(DEFENSE, lead) and score < 10:
                score, reason = 10, 'CVE with stated impact and remediation'
        if not score and category == 'ai' and reporting and has(TECH_AI, title) and has(r'\b(open weights|model weights|benchmark|evaluation|dataset)\b', lead) and has(r'\b(publishes|published|releases|released|finds|found|evaluates)\b', title):
            score, reason = 8, 'Reported AI evaluation or release of research materials'
        if not score and (authoritative or reporting) and has(REG, title) and has(ACTION, title):
            score, reason = 10, 'Reported regulatory or court action'
    else:
        if has(CONFLICT, lead):
            return 0, ''  # No independent corroboration in this digest.
        if (authoritative or reporting) and has(ECON, title) and has(ECON_MOVE, lead) and not has(r'\b(forecasts?|projections?|preview|speeches?|remarks|minutes)\b', title):
            score, reason = 10, 'Reported economic release or rate decision'
        elif (authoritative or reporting) and has(WORLD, title) and has(ACTION, lead):
            score, reason = 10, 'Reported official trade or policy action'
    if not score:
        return 0, ''
    # Style is a penalty, not evidence that the reporting is false.
    score -= 4 if HYPE.search(title) else 0
    if has(r'\b(curiosity blog|mission diary|weekly mission update)\b', title):
        score -= 4
    if score < 6:
        return 0, ''
    return score, reason


def browse_priority(category, item):
    """Secondary rule: recognizable topic plus a usable source excerpt."""
    title, excerpt = item['title'], item['excerpt']
    domain = publisher_domain(item['url'])
    if category == 'world' and domain in ('news.un.org', 'thenewhumanitarian.org'):
        return 0, ''
    if domain not in FOCUS[category] or len(excerpt.strip()) < 45:
        return 0, ''
    if item['kind'] not in ('Publisher reporting', 'Practitioner blog', 'Agency publication'):
        return 0, ''
    if any(rx.search(title) for rx in (HYPE, PROMO, ROUTINE)) or has(COMMENTARY, title) or has(TECH_LOW_VALUE, title) or has(TECH_SPECULATION, title):
        return 0, ''
    lead = title + ' ' + excerpt[:800]
    if category in TECH_FAMILY and tech_section(item) != category:
        return 0, ''
    if category == 'space' and has(r'\b(spacecraft|mission|satellites?|moon|mars|telescope\w*|asteroid\w*|comet\w*|astronom\w*|planet\w*|rockets?|orbit\w*|galax\w*)\b', title):
        return 5, 'Additional space reporting'
    if category == 'ai' and has(TECH_AI, lead) and has(r'\b(models?|agents?|inference|benchmark\w*|weights|tools?|training|deployment|regulation)\b', lead):
        return 5, 'Additional AI reporting'
    if category == 'cybersecurity' and has(r'\b(breach\w*|ransomware|hack\w*|vulnerabilit\w*|malware|phishing|CVE-\d{4}-\d+|exploit\w*|attack\w*)\b', lead):
        return 5, 'Additional security reporting'
    if category == 'technology' and has(r'\b(software|hardware|cloud|network\w*|storage|chips?|linux|windows|macos|browsers?|platforms?|smartphones?|startups?|data cent(?:er|re)s?|operating systems?)\b', lead):
        return 5, 'Additional technology reporting'
    if category == 'world' and not has(CONFLICT, lead) and has(r'\b(economic|trade|diplomac\w*|sanction\w*|treat\w*|government\w*|inflation|energy|elections?|international|humanitarian)\b', lead):
        return 5, 'Additional world reporting'
    return 0, ''


def select(category, items, excluded=None, ranker=priority):
    def order(pair):
        (score, _), item = pair
        domain = publisher_domain(item['url'])
        news_first = category in TECH_FAMILY and domain in FOCUS[category] and item['kind'] == 'Publisher reporting'
        return (news_first, score + (2 if score and domain in FOCUS[category] else 0), item['weight'], item['published'])
    ranked = sorted(((ranker(category, i), i) for i in items), key=order, reverse=True)
    seen_urls, seen_titles, seen_dois, counts, selected = set(), set(), set(), {}, []
    for (score, reason), i in ranked:
        key = canonical(i['url'])
        title = re.sub(r'\W+', ' ', i['title'].casefold()).strip()
        doi = i.get('doi', '').casefold()
        if excluded and (key in excluded[0] or title in excluded[1] or (doi and doi in excluded[2])):
            continue
        if not score or not key or key in seen_urls or title in seen_titles or (doi and doi in seen_dois) or counts.get(i['org'], 0) >= 3:
            continue
        seen_urls.add(key)
        seen_titles.add(title)
        if doi:
            seen_dois.add(doi)
        counts[i['org']] = counts.get(i['org'], 0) + 1
        selected.append(dict(i, selection_reason=reason))
        if len(selected) == 7:
            break
    return selected


def development(i):
    author = ', '.join(i.get('authors', [])[:8])
    if len(i.get('authors', [])) > 8:
        author += ' et al.'
    venue = i.get('venue') or i['org']
    date = i['published'].date().isoformat()
    citation = f"{author or i['org']} ({date}). {i['title'].rstrip('.')}."
    if author or venue != i['org']:
        citation += f' {venue}.'
    links = [i['url']]
    doi = i.get('doi', '')
    if doi:
        resolver = 'https://doi.org/' + quote(doi, safe='/()[]:;._-+')
        citation += f' DOI: {doi}.'
        if (urlsplit(i['url']).hostname or '').lower() not in ('doi.org', 'dx.doi.org'):
            links.append(resolver)
        else:
            links = [resolver]
    note = ('Preprint: the feed does not establish peer review.' if i['kind'] == 'Preprint repository'
            else 'Source-feed metadata only; no independent verification or significance assessment.')
    excerpt = i['excerpt']
    if len(excerpt) > 520:
        excerpt = excerpt[:517].rsplit(' ', 1)[0] + '...'
    return {'headline': i['title'],
            'what_happened': excerpt or 'The feed supplied a headline only. Open the source for details.',
            'why_it_matters': note,
            'key_details': ['Citation: ' + citation, 'Date basis: feed publication date (UTC).',
                            'Source type: ' + i['kind'], 'Selected for: ' + i['selection_reason']],
            'sources': links,
            'image': i.get('image', ''),
            'published_at': i['published'].isoformat(),
            'confidence': 'Preliminary'}


def main():
    now = dt.datetime.now(UTC)
    start = now - dt.timedelta(hours=24)
    dest = ROOT / 'data' / 'latest.json'
    try:
        prior = json.loads(dest.read_text(encoding='utf-8'))
        prior = prior.get('briefings', {}) if isinstance(prior, dict) else {}
        if not isinstance(prior, dict):
            prior = {}
    except (OSError, ValueError):
        prior = {}
    used = (set(), set(), set())

    def remember(url, title, doi=''):
        used[0].add(canonical(url))
        used[1].add(re.sub(r'\W+', ' ', title.casefold()).strip())
        if doi:
            used[2].add(doi.casefold())

    def carry_forward(category, count):
        """Reuse earlier stories so a quiet topic is never empty."""
        tab = prior.get(category, {})
        rows = tab.get('developments', []) if isinstance(tab, dict) else []
        kept = []
        for old in rows if isinstance(rows, list) else []:
            if len(kept) >= count:
                break
            if not isinstance(old, dict):
                continue
            title = old.get('headline')
            urls = old.get('sources')
            if not isinstance(title, str) or not isinstance(urls, list) or not urls or not isinstance(urls[0], str):
                continue
            key = canonical(urls[0])
            title_key = re.sub(r'\W+', ' ', title.casefold()).strip()
            if not key or key in used[0] or title_key in used[1]:
                continue
            if PROMO.search(title) or ROUTINE.search(title) or has(COMMENTARY, title):
                continue
            remember(urls[0], title)
            kept.append(dict(old, coverage='saved'))
        return kept

    feeds = json.loads((ROOT / 'feeds.json').read_text(encoding='utf-8'))
    results = {}
    errors = {}
    paused = {
        'https://www.esa.int/rssfeed/Our_Activities/Space_Exploration',
        'https://export.arxiv.org/rss/astro-ph',
        'https://www.imf.org/en/News/RSS',
        'https://www.worldbank.org/en/news/all?format=rss',
    }

    def supports(c):
        sources = list(feeds.get(c, []))
        if c in ('ai', 'cybersecurity'):
            sources += feeds.get('technology', [])
        return [u for u in dict.fromkeys(sources) if u not in paused and not publisher_domain(u)
                and (c not in TECH_FAMILY or classify(u)[1] not in ('Journal feed', 'Preprint repository'))]

    urls = {u for c in TITLES for u in supports(c)}
    overrides = {d: [u for c in TITLES for u in feeds.get(c, []) if publisher_domain(u) == d] for d in PUBLISHERS}
    with futures.ThreadPoolExecutor(max_workers=8) as pool:
        tasks = {pool.submit(collect, u, None, now): u for u in urls}
        tasks.update({pool.submit(publisher_items, d, None, now, overrides[d]): d for d in PUBLISHERS})
        for f in futures.as_completed(tasks):
            u = tasks[f]
            try:
                results[u] = f.result()
            except Exception as exc:
                errors[u] = f'{u}: {type(exc).__name__}: {exc}'

    output = dict(generated_at=now.isoformat(), window_start=start.isoformat(), window_end=now.isoformat(), briefings={})
    for c in ('cybersecurity', 'ai', 'technology', 'space', 'world'):
        limit = PER_TOPIC[c]
        configured = list(dict.fromkeys([*FOCUS[c], *supports(c)]))
        entries = [i for u in configured for i in results.get(u, [])]
        fresh = [i for i in entries if start <= i['published'] <= now]
        earlier = [i for i in entries if i['published'] < start]
        developments = []
        # Fill up to this topic's limit: best fresh stories, then other fresh, then earlier ones.
        for pool, label in ((fresh, 'fresh'), (earlier, 'earlier')):
            for ranker in (priority, browse_priority):
                if len(developments) >= limit:
                    break
                for item in select(c, pool, used, ranker=ranker)[:limit - len(developments)]:
                    remember(item['url'], item['title'], item.get('doi', ''))
                    developments.append(dict(development(item), coverage=label))
        saved = carry_forward(c, limit - len(developments))
        developments += saved
        developments.sort(key=lambda row: row.get('published_at') or '', reverse=True)

        status = 'published' if developments else ('no_new_feed_items' if any(u in results for u in configured) else 'unavailable')
        issues = [errors[u] for u in configured if u in errors]
        output['briefings'][c] = dict(title=TITLES[c], status=status,
                                      summary=[i['headline'] for i in developments[:5]],
                                      developments=developments, feed_errors=issues)
        print(c, status, len(entries), 'candidates;', len(developments), 'shown;', len(saved), 'carried over;', len(issues), 'feed errors')
        for issue in issues:
            print(' ', issue)

    if not results and not any(v['developments'] for v in output['briefings'].values()):
        print('No feeds or saved articles available; preserving the existing file.', file=sys.stderr)
        return 1
    add_page_images(output)
    dest.parent.mkdir(exist_ok=True)
    tmp = dest.with_suffix('.tmp')
    tmp.write_text(json.dumps(output, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    tmp.replace(dest)
    return 0


if __name__ == '__main__':
    sys.exit(main())
