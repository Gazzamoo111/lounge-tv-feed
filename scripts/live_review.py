import json,collections,re,hashlib,html,sys,os,io,base64,importlib,time,zipfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import gzip,xml.etree.ElementTree as ET,datetime as dt,functools
def build(raw,categories,guide):
 assert hashlib.sha256(raw).hexdigest()=='dff5f0be41c85034ca0b5473c2ec5f5e54e6702924ed67bdf89e911710919337'
 assert hashlib.sha256(guide).hexdigest()=='7ed0d5ff29422c10c1ccd9ea26ba7dea576ce5944e34551f668814f4fedc63ba'
 a=json.loads(raw)
 cats=json.loads(categories)
 def sid_at(position):return a[position]['stream_id']
 d={c['category_id']:[r for r in a if str(r['category_id'])==c['category_id']] for c in cats}
 @functools.lru_cache(None)
 def stamp(t):return int(dt.datetime.strptime(t,'%Y%m%d%H%M%S %z').timestamp())
 n=stamp('20270101003000 +1300')
 names={};g=collections.defaultdict(list)
 for _,e in ET.iterparse(io.BytesIO(gzip.decompress(guide))):
  if e.tag=='channel':names[e.get('id')]=e.findtext('display-name');e.clear()
  if e.tag=='programme':
   g[e.get('channel')].append((stamp(e.get('start')),stamp(e.get('stop')),e.findtext('title')));e.clear()
 for k,v in g.items():v.sort()
 def now(k):return [t for s,e,t in g.get(k,[]) if s<=n<e]
 def key(r):return r['epg_channel_id']
 idx={r['stream_id']:r for r in a}
 assert len(idx)==len(a)==12529
 def schedule(x):return tuple(t for t in g.get(key(x),[]) if n<=t[0]<n+86400)
 def same(x,y):return schedule(x)==schedule(y) and len(schedule(x))>=6
 assert all(len(set(schedule(idx[i]))&set(schedule(idx[sid_at(434)])))==27 for i in [sid_at(168),sid_at(499),sid_at(500)])
 assert same(idx[sid_at(1023)],idx[sid_at(1024)])
 blocked={sid_at(168),sid_at(499),sid_at(500),sid_at(1024),sid_at(433),sid_at(514),sid_at(515),sid_at(489),sid_at(508),sid_at(442)}
 standby={}
 for x,y in zip(d['2'][10:17],d['2'][36:43]):
  assert same(x,y) and x['name'].split()[2] in y['name'].split()
  standby[y['stream_id']]=x['stream_id']
 assert same(idx[sid_at(514)],idx[sid_at(515)])
 standby[sid_at(515)]=sid_at(514)
 def clean(r):
  s=r['name'].strip()
  if str(r['category_id'])=='25':return r['name']
  s=s.replace('FIANC�','FIANCÉ').replace('GUARDI�N','GUARDIÁN')
  s=re.sub(r'^(?:UK-NOWTV|UK|TV|PRIME|US)\s*\|\s*','',s)
  s=re.sub(r'(?<!\S)(?:HEVC|FHD|HD|SD|ᴴᴰ|ᴿᴬᵂ|[⁰¹²³⁴⁵⁶⁷⁸⁹]+ᶠᵖˢ)(?=\s|$)','',s)
  s=' '.join(s.split()) or r['name']
  s=s.replace('SKY SPORTS MAIN EVENTS','Sky Sports Main Event').replace('SKY SPORTS +','Sky Sports+').replace('ESPN 2 ','ESPN2 ').replace('LEAUGE','LEAGUE').replace('FOTTY','FOOTY')
  for old,new in [('SKY SPORTS','Sky Sports'),('TNT SPORTS','TNT Sports'),('FOX SPORTS','Fox Sports'),('PREMIER LEAGUE','Premier League'),('BBC ONE','BBC One'),('LONDON','London'),('NFL NETWORK','NFL Network'),('CHANNEL','Channel'),('SYDNEY','Sydney'),('MELBOURNE','Melbourne'),('PERTH','Perth'),('NATIONAL','National'),('CRICKET','Cricket'),('GOLF','Golf'),('FOOTBALL','Football'),('NEWS','News')]:
   s=re.sub(r'\b'+old+r'\b',new,s)
  if r['stream_id']==sid_at(71):return 'Te Reo (alternate)'
  if r['stream_id']==sid_at(59):return 'Fox Sports News (alternate)'
  if r['stream_id']==sid_at(490):return 'Sky Sports Premier League (alternate)'
  if r['stream_id']==sid_at(176):return 'TNT Sports 4'
  s=re.sub(r'^SKY SPORT ', 'Sky Sports ',s) if str(r['category_id'])=='4' else s
  if s.startswith(('Sky Sports ','TNT Sports ','Fox Sports ')):
   for u in ('DARTS','MIX','ACTION','TENNiS','ARENA','RACING','MAIN EVENT','PLUS','LEAGUE'):
    s=s.replace(u.upper(),u.title())
   s=s.replace('TNT SPORT ','TNT Sports ')
  return s
 def compact(r):return re.sub('[^a-z0-9+]+','',clean(r).casefold())
 # Hold alternatives only on matching name, nonempty identical guide ID and identical programme sequence.
 for i,b in d.items():
  seen={}
  if i in ['25','1','2']:continue
  for x in b:
   q=(compact(x),key(x))
   if not key(x) or not q[0] or x['stream_id'] in standby:continue
   if q in seen and same(x,seen[q]) and len(set(z[2] for z in schedule(x)))>=3:
    standby[x['stream_id']]=seen[q]['stream_id']
   else:seen[q]=x
 order='1 29 2 30 27 28 31 6 8 4 11 13 3 5 26 14 16 7 15 10 12 17 24 19 20 21 18 22 23 25'.split()
 labels={c['category_id']:c['category_name'] for c in cats}
 labels.update({'29':'🇳🇿 Sky Sport NZ','30':'🇦🇺 Fox Sports AU','31':'🇬🇧 Sky Sports and TNT','4':'🇬🇧 Other UK and Ireland Sport'})
 qc=[dict(category_id=i,category_name=labels[i],parent_id=0) for i in order]
 q={i:[] for i in order}
 picks={'27':[0,1,2,3,11,12,13,14,15,17,19,22,23,26,27,29,30,31],'28':[11,12,13,14,15,0,1,2,7,8,9,10,19,20,22,24,25,26,27,31],'2':[0,2,5,7,8,9,1,3,4,18,19,20,6,21,22,23,24]}
 for i,b in d.items():
  p=picks.get(i,[])
  for j in p+[k for k in range(len(b)) if k not in p]:
   r=b[j];sid=r['stream_id']
   if sid in standby:continue
   dest=i
   if i=='1' and j>=5:dest='29'
   if i=='2' and (10<=j<18 or j in [35,43]):dest='30'
   if sid in [sid_at(64),sid_at(72)]:dest='1'
   if sid==sid_at(71):dest='1'
   if i=='4' and re.search(r'\b(SKY SPORTS?|TNT SPORTS?)\b',r['name'],re.I):dest='31'
   q[dest].append(dict(r,category_id=dest,name=clean(r),epg_channel_id=key(r) if key(r) in names and sid not in blocked else ''))
 first={'31':[sid_at(503),sid_at(431),sid_at(483),sid_at(498),sid_at(501),sid_at(502),sid_at(436),sid_at(434),sid_at(440),sid_at(439),sid_at(510),sid_at(511),sid_at(512),sid_at(441)],'2':[sid_at(16),sid_at(18),sid_at(21),sid_at(23),sid_at(24),sid_at(25)],'29':[r['stream_id'] for r in d['1'][5:14]]+[d['1'][-1]['stream_id']]}
 for i,rank in first.items():
  q[i].sort(key=lambda x:rank.index(x['stream_id']) if x['stream_id'] in rank else 999)
 for i,b in q.items():
  assert b
  counts=collections.Counter(x['name'].casefold() for x in b)
  for r in b:
   if counts[r['name'].casefold()]>1:r['name']=idx[r['stream_id']]['name']
 out=[x for b in q.values() for x in b]
 assert len(out)+len(standby)==len(a)
 assert set(standby.values())<=set(r['stream_id'] for r in out)
 assert {r['stream_id'] for r in out}==idx.keys()-standby.keys()
 assert all(not key(x) or key(x) in names for x in out)
 assert [dict(x,epg_channel_id='') for x in d['25']]==q['25']
 return qc,out,q,labels,standby

