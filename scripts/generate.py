import argparse
import ast
from pathlib import Path

RULES='\nBLOCK = r\'\\b(sponsored|advertorial|paid partnership|buying guide|gift guide|affiliate links?|giveaway|photo gallery|livestream|countdown)\\b\'\nCHANGE = r\'\\b(delays?|delayed|postpon\\w*|adds?|introduc\\w*|expand\\w*|updates?|updated|restor\\w*|patch\\w*|mitigat\\w*|deliver\\w*|revis\\w*|signed|signs|launch\\w*|observ\\w*|test\\w*|measur\\w*|deploy\\w*|available|results?|disclos\\w*|releas\\w*|returns?|returned|recover\\w*)\\b\'\nTOPICS = {\n \'space\': r\'\\b(mission|spacecraft|satellites?|moon|mars|telescope\\w*|observator\\w*|orbit\\w*|astronom\\w*|rocket\\w*|launch|asteroid\\w*|galax\\w*)\\b\',\n \'technology\': r\'\\b(software|hardware|cloud|network\\w*|storage|chips?|linux|windows|macos|browsers?|platforms?|servers?|data cent\\w*)\\b\',\n \'ai\': r\'\\b(models?|agents?|inference|benchmark\\w*|weights|tools?|training|deployment|regulation)\\b\',\n \'cybersecurity\': r\'\\b(breach\\w*|ransomware|incident\\w*|cyberattack\\w*|vulnerabilit\\w*|outage\\w*|CVE-\\d{4}-\\d+)\\b\',\n \'world\': r\'\\b(agreement\\w*|aid|economic\\w*|trade|diplomac\\w*|sanction\\w*|treat\\w*|government\\w*|inflation|energy|international|humanitarian)\\b\',\n}\nVAGUE = r"\\b(what happened next|you won.t believe|the real reason|this changes everything|here.s why)\\b"\nMATERIAL = (r\'\\b(affected versions?|affected products?|newly affected|additional victims|scope expanded)\\b\',\n            r\'\\b(workaround\\w*|mitigation\\w*|fixed versions?|software fix|patched)\\b\',\n            r\'\\b(restored|revised|confirmed scope|reopened)\\b\')\n\n\ndef reject(item):\n    title, excerpt = item[\'title\'], item[\'excerpt\']\n    return bool(has(BLOCK,title) or PROMO.search(title) or ROUTINE.search(title)\n                or has(TECH_LOW_VALUE,title) or has(TECH_SPECULATION,title)\n                or ((HYPE.search(title) or has(VAGUE,title))\n                    and not (len(excerpt.strip())>=55 and has(CHANGE,excerpt))))\n\n\ndef broader_priority(category,item):\n    title, excerpt = item[\'title\'], item[\'excerpt\']\n    lead=title+\' \'+excerpt[:800]\n    if reject(item) or len(excerpt.strip())<30 or has(COMMENTARY,title): return 0,\'\'\n    if publisher_domain(item[\'url\']) not in FOCUS[category]: return 0,\'\'\n    if item[\'kind\'] not in (\'Publisher reporting\',\'Practitioner blog\',\'Agency publication\'): return 0,\'\'\n    if category in TECH_FAMILY and tech_section(item)!=category: return 0,\'\'\n    if category==\'world\' and has(CONFLICT,lead): return 0,\'\'\n    if category==\'ai\' and not has(TECH_AI,lead): return 0,\'\'\n    if has(TOPICS[category],title if category==\'space\' else lead) and has(CHANGE,lead):\n        return 5,\'Relevant reporting with a concrete development\'\n    return 0,\'\'\n\n\ndef headline_words(title):\n    return set(re.findall(r\'[\\w-]{4,}\',title.casefold()))-{\'about\',\'after\',\'against\',\'company\',\'confirms\',\'from\',\'more\',\'over\',\'reports\',\'says\',\'that\',\'their\',\'this\',\'with\'}\n\n\ndef materially_new(candidate, previous):\n    new=candidate[\'title\']+\' \'+candidate[\'excerpt\']\n    old=previous[\'title\']+\' \'+previous[\'excerpt\']\n    return any(has(pattern,new) and not has(pattern,old) for pattern in MATERIAL)\n\n\ndef tiered_news(category,entries,used,now,start,remember):\n    out=[]; counts={}\n    for label,pool in ((\'fresh\',[i for i in entries if start<=i[\'published\']<=now]),\n                       (\'earlier\',[i for i in entries if i[\'published\']<start])):\n        for ranker in (priority,broader_priority):\n            eligible=[i for i in pool if not reject(i)]\n            for item in select(category,eligible,used,ranker=ranker):\n                if counts.get(item[\'org\'],0)>=3: continue\n                words=headline_words(item[\'title\'])\n                similar=[old for old in out if len(words & headline_words(old[\'title\']))>=3\n                         and len(words & headline_words(old[\'title\']))/len(words | headline_words(old[\'title\']))>=0.65]\n                if len(similar)>1 or (similar and not materially_new(item,similar[0])): continue\n                remember(item[\'url\'],item[\'title\'],item.get(\'doi\',\'\'))\n                counts[item[\'org\']]=counts.get(item[\'org\'],0)+1\n                out.append(dict(item,coverage=label))\n                if len(out)==5: return out\n    return out\n\n\n'


