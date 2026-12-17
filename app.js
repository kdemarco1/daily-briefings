(() => {
  'use strict';
  const labels = {space:['01 / SCIENCE & EXPLORATION','Space Intelligence'],technology:['02 / AI, POLICY & SECURITY','Technology Intelligence'],world:['03 / GEOPOLITICS & ECONOMY','World Events Intelligence']};
  let data = null, selected = 'space';
  const el = id => document.getElementById(id);
  const node = (tag, cls, text) => { const x=document.createElement(tag); if(cls)x.className=cls; if(text!==undefined)x.textContent=String(text); return x; };
  const addText = (parent, tag, cls, text) => parent.appendChild(node(tag,cls,text));
  const validUrl = url => {try {const u=new URL(url);return ['https:','http:'].includes(u.protocol)}catch{return false}};
  const link = (url, text) => {const a=node('a','',text);a.href=url;a.target='_blank';a.rel='noopener noreferrer';return a;};
const format = x => {
  if (!x) return 'Unavailable';
  const d = new Date(x);
  return Number.isNaN(d.getTime())
    ? 'Unavailable'
    : d.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
};
  function clear(ids){ids.forEach(id=>el(id).replaceChildren());}
  function render(){
    document.querySelectorAll('.tab').forEach(b=>{const active=b.dataset.category===selected;b.classList.toggle('active',active);b.setAttribute('aria-pressed',String(active));});
    el('categoryLabel').textContent=labels[selected][0];el('briefTitle').textContent=labels[selected][1];
    clear(['summary','developments','monitoring','research']);
    const b=data?.briefings?.[selected];
    el('briefStatus').textContent=b?.status==='published'?'PUBLISHED':b?.status==='no_new_feed_items'?'NO NEW FEED ITEMS':'UNAVAILABLE';
    el('notice').textContent=b?.editorial_note || (!b?'No briefing data yet. Configure the workflow and run it to publish the first briefing.':'');
    if(!b){['summarySection','developmentsSection','monitoringSection','researchSection'].forEach(id=>el(id).hidden=true);return;}
    const groups=[['summarySection',b.summary],['developmentsSection',b.developments],['monitoringSection',b.monitoring],['researchSection',b.research]];
    groups.forEach(([id,items])=>el(id).hidden=!Array.isArray(items)||items.length===0);
    (b.summary||[]).forEach(s=>addText(el('summary'),'li','',s));
    (b.developments||[]).forEach((d,i)=>{
      const c=node('article','card'),top=node('div','cardtop');addText(top,'span','index',`DEVELOPMENT ${String(i+1).padStart(2,'0')}`);addText(top,'span','confidence '+String(d.confidence||'').toLowerCase(),d.confidence||'Unrated');c.append(top,node('h4','',d.headline));
      [['What Happened',d.what_happened],['Why It Matters',d.why_it_matters]].forEach(([label,value])=>{const p=node('p');p.append(node('strong','',label+': '),document.createTextNode(value||''));c.append(p);});
      if(d.key_details?.length){addText(c,'strong','','Key Details');const ul=node('ul','details');d.key_details.forEach(v=>addText(ul,'li','',v));c.append(ul);}
      const src=node('div','sources');(d.sources||[]).filter(validUrl).forEach((u,j)=>src.append(link(u,`↗ Source ${j+1}: ${new URL(u).hostname}`)));c.append(src);el('developments').append(c);
    });
    (b.monitoring||[]).forEach(m=>{const c=node('article','monitor');addText(c,'h4','',m.topic);[['Known',m.known],['Uncertain',m.uncertain],['Next signal',m.next_signal]].forEach(([k,v])=>{const p=node('p');p.append(node('strong','',k+': '),document.createTextNode(v));c.append(p);});el('monitoring').append(c);});
    (b.research||[]).forEach(r=>{const c=node('article','researchitem');if(validUrl(r.url))c.append(link(r.url,`↗ ${r.title}`));else addText(c,'strong','',r.title);addText(c,'p','',`${r.organization} · ${r.date} · ${r.relevance}`);el('research').append(c);});
  }
  async function load(){el('status').textContent='Loading briefing data';try{const response=await fetch('data/latest.json?ts='+Date.now(),{cache:'no-store'});if(!response.ok)throw Error('HTTP '+response.status);data=await response.json();el('date').textContent='Updated '+format(data.generated_at);el('window').textContent=`Reporting window: ${format(data.window_start)} to ${format(data.window_end)}`;el('status').textContent='Briefing data loaded';}catch(e){data=null;el('status').textContent='Briefing data unavailable';el('date').textContent='Awaiting first publication';el('window').textContent='Previous 24 hours';}render();}
  document.querySelectorAll('.tab').forEach(b=>b.addEventListener('click',()=>{selected=b.dataset.category;render();}));el('refresh').addEventListener('click',load);load();
})();