def playlist(assets,rows,ordered,labels):
    output={}
    require=sync.require
    header,*blocks=re.split(rb'(?m)(?=^#EXTINF:)',assets[sync.PLAYLIST])
    routes=re.compile(rb'^\{\{BASE\}\}/live/\{\{USER\}\}/\{\{PASS\}\}/(\d+)\.(?:ts|mpd|m3u8)\r?$',re.M)
    entries={int(routes.search(b)[1]):b for b in blocks}
    require(len(entries)==len(blocks)==len(rows),'Ambiguous playlist routes')
    def block(row):
        first,sep,rest=entries[row['stream_id']].partition(b'\n')
        title=row['name'].encode()
        require(b'\n' not in title and b'\r' not in title,'Invalid label')
        group=html.escape(labels[str(row['category_id'])],quote=True).encode()
        attr=html.escape(row['name'],quote=True).encode()
        first,n=re.subn(rb'group-title="[^"]*"',lambda _:b'group-title="'+group+b'"',first)
        require(n==1,'Missing playlist category')
        first=re.sub(rb'tvg-name="[^"]*"',lambda _:b'tvg-name="'+attr+b'"',first)
        gid=html.escape(row['epg_channel_id'],quote=True).encode()
        first=re.sub(rb'tvg-id="[^"]*"',lambda _:b'tvg-id="'+gid+b'"',first)
        # Locate the first delimiter outside quoted XMLTV attributes.
        quoted=False
        for i,ch in enumerate(first):
            if ch==34:quoted=not quoted
            if ch==44 and not quoted:
                require(b'group-title="' in first[:i],'Unexpected attribute order')
                return first[:i+1]+title+(b'\r' if first.endswith(b'\r') else b'')+sep+rest
        raise sync.SyncError('No playlist label delimiter')
    output[sync.PLAYLIST]=header+b''.join(block(x) for x in ordered)

    assert output[sync.PLAYLIST].count(b'#EXTINF:')==len(ordered)
    assert len(routes.findall(output[sync.PLAYLIST]))==len(ordered)
    return output[sync.PLAYLIST]

