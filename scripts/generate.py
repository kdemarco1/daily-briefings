"""Run from the root of your local daily-briefings checkout (Python 3.9+)."""
import html
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

WORKFLOW = Path('.github/workflows/daily.yml')
INDEX = Path('index.html')
SOURCES = Path('sources.html')
MARK = 'data-signal-sources="1"'
GROUPS = {
    'Space': [('NASA', 'https://www.nasa.gov/'), ('Universe Today', 'https://www.universetoday.com/'), ('Space.com', 'https://www.space.com/'), ('SpaceNews', 'https://spacenews.com/')],
    'Technology': [('TechCrunch', 'https://techcrunch.com/'), ('Reuters Technology', 'https://www.reuters.com/technology/'), ('Ars Technica', 'https://arstechnica.com/'), ('ServeTheHome', 'https://www.servethehome.com/')],
    'AI': [('Simon Willison’s Weblog', 'https://simonwillison.net/')],
    'Cybersecurity': [('BleepingComputer', 'https://www.bleepingcomputer.com/')],
    'World Events': [('AP News', 'https://apnews.com/'), ('BBC News', 'https://www.bbc.com/news/world')],
}

def read(path):
    return path.read_text(encoding='utf-8-sig')


def update_schedule(text):
    match = re.search(r'(?m)^([ \t]+)schedule:[ \t]*(?:#[^\n]*)?\n', text)
    if not match or not re.search(r'(?m)^  workflow_dispatch:', text):
        raise ValueError('Could not find the expected schedule and manual trigger in daily.yml.')
    indent = len(match[1])
    tail = text[match.end():]
    boundary = re.search(r'(?m)^ {0,' + str(indent) + r'}[\w\'\"][^\n]*:', tail)
    end = match.end() + (boundary.start() if boundary else len(tail))
    old = text[match.end():end]
    if not re.search(r'(?m)^ +-[ ]+cron:', old):
        raise ValueError('Expected at least one cron entry under schedule.')
    if any(line.strip() and not re.match(r"^\s*(?:-\s+cron:|timezone:|#)", line) for line in old.splitlines()):
        raise ValueError('Unexpected settings under schedule; review daily.yml manually.')
    return text[:match.end()] + ' ' * (indent+2) + "- cron: '17 */4 * * *'\n" + text[end:]


def update_index(text):
    if MARK in text:
        return text
    nav = re.search(r'(?is)<nav\b[^>]*>(.*?)</nav\s*>', text)
    if not nav:
        raise ValueError('Expected a navigation bar in index.html; no files changed.')
    link = ('<a '+MARK+' href="sources.html" style="display:inline-block;'
            'padding:0.35rem 0.6rem;border:1px solid currentColor;border-radius:0.35rem;'
            'font:inherit;text-decoration:none;color:inherit;white-space:nowrap">Sources</a>')
    return text[:nav.end(1)] + '\n    '+link+'\n' + text[nav.end(1):]


def urls(value):
    if isinstance(value, dict):
        for key, item in value.items():
            yield from urls(key)
            yield from urls(item)
    elif isinstance(value, list):
        for item in value:
            yield from urls(item)
    elif isinstance(value, str) and value.startswith(('https://', 'http://')):
        yield value


def domain(url):
    try:
        host = urlsplit(url).hostname or ''
    except ValueError:
        return ''
    return host.lower().removeprefix('www.')


def sources_page(feed_config):
    groups = {name: list(rows) for name, rows in GROUPS.items()}
    known = {domain(url) for rows in groups.values() for _,url in rows} | {'bbc.co.uk'}
    extra = []
    for url in sorted(set(urls(feed_config))):
        host = domain(url)
        if host and not any(host == d or host.endswith('.'+d) for d in known):
            extra.append((host+' (configured feed)',url))
    if extra:
        groups['Other configured feeds'] = extra
    esc = html.escape
    sections = '\n'.join('<section><h2>'+esc(group)+'</h2><ul>'+''.join(
        '<li><a href="'+esc(url,quote=True)+'" target="_blank" rel="noopener noreferrer">'+esc(name)+'</a></li>'
        for name,url in rows)+'</ul></section>' for group,rows in groups.items())
    return """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>SIGNAL · Sources</title><style>
:root{color-scheme:dark}*{box-sizing:border-box}body{margin:0;background:#10151f;color:#e7edf7;font:1rem/1.5 system-ui,sans-serif}main{max-width:780px;margin:auto;padding:1rem}nav{display:flex;gap:.5rem;border-bottom:1px solid #354254;padding-bottom:.65rem}nav a{padding:.25rem .6rem;border:1px solid #526179;border-radius:.35rem;text-decoration:none}nav [aria-current]{border-color:#78e0d1}a{color:#8de7dd}a:focus-visible{outline:2px solid #8de7dd;outline-offset:3px}h1{font-size:1.25rem;margin:1rem 0 .5rem}h2{font-size:.9rem;margin:0 0 .4rem;color:#c4d2e5}li{margin:.2rem 0;overflow-wrap:anywhere}ul{margin:0;padding-left:1.2rem}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr));gap:1rem}section{border-bottom:1px solid #354254;padding:.4rem 0 .7rem}
</style></head><body><main><nav aria-label="SIGNAL"><a href="index.html">News</a><a href="sources.html" aria-current="page">Sources</a></nav><h1>Sources</h1><div class="grid">
"""+sections+"\n</div></main></body></html>\n"


def main():
    try:
        workflow = update_schedule(read(WORKFLOW))
        index = update_index(read(INDEX))
        feeds = json.loads(read(Path('feeds.json'))) if Path('feeds.json').is_file() else {}
        sources = sources_page(feeds)
        if SOURCES.exists() and '<title>SIGNAL · Sources</title>' not in read(SOURCES):
            raise ValueError('sources.html already exists and is not a SIGNAL Sources page.')
    except (OSError, ValueError) as exc:
        print('No files changed: '+str(exc), file=sys.stderr)
        return 1
    for path, content in ((WORKFLOW,workflow),(INDEX,index),(SOURCES,sources)):
        if not path.exists() or read(path) != content:
            path.write_text(content, encoding='utf-8')
            print('Updated '+str(path))
    return 0


if __name__ == '__main__':
    sys.exit(main())
