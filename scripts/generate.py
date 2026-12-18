"""Run from the SIGNAL repo: py signal-local.py. Python 3.10+, standard library only."""
import argparse
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

BUTTON_JS = """
  const fetchLatest = node('button', 'Fetch latest');
  fetchLatest.type = 'button';
  byId('refresh').after(fetchLatest);
  fetchLatest.addEventListener('click', async () => {
    if (loading || fetchLatest.disabled) return;
    fetchLatest.disabled = true;
    byId('refresh').disabled = true;
    byId('status').textContent = 'Checking feeds…';
    try {
      const res = await fetch('/api/fetch-latest', {
        method: 'POST', headers: {'X-Signal-Refresh': '1'}, cache: 'no-store'
      });
      if (!res.ok) throw new Error('Check failed: ' + res.status);
      const result = await res.json();
      data = result.snapshot;
      error = result.message || '';
      render();
    } catch {
      error = 'Could not reach the local service. Keeping the current articles.';
      render();
    } finally {
      fetchLatest.disabled = false;
      byId('refresh').disabled = false;
    }
  });
"""
INSERT_AT = "  byId('refresh').addEventListener('click', load); load();"


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def read_snapshot(path):
    data=json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data,dict) or not isinstance(data.get('briefings'),dict):
        raise ValueError('Invalid SIGNAL snapshot')
    return data


def canonical(url):
    if not isinstance(url,str): return ''
    try: p=urlsplit(url)
    except ValueError: return ''
    if p.scheme not in ('http','https') or not p.hostname or p.username or p.password: return ''
    query=sorted((k,v) for k,v in parse_qsl(p.query,keep_blank_values=True)
                 if not k.lower().startswith('utm_') and k.lower() not in ('fbclid','gclid'))
    host=p.hostname.lower().removeprefix('www.')
    return urlunsplit(('https',host,p.path.rstrip('/'),urlencode(query),''))


def ids(story):
    links=story.get('sources',[])
    if not isinstance(links,list): return set()
    return {key for raw in links if (key:=canonical(raw))}


def combine(old, candidate, checked, error=''):
    previous=old.get('briefings',{})
    incoming=candidate.get('briefings',{}) if candidate else {}
    history={key for raw in old.get('seen_article_urls',[]) if (key:=canonical(raw))}
    for section in previous.values():
        for article in section.get('developments',[]): history.update(ids(article))
    seen=set(history)
    changed=0
    degraded=False
    sections={}
    for key in dict.fromkeys([*previous,*incoming]):
        before=previous.get(key,{})
        after=incoming.get(key,{})
        existing=[dict(x,is_new=False) for x in before.get('developments',[])]
        new=[]
        # Keep all currently visible stories if any feed serving this tab failed.
        partial=bool(after.get('feed_errors') or after.get('status')=='unavailable')
        degraded |= partial
        room=5
        for story in after.get('developments',[]):
            keys=ids(story)
            if len(new)>=room: break
            if not keys or keys & seen or story.get('coverage')=='saved': continue
            seen.update(keys)
            new.append(dict(story,is_new=True))
        changed+=len(new)
        articles=new+existing
        if new: articles=articles[:25 if partial else 5]
        tab={**before,**after,'developments':articles}
        if articles: tab['status']='published'
        sections[key]=tab
    data={**old,'briefings':sections,'generated_at':old.get('generated_at') or checked,'last_checked_at':checked,
          'last_new_story_at':checked if changed else old.get('last_new_story_at'),
          'seen_article_urls':sorted(seen)}
    if error: message='Feed check failed. Kept existing articles.'
    elif changed: message=f'{changed} new article'+('s' if changed!=1 else '')+(' · some feeds unavailable' if degraded else '')
    else: message='No new articles. Kept existing stories.'+(' Some feeds were unavailable.' if degraded else '')
    return data,message