def prepare(r):
    # Read immutable production inputs only. Use the existing encrypted transfer.
    prefix='releases/vcat-cleanup-36-50768579049-1/'
    raw,menu,template=[sync.get(r,sync.PROD,prefix+k)[0] for k in (sync.LIVE,sync.CATEGORIES,sync.PLAYLIST)]
    guide=sync.get(r,sync.PROD,'releases/vepg-auto-52942623484-1/epg/guide.xml.gz')[0]
    cats,out,groups,labels,held=build(raw,menu,guide)
    assert sync.sha(sync.encode(out))=='84305c4992146cbece1f745bd7025990c67285e4442ccfaf274376add86c06a6'
    m3u=playlist({sync.PLAYLIST:template},json.loads(raw),out,labels)
    data={sync.LIVE:sync.encode(out),sync.CATEGORIES:sync.encode(cats),sync.PLAYLIST:m3u,
          'review/alternates.json':sync.encode(held)}
    for k,b in groups.items():data[f'catalog/by-category/{k}.json']=sync.encode(b)
    tree=ET.fromstring(gzip.decompress(guide))
    ids=collections.defaultdict(set)
    for row in out:
        if row['epg_channel_id']:ids[row['epg_channel_id']].add(row['name'])
    for ch in tree.findall('channel'):
        choices=ids.get(ch.get('id'),set())
        if len(choices)==1:ch.find('display-name').text=next(iter(choices))
    data['epg/guide.xml.gz']=gzip.compress(ET.tostring(tree,encoding='utf-8',xml_declaration=True),mtime=0)
    short=collections.defaultdict(list)
    now=time.time()
    def field(p,k):return base64.b64encode((p.findtext(k) or '').encode()).decode()
    for p in tree.findall('programme'):
        k=p.get('channel')
        if k not in ids or len(short[k])>=60:continue
        en=stamp_utc(p.get('stop'))
        if en.timestamp()<=now:continue
        st=stamp_utc(p.get('start'))
        short[k].append(dict(id=str(len(short[k])+1),epg_id=k,title=field(p,'title'),description=field(p,'desc'),
          start=st.strftime('%Y-%m-%d %H:%M:%S'),end=en.strftime('%Y-%m-%d %H:%M:%S'),
          start_timestamp=int(st.timestamp()),stop_timestamp=int(en.timestamp()),has_archive=0))
    for row in out:
        gid=row['epg_channel_id']
        if gid:data['epg/short/'+str(row['stream_id'])+'.json']=gzip.compress(sync.encode({'epg_listings':short[gid]}),mtime=0)
    assert all(short[k] for k in sync.FREEVIEW.values())
    assert sum(bool(short[k]) for k in ids)>900
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for k,v in data.items():z.writestr(k,v)
    Path('review.bundle').write_bytes(cleanup.bundle_cipher().encrypt(buf.getvalue()))
    print('Validated inputs and compiled',len(out),len(groups),len(held),len(data),flush=True)