def patch(source):
    if 'def tiered_news(' in source: return source
    anchors=('def browse_priority(', 'def select(category,items,excluded=None,ranker=priority):', '        fresh=[i for i in entries', '        status=', "        if older or saved or any(x['coverage']=='earlier' for x in extra):", "len(extra),'additional;',")
    if any(marker not in source for marker in anchors):
        raise ValueError('Expected the SIGNAL feed-repair generator. No file was changed.')
    a=source.index(anchors[0]); b=source.index(anchors[1],a)
    source=source[:a]+RULES+source[b:]
    a=source.index(anchors[2]); b=source.index(anchors[3],a)
    block="""        chosen=tiered_news(c,entries,used,now,start,remember)
        developments=[dict(development(i),published_at=i['published'].isoformat(),coverage=i['coverage']) for i in chosen]
        saved=carry_forward(c,max(0,5-len(developments)))
        developments+=saved
        selected=[i for i in chosen if i['coverage']=='fresh']
        older=[i for i in chosen if i['coverage']=='earlier']
"""
    source=source[:a]+block+source[b:]
    source=source.replace(anchors[4],'        if older or saved:',1).replace(anchors[5],'',1).replace("len(selected),'priority fresh;'","len(selected),'fresh;'")
    source=source.replace("        return 'cybersecurity'\n    if publisher_domain", "        return 'cybersecurity'\n    if has(r'\\b(ransomware|cyberattack|security incident|data breach|vulnerabilit\\w*)\\b',lead) and has(r'\\b(restor\\w*|recover\\w*|patch\\w*|mitigat\\w*|workaround\\w*)\\b',title):\n        return 'cybersecurity'\n    if publisher_domain",1)
    ast.parse(source)
    return source


def main():
    parser=argparse.ArgumentParser(description='Apply SIGNAL article filters locally.')
    parser.add_argument('generator',nargs='?',type=Path,default=Path('scripts/generate.py'))
    path=parser.parse_args().generator
    try:
        old=path.read_text(encoding='utf-8')
        updated=patch(old)
        if old==updated: print('Filters already applied.'); return
        temp=path.with_name(path.name+'.signal-tmp')
        temp.write_text(updated,encoding='utf-8')
        temp.replace(path)
    except (OSError,ValueError,SyntaxError) as exc:
        parser.exit(1,str(exc)+'\n')
    print(f'Updated {path}. Review and commit only the generator.')

if __name__=='__main__':main()
