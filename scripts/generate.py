"""One-time local SIGNAL installer. Do not upload as scripts/generate.py."""
import re
import sys
from pathlib import Path

MARK = '/* SIGNAL all-view preview */'
ANCHOR = 'const rows = list(briefing?.developments).map(makeArticle).filter(Boolean);'
PATCH = """const allPreview = selected === 'all';
      const rows = list(briefing?.developments).map(makeArticle).filter(Boolean);
      if (allPreview) {
        /* SIGNAL all-view preview */
        rows.splice(2);
        for (const row of rows) {
          row.querySelector('p')?.remove();
          row.querySelector('details')?.remove();
        }
        const tab = buttons.find(button => button.dataset.category === key);
        if (tab) {
          const more = node('button', 'See all');
          more.type = 'button';
          more.style.marginInlineStart = '0.6em';
          more.setAttribute('aria-label', `See all ${label} stories`);
          more.addEventListener('click', () => {
            tab.click();
            tab.focus();
            tab.scrollIntoView({ block: 'nearest' });
          });
          section.querySelector('h2')?.append(more);
        }
        if (!rows.length) {
          const unavailable = briefing?.status === 'unavailable';
          if (unavailable) missing = true;
          section.append(node('p', unavailable ? 'Source feeds unavailable.' : 'No articles selected.', 'empty'));
          root.append(section);
          continue;
        }
      }"""


def update(app, page):
    if MARK not in app:
        if app.count(ANCHOR) != 1 or "const buttons =" not in app or "section.append(node('h2', label));" not in app:
            raise ValueError('This app.js does not match the compact SIGNAL reader. No files changed.')
        app = app.replace(ANCHOR, PATCH, 1)
    page, n = re.subn(r'''(<script\b[^>]*\bsrc\s*=\s*["'])app\.js(?:\?[^"']*)?(["'])''', r'\g<1>app.js?v=allview1\2', page, flags=re.I)
    if n != 1:
        raise ValueError('Could not identify exactly one app.js script tag. No files changed.')
    return app, page


def main():
    paths = [Path('app.js'), Path('index.html')]
    try:
        previous = [path.read_text(encoding='utf-8-sig') for path in paths]
        changed = update(*previous)
        for path, old, new in zip(paths, previous, changed):
            if old != new:
                path.write_text(new, encoding='utf-8')
        print('Ready. Commit app.js and index.html only.')
    except (OSError, ValueError) as error:
        sys.exit(str(error))


if __name__ == '__main__':
    main()