def refresh(root, old):
    try:
        with tempfile.TemporaryDirectory(prefix='signal-fetch-') as temp:
            work=Path(temp)
            (work/'scripts').mkdir(); (work/'data').mkdir()
            shutil.copyfile(root/'scripts/generate.py',work/'scripts/generate.py')
            shutil.copyfile(root/'feeds.json',work/'feeds.json')
            seed=work/'data/latest.json'
            seed.write_text(json.dumps(old),encoding='utf-8')
            proc=subprocess.run([sys.executable,str(work/'scripts/generate.py')],cwd=work,
                                capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=120)
            if proc.returncode:
                print('Generator failed:',proc.stderr[-1000:],file=sys.stderr)
                return combine(old,None,utc_now(),'generator failed')
            checked=read_snapshot(seed)
            if checked.get('generated_at')==old.get('generated_at'):
                return combine(old,None,utc_now(),'no new snapshot')
            return combine(old,checked,utc_now())
    except (OSError,ValueError,subprocess.TimeoutExpired) as exc:
        print('Local fetch failed:',exc,file=sys.stderr)
        return combine(old,None,utc_now(),'generator unavailable')


def launch(root, port, state_path):
    app=(root/'app.js').read_text(encoding='utf-8')
    if app.count(INSERT_AT)!=1 or 'function feedStatus(' not in app:
        raise ValueError('Expected the compact reader with the Feed status / New patch installed.')
    app=app.replace(INSERT_AT,BUTTON_JS+INSERT_AT,1)
    disk=root/'data/latest.json'
    try: snapshot=read_snapshot(state_path)
    except (OSError,ValueError): snapshot=read_snapshot(disk)
    lock=threading.Lock(); completed=0.0; message=''
    host=f'127.0.0.1:{port}'; origin='http://'+host
    allowed={'/':('index.html','text/html'),'/index.html':('index.html','text/html'),'/style.css':('style.css','text/css')}

    class Handler(BaseHTTPRequestHandler):
        def permitted(self): return self.headers.get('Host')==host
        def send_bytes(self,status,body,mime):
            self.send_response(status)
            self.send_header('Content-Type',mime+'; charset=utf-8')
            self.send_header('Content-Length',str(len(body)))
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('Content-Security-Policy',"default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
            self.end_headers()
            try: self.wfile.write(body)
            except (BrokenPipeError,ConnectionResetError): pass
        def send_json(self,status,data): self.send_bytes(status,json.dumps(data).encode(),'application/json')
        def do_GET(self):
            if not self.permitted(): self.send_json(403,{'error':'Local requests only'}); return
            path=urlsplit(self.path).path
            if path=='/data/latest.json': self.send_json(200,snapshot); return
            if path=='/app.js': self.send_bytes(200,app.encode(),'text/javascript'); return
            if path not in allowed: self.send_json(404,{'error':'Not found'}); return
            name,mime=allowed[path]
            try: payload=(root/name).read_bytes()
            except OSError: self.send_json(404,{'error':'File not found'}); return
            self.send_bytes(200,payload,mime)
        def do_POST(self):
            nonlocal snapshot,completed,message
            if (not self.permitted() or self.headers.get('Origin')!=origin
                    or self.headers.get('X-Signal-Refresh')!='1'
                    or self.headers.get('Content-Length','0')!='0' or self.headers.get('Transfer-Encoding')):
                self.send_json(403,{'error':'Same-origin requests only'}); return
            if self.path!='/api/fetch-latest': self.send_json(404,{'error':'Not found'}); return
            if not lock.acquire(blocking=False):
                self.send_json(200,{'snapshot':snapshot,'message':'Another check is already running.'}); return
            try:
                if time.monotonic()-completed>=30:
                    snapshot,message=refresh(root,snapshot)
                    completed=time.monotonic()
                    try:
                        state_path.parent.mkdir(parents=True,exist_ok=True)
                        tmp=state_path.with_suffix('.tmp')
                        tmp.write_text(json.dumps(snapshot),encoding='utf-8'); tmp.replace(state_path)
                    except OSError as exc: print('Could not save the local snapshot:',exc,file=sys.stderr)
                self.send_json(200,{'snapshot':snapshot,'message':message})
            finally: lock.release()
    with ThreadingHTTPServer(('127.0.0.1',port),Handler) as server:
        print(f'SIGNAL local reader: {origin}/ (Ctrl+C to stop)',flush=True)
        try: server.serve_forever()
        except KeyboardInterrupt: pass


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo',type=Path,default=Path('.'))
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--state',type=Path,default=Path.home()/'.signal-local'/'latest.json')
    args=parser.parse_args()
    if not 1024<=args.port<=65535: parser.error('Use a port from 1024 to 65535')
    try: launch(args.repo.resolve(),args.port,args.state.resolve())
    except (OSError,ValueError) as exc: parser.exit(1,f'{exc}\n')

if __name__=='__main__':main()
