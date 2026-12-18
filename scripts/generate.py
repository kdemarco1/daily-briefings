"""Local patch for SIGNAL's compact reader and feed-repair generator."""
BACKEND="def add_reader_status(output, prior_document, feed_rows):\n    old=prior_document.get('briefings',{}) if isinstance(prior_document,dict) else {}\n    if not isinstance(old,dict): old={}\n    history=prior_document.get('seen_article_urls',[]) if isinstance(prior_document,dict) else []\n    if not isinstance(history,list): history=[]\n    baseline=bool(old) or bool(history)\n    def keys(story):\n        links=story.get('sources',[])\n        return [canonical(u) for u in links if isinstance(u,str) and canonical(u)] if isinstance(links,list) else []\n    seen=dict.fromkeys(x for x in history if isinstance(x,str))\n    for tab in old.values():\n        if isinstance(tab,dict):\n            for story in tab.get('developments',[]):\n                if isinstance(story,dict): seen.update(dict.fromkeys(keys(story)))\n    current={}\n    first_new=[]\n    for category, tab in output['briefings'].items():\n        sources=feed_rows[category]\n        selected={k for story in tab['developments'] if story.get('coverage')!='saved' for k in keys(story)[:1]}\n        tab['feed_status']=[dict(name=row['name'],state=row['state'],received=len(row['urls']),\n                                 selected=len(selected & row['urls']),error=row['error']) for row in sources]\n        for story in tab['developments']:\n            ids=keys(story)\n            story['is_new']=bool(baseline and ids and not any(k in seen or k in current for k in ids)\n                                 and story.get('coverage')!='saved')\n            if story['is_new']: first_new.append(story)\n            current.update(dict.fromkeys(ids))\n        tab['developments'].sort(key=lambda x:(x.get('coverage')=='fresh',x['is_new']),reverse=True)\n        tab['summary']=[x['headline'] for x in tab['developments'][:5]]\n    # Keep URL identities, including DOI links, so a returning story is not marked new again.\n    output['seen_article_urls']=list(dict.fromkeys([*seen,*current]))\n    output['last_checked_at']=output['generated_at']\n    old_new=prior_document.get('last_new_story_at') if isinstance(prior_document,dict) else None\n    output['last_new_story_at']=output['generated_at'] if first_new else old_new\n\n\n"
JS_HELPERS="  const stamp = (label, value) => date(value) ? label + ' ' + date(value) : label + ' —';\n  function feedStatus(root) {\n    const panels = Object.entries(categories).filter(([k]) => selected === 'all' || selected === k);\n    if (!panels.some(([k]) => Array.isArray(data.briefings?.[k]?.feed_status))) return;\n    const details = node('details'); details.append(node('summary', 'Feed status'));\n    for (const [key, label] of panels) {\n      const feeds = list(data.briefings?.[key]?.feed_status);\n      if (!feeds.length) continue;\n      details.append(node('strong', label));\n      const rows = node('ul');\n      for (const feed of feeds) {\n        const desc = feed.state === 'unavailable' ? 'Unavailable' : `${feed.received} usable · ${feed.selected} shown`;\n        const li = node('li', `${feed.name}: ${desc}`);\n        if (feed.error) li.append(node('div', feed.error));\n        rows.append(li);\n      }\n      details.append(rows);\n    }\n    root.append(details);\n  }\n\n"
JS_ROWS="      const feeds = list(briefing?.feed_status);\n      const failed = feeds.filter(f => f.state === 'unavailable').length;\n      const total = feeds.length;\n      const health = total ? ` · ${total} feed${total === 1 ? '' : 's'} checked${failed ? ` · ${failed} unavailable` : ''}` : '';\n      if (rows.length) {\n        const savedOnly = list(briefing.developments).every(row => row?.coverage === 'saved');\n        if (savedOnly) section.append(node('p', 'Showing saved stories' + health, 'empty'));\n        section.append(...rows); root.append(section); shown += rows.length;\n      } else if (selected !== 'all' || total) {\n        if (briefing?.status === 'unavailable') missing = true;\n        section.append(node('p', (briefing?.status === 'unavailable' ? 'Source feeds unavailable' : 'No matching stories') + health, 'empty'));\n        root.append(section);\n      }"
import argparse
import ast
from pathlib import Path


