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
FOCUS = {'space': ('nasa.gov','universetoday.com','space.com','spacenews.com'),
         'technology': ('techcrunch.com','reuters.com','arstechnica.com','servethehome.com'),
         'ai': ('techcrunch.com','reuters.com','simonwillison.net','arstechnica.com'), 'cybersecurity': ('techcrunch.com','reuters.com','bleepingcomputer.com','arstechnica.com'), 'world': ('apnews.com', 'bbc.co.uk', 'theguardian.com')}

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
