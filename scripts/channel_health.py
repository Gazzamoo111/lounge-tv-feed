"""Local only. python audit.py live_all.json live_categories.json guide.xml.gz out
Accepts Xtream JSON exports and plain or compressed XMLTV. No stream URLs are exported."""
import sys, re, json, csv, gzip, collections, unicodedata, itertools, datetime as dt
from pathlib import Path
import xml.etree.ElementTree as ET
from functools import lru_cache
def clean(t):
 return ' '.join(unicodedata.normalize('NFKC',str(t)).upper().split())
def labels(t,market=''):
 t=clean(t)
 prefix,sep,n=t.partition('|')
 if not sep:prefix,n='',t
 region={'USA':'US','GB':'UK','AUS':'AU'}.get(prefix,prefix)
 if not prefix:region=market
 if prefix.startswith('UK-'):region='UK'
 if prefix.startswith('US-'):region='US'
 if n.startswith('AU:'):region,n='AU',n[3:]
 n=re.sub(r'\b(?:FHD|HEVC|H265|RAW|HD|UHD|SD|1080P|720P|4K|BACKUP)\b',' ',n)
 n=' '.join(n.split())
 m=re.fullmatch(r'SKY SPORTS? (?:NZ )?([1-9])',n)
 if region=='NZ' and n=='SKY SPORTS NZ PL':return 'NZ','SKY SPORT 8',''
 if region=='NZ' and re.fullmatch('SKY SPORTS? (?:NZ )?POP ?UP 1',n):return 'NZ','SKY SPORT POP UP 1',''
 if m and (region=='NZ' or (' NZ ' in n and not region)):
  return 'NZ','SKY SPORT '+m[1],''
 edition=' '.join(re.findall(r'\b(?:EAST|WEST|NATIONAL|SYDNEY|MELBOURNE|PERTH|BRISBANE|ADELAIDE|NSW|VIC|QLD|WA|LONDON|SCOTLAND|WALES|IRELAND|ENGLAND|PACIFIC|EASTERN|CENTRAL)\b',n))
 base=n
 if edition:
  for e in edition.split():base=re.sub(r'\b'+e+r'\b','',base)
 return region,' '.join(re.sub('[()]','',base).split()),edition
@lru_cache(None)
def timecode(x):
 try:return int(dt.datetime.strptime(x,'%Y%m%d%H%M%S %z').timestamp())
 except ValueError:return None
def events(path):
 z=collections.defaultdict(set)
 with (gzip.open if str(path).endswith('.gz') else open)(path,'rb') as f:
  for _,e in ET.iterparse(f):
   if e.tag!='programme':continue
   a,b=[timecode(e.get(k,'')) for k in ('start','stop')]
   title=clean(e.findtext('title',''))
   if a and b and b>a and title and title not in ('TBA','TBD','NO INFORMATION','NO PROGRAMME INFORMATION','NO DATA','NO INFO'):
    z[e.get('channel')].add((a,b,title))
   e.clear()
 return z
def safe(t):
 t=re.sub(r'https?://\S+','[link]',str(t),flags=re.I)
 return "'"+t if t.strip().startswith(('=','+','@','-')) else t
