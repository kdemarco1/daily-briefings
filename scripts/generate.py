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
    'space': ('nasa.gov', 'universetoday.com', 'space.com', 'spacenews.com', 'eso.org', 'quantamagazine.org', 'chandra.cfa.harvard.edu'),