def replace_once(source, old, new):
    if source.count(old)!=1: raise ValueError('A required version marker did not match. No files changed.')
    return source.replace(old,new,1)


def update_generator(s):
    if 'def add_reader_status(' in s: return s
    s=replace_once(s,'def main():',BACKEND+'def main():')
    s=replace_once(s,"        prior=prior.get('briefings',{}) if isinstance(prior,dict) else {}", "        prior_document=prior\n        prior=prior.get('briefings',{}) if isinstance(prior,dict) else {}")
    s=replace_once(s,'    used=(set(),set(),set())','    prior_document=locals().get(\'prior_document\',{})\n    used=(set(),set(),set())')
    start="    output=dict(generated_at=now.isoformat(),window_start=start.isoformat(),window_end=now.isoformat(),briefings={})"
    s=replace_once(s,start,start+'\n    feed_rows={}')
    marker='        entries=[i for u in configured for i in results.get(u,[])]'
    s=replace_once(s,marker,marker+"\n        feed_rows[c]=[dict(name=PUBLISHERS[u][0] if u in PUBLISHERS else u,\n                           state='unavailable' if u not in results else 'loaded',\n                           urls={canonical(i['url']) for i in results.get(u,[])},\n                           error=errors.get(u,'')[:240]) for u in configured]")
    marker="    tmp=dest.with_suffix('.tmp')"
    s=replace_once(s,marker,'    add_reader_status(output,prior_document,feed_rows)\n'+marker)
    # Publish diagnostics even when the first run has no usable sources.
    old="    if not results and not any(v['developments'] for v in output['briefings'].values()):\n        print('No feeds or saved articles available; preserving the existing file.',file=sys.stderr)\n        return 1\n"
    if old in s: s=s.replace(old,'',1)
    ast.parse(s); return s


def update_app(s):
    if 'function feedStatus(' in s: return s
    s=replace_once(s,'  function render() {',JS_HELPERS+'  function render() {')
    a="    byId('updated').textContent = updated ? 'Updated ' + updated : '';"
    s=replace_once(s,a,"    byId('updated').textContent = updated ? stamp('Last checked', data.last_checked_at || data.generated_at) + (data.last_checked_at ? ' · ' + stamp('Last new story',data.last_new_story_at) : '') : '';")
    s=replace_once(s,"[host, day,", "[host, day, entry.is_new ? 'New' : '',")
    a=s.index('      if (rows.length) { section.append(...rows);'); b=s.index('\n    }',a)
    s=s[:a]+JS_ROWS+s[b:]
    s=replace_once(s,"    if (selected === 'all' && !shown && !loading && !error) byId('status').textContent = missing ? 'No articles to show. Some feeds were unavailable.' : 'No articles selected.';", "    if (selected === 'all' && !shown && !loading && !error) byId('status').textContent = missing ? 'Some feeds were unavailable.' : '';\n    feedStatus(root);")
    return s


def main():
    parser=argparse.ArgumentParser(description='Apply SIGNAL feed status and New indicators.')
    parser.add_argument('repo',nargs='?',type=Path,default=Path('.'))
    opts=parser.parse_args(); root=opts.repo
    try:
        gen,app,page=[root/n for n in ('scripts/generate.py','app.js','index.html')]
        old={p:p.read_text(encoding='utf-8') for p in (gen,app,page)}
        html=old[page]
        if 'app.js?v=feedstatus4' not in html:
            import re
            html,n=re.subn(r'(?<=src=")app\.js(?:\?[^"\s]*)?(?=")','app.js?v=feedstatus4',html)
            if n!=1: raise ValueError('The compact index.html script tag did not match. No files changed.')
        updates={gen:update_generator(old[gen]),app:update_app(old[app]),page:html}
        for path,value in updates.items():
            if value!=old[path]: path.write_text(value,encoding='utf-8')
    except (OSError,ValueError,SyntaxError) as exc:
        parser.exit(1,str(exc)+'\n')
    print('Updated scripts/generate.py, app.js and index.html. Commit those files only.')

if __name__=='__main__':main()