def run(rows,groups,z,out):
 out.mkdir(exist_ok=True,parents=True)
 cats={str(g['category_id']):g['category_name'] for g in groups}
 pool=collections.defaultdict(list);guides=collections.defaultdict(list)
 counts=collections.Counter();samples=[]
 for r in rows:
  c=str(r['category_id']);name=clean(r['name']);g=cats[c]
  if re.search(r'PPV|LIVE EVENTS',clean(g)):counts['protected_events']+=1;continue
  if name.startswith('###'):counts['section_markers']+=1;continue
  counts['scanned_non_event']+=1
  market=next((m for k,m in [('NEW ZEALAND','NZ'),('AUSTRALIA','AU'),('UK ','UK'),('US ','US')] if k in clean(g)),'')
  region,n,edition=labels(name,market)
  if n:pool[(region,n)].append((r,edition))
  if r.get('epg_channel_id'):guides[r['epg_channel_id']].append((r,edition))
 def sched(r):return z.get(r.get('epg_channel_id'),set())
 def add(key,kind,items):
  counts[kind+'_groups']+=1;counts[kind+'_rows']+=len(items)
  for r,ed in items:
   s=sched(r)
   samples.append([kind,key,cats[str(r['category_id'])],r['name'],ed or 'unspecified',len(s),len({t for a,b,t in s})])
 regions=collections.Counter()
 for (reg,n),items in pool.items():
  if len(items)<2:continue
  sky=reg=='NZ' and re.fullmatch('SKY SPORT [1-9]',n)
  if sky:kind='NZ sport'
  elif n=='SKY SPORT POP UP 1' and reg=='NZ':kind='Pop-up'
  elif len({ed for r,ed in items})>1:kind='Regional'
  else:kind='Same name'
  if kind=='Regional':
   for (a,ed),(b,other) in itertools.combinations(items,2):
    if ed==other:continue
    left,right=sched(a),sched(b)
    if not left or not right:verdict='missing guide'
    elif a.get('epg_channel_id')==b.get('epg_channel_id'):verdict='same metadata only'
    elif left==right and len(left)>=8:verdict='same listings'
    else:verdict='different or partial listings'
    regions[(str(a['category_id']),verdict)]+=1
  add(reg+' '+n,kind,items)
  if sky:print(n, [len(sched(r)) for r,ed in items], 'common times',len(set.intersection(*({(a,b) for a,b,t in sched(r)} for r,ed in items))))
 print('REGIONAL_CHECK',dict(regions))
 for i,items in enumerate(guides.values()):
  if len(items)>1:add('Guide '+str(i),'Shared guide',items)
 with (out/'review.csv').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(['Review only','Family','Section','Source label','Edition','XMLTV rows in file','Distinct titles'])
  w.writerows([safe(x) for x in row] for row in samples)
 stats=dict(total=len(rows),**counts);print(stats)
 (out/'counts.json').write_text(json.dumps(stats,indent=2))
def stat(events,now):
 end=now;duration=0
 for start,stop,_ in sorted(events):
  left=max(end,start);right=min(stop,now+172800)
  if right>left:duration+=right-left;end=right
 return [int(any(a<=now<b for a,b,_ in events)),int(any(now<a<=now+43200 for a,b,_ in events)),round(duration/3600,2)]