@functools.lru_cache(None)
def stamp_utc(s):
    return dt.datetime.strptime(s,'%Y%m%d%H%M%S %z').astimezone(dt.timezone.utc)

def deploy(r):
    qa=sync.QA
    old,tag=sync.active(r,qa)
    assert old['release']=='vcat-sync-45779433008-1' and old['epg_release']=='vqa-freeview-45136607167-1'
    with zipfile.ZipFile(io.BytesIO(cleanup.bundle_cipher().decrypt(Path('review.bundle').read_bytes()))) as z:
        data={k:z.read(k) for k in z.namelist()}
    rows=json.loads(data[sync.LIVE])
    assert len(rows)==12471 and len(json.loads(data[sync.CATEGORIES]))==30
    assert sync.sha(data[sync.LIVE])=='84305c4992146cbece1f745bd7025990c67285e4442ccfaf274376add86c06a6'
    assert len(data)<2000 and sum(map(len,data.values()))<64000000
    release='vqa-live-'+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT']
    root='releases/'+release+'/'
    backup=sync.catalogue(r,qa,old['release'])
    previousGuide=sync.get(r,qa,'releases/'+old['epg_release']+'/epg/guide.xml.gz')[0]
    assert gzip.decompress(previousGuide) and json.loads(backup[sync.LIVE])
    data['review/rollback.json']=sync.encode(dict(pointer=old,hashes={k:sync.sha(v) for k,v in backup.items()},guide=sync.sha(previousGuide)))
    def stage(k):
        opts={'ContentType':'application/json'}
        if k==sync.PLAYLIST:opts['ContentType']='audio/x-mpegurl'
        if k.endswith('.gz'):opts['ContentType']='application/gzip'
        if k.startswith('epg/short/'):opts['ContentEncoding']='gzip'
        r.put_object(Bucket=qa,Key=root+k,Body=data[k],IfNoneMatch='*',**opts)
        assert sync.get(r,qa,root+k)[0]==data[k]
    with ThreadPoolExecutor(max_workers=12) as pool:
        list(pool.map(stage,data))
    print('Private QA readback passed',release,len(data),flush=True)
    def registry():return {x['stream_id'] for x in sync.d1(qa,'SELECT stream_id FROM stream_ids')}
    known=registry()
    missing=[x for x in rows if x['stream_id'] not in known]
    assert len(missing)<=1 and all(x['category_id']=='26' for x in missing)
    if missing:sync.register(qa,missing)
    assert {x['stream_id'] for x in rows}<=registry()
    assert sync.active(r,qa)==(old,tag)
    new=dict(old,release=release,epg_release=release,previous_epg_release=old['epg_release'])
    try:
        sync.put_json(r,qa,sync.POINTER,new,IfMatch=tag)
        assert sync.active(r,qa)[0]==new
        for k in (sync.LIVE,sync.CATEGORIES,sync.PLAYLIST,'epg/guide.xml.gz','review/rollback.json'):
            assert sync.get(r,qa,root+k)[0]==data[k]
        print('QA active, registry and rollback verified',release,flush=True)
    except Exception:
        current,etag=sync.active(r,qa)
        if current==new:
            sync.put_json(r,qa,sync.POINTER,old,IfMatch=etag)
            assert sync.active(r,qa)[0]==old
        raise

if __name__=='__main__':
    try:
        assert __debug__ and os.environ['GITHUB_REF']=='refs/heads/qa/live-review-20270101'
        cleanup=importlib.import_module('catalogue-cleanup')
        sync=cleanup.sync
        {'prepare':prepare,'qa':deploy}[sys.argv[1]](cleanup.client())
    except Exception as exc:
        import traceback
        print(type(exc).__name__,[(t.name,t.lineno) for t in traceback.extract_tb(exc.__traceback__) if t.filename.endswith('live_review.py')])
        sys.exit(1)