def main():
 import importlib,tempfile,os,shutil
 cleanup=importlib.import_module('catalogue-cleanup')
 sync=cleanup.sync
 client=cleanup.client()
 ref=sync.active(client,sync.PROD)[0];rel=ref['release'];epg=ref.get('epg_release',rel)
 assets=sync.catalogue(client,sync.PROD,rel)
 sync.run_builder(assets,baselineOnly=True)
 sync.guide_contract(client,sync.PROD,assets)
 rows=json.loads(assets[sync.LIVE]);groups=json.loads(assets[sync.CATEGORIES])
 now=int(dt.datetime.now(dt.timezone.utc).timestamp())
 print('CHECK_BASE',rel,epg,len(rows),len(groups),len(assets[sync.LIVE]),flush=True)
 with tempfile.TemporaryDirectory() as temp:
  p=Path(temp)/'guide.xml.gz'
  p.write_bytes(sync.get(client,sync.PROD,'releases/'+epg+'/epg/guide.xml.gz')[0])
  z=events(p)
  run(rows,groups,z,Path(temp))
  print('CHECK_COUNTS',(Path(temp)/'counts.json').read_text().replace('\n',''))
  report=collections.defaultdict(set)
  for row in list(csv.reader(open(Path(temp)/'review.csv',encoding='utf-8-sig')))[1:]:
   report[row[2]+' '+row[0]].add(row[1])
  print('CHECK_FAMILIES',json.dumps({k:len(v) for k,v in report.items()}))
 bycat=collections.defaultdict(list);sky=[]
 for r in rows:
  cat=str(r['category_id']);gid=r.get('epg_channel_id')
  metrics=stat(z.get(gid,()),now)
  bycat[cat].append(metrics)
  if cat=='1':
   name=clean(r['name'])
   tag=re.sub('[^A-Z0-9]','',name)[:26]
   print('CHECK_NZ',tag,metrics,flush=True)
   if 'SKY' in name and 'SPORT' in name and 'POP' not in name:sky.append((tag,r))
 print('CHECK_GROUPS',json.dumps({k:[len(v),sum(x[0] for x in v),sum(x[2]==48 for x in v),round(sum(x[2] for x in v)*100/(48*len(v)),1)] for k,v in bycat.items()}),flush=True)
 pairs=collections.defaultdict(list)
 for r in rows:
  if str(r['category_id'])=='4':pairs[labels(r['name'],'UK')].append(r)
 for key,items in pairs.items():
  if len(items)>1:print('UK_PAIR',key[1][:50],[(bool(x.get('epg_channel_id')),stat(z.get(x.get('epg_channel_id'),()),now)[2]) for x in items])
 try:
  from urllib.request import urlopen
  with urlopen('https://nzxmltv.com/sky/guide-static.xml.gz',timeout=20) as rsp:
   raw=rsp.read(40000000)
  with tempfile.TemporaryDirectory() as td:
   tmp=Path(td)/'ref.xml.gz';tmp.write_bytes(raw)
   ref=events(tmp)
   def norm(v):return re.sub('[^A-Z0-9]','',clean(v))
   names=collections.defaultdict(set)
   with gzip.open(tmp) as f:
    for _,el in ET.iterparse(f):
     if el.tag=='programme':break
     if el.tag=='channel':
      for n in el.findall('display-name'):names[norm(n.text or '')].add(el.get('id'))
   for tag,row in sky:
    target=tag.removesuffix('NZ')
    matches=names[target]|names[target.replace('8PREMIERLEAGUE','8')]|names[target.replace('8PREMIERLEAGUE','PREMIERLEAGUE')]
    own=z.get(row.get('epg_channel_id'),())
    ext=ref.get(next(iter(matches)),()) if len(matches)==1 else ()
    def window(entries):return {(a,b):norm(t) for a,b,t in entries if b>now and a<now+86400}
    a,b=window(own),window(ext)
    both=set(a)&set(b)
    print('NZ_REFERENCE',tag,len(a),len(b),len(both),sum(a[i]==b[i] for i in both),flush=True)
 except Exception as err:print('REFERENCE_UNAVAILABLE',type(err).__name__,getattr(err,'code',0))
 held=json.loads(assets[cleanup.MARKER]).get('standby',[])
 live={r['stream_id']:str(r['category_id']) for r in rows}
 assert all(t.get('automatic') is False and t['row']['stream_id'] not in live and live.get(t['primary'])==str(t['row']['category_id']) for t in held)
 print('STANDBY_SAME_SECTION',len(held),'automatic',sum(t['automatic'] for t in held))
 assert sync.active(client,sync.PROD)[0]['release']==rel
 if '--probe' in sys.argv  :
  if not shutil.which('ffmpeg'):raise ValueError('Missing decoder')
  origin=os.environ['BEST_SYNC_ORIGIN']
  if not (origin.startswith('https://') or (origin.startswith('http://') and os.environ.get('BEST_SYNC_ALLOW_HTTP')=='true')):raise ValueError('Probe origin not configured')
  import subprocess,time
  failures=[]
  for tag,r in sky:
   try:status=cleanup.video_probe(r)
   except Exception:status='unavailable'
   print('CHECK_VIDEO',tag,status,flush=True)
   if status!='decoded':failures.append(tag)
   if len(failures)>=2:break
  def sustained(row):
   u,p=[cleanup.quote(os.environ['BEST_SYNC_'+k],safe='') for k in ('USERNAME','PASSWORD')]
   url=origin.rstrip('/')+'/'+u+'/'+p+'/'+str(int(row['stream_id']))
   with cleanup.urlopen(cleanup.Request(url,headers={'User-Agent':'VLC/3.0.21'}),timeout=10) as response:
    start=time.monotonic();checkpoints=[];total=0
    for mark in (0,35,65):
     while time.monotonic()-start<mark:
      block=response.read(65536)
      if not block or total>150000000:return checkpoints
      total+=len(block)
     data=response.read(1800000)
     result=subprocess.run(['ffmpeg','-v','error','-i','pipe:0','-map','0:v:0','-frames:v','1','-f','framehash','-'],input=data,capture_output=True,timeout=10)
     checkpoints.append((round(time.monotonic()-start),bool(re.search(rb'^0,',result.stdout,re.M))))
    return checkpoints
  if failures:raise ValueError('Provider decode failed')
  for tag,r in sky:
   if tag=='SKYSPORT1NZ':
    try:windows=sustained(r)
    except Exception as error:raise ValueError('Sustained playback unavailable') from None
    print('DECODE_WINDOW',tag,windows,flush=True)
    if len(windows)!=3 or not all(x[1] for x in windows):raise ValueError('Interrupted video')
 if len(sky)!=10 or len(bycat['25'])<6758 or list(bycat)[:3]!=['1','2','13']:raise ValueError('Live inventory regression')
 if any(not x[0] or not x[1] for x in [stat(z.get(r.get('epg_channel_id'),()),now) for tag,r in sky]):raise ValueError('NZ live guide regression')
if __name__=='__main__':main()
