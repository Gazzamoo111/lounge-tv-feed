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

def revise(rows,guide):
    import unicodedata
    assert hashlib.sha256(json.dumps(rows,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()=='84305c4992146cbece1f745bd7025990c67285e4442ccfaf274376add86c06a6'
    groups=collections.defaultdict(list)
    for r in rows:groups[r['category_id']].append(r)
    def sid(r):return r['stream_id']
    def gid(r):return r['epg_channel_id']
    schedules=collections.defaultdict(dict)
    start=stamp_utc('20270101010000 +1300').timestamp()
    for _,p in ET.iterparse(io.BytesIO(gzip.decompress(guide))):
        if p.tag!='programme':continue
        a,b=stamp_utc(p.get('start')).timestamp(),stamp_utc(p.get('stop')).timestamp()
        if start<=a<start+86400:
            title=re.sub(r'\s*\(\d{4}\)$','',p.findtext('title') or '').casefold().split(' - ')[0].strip()
            schedules[p.get('channel')][(a,b)]=title
        p.clear()
    def norm(r):
        s=unicodedata.normalize('NFKD',r['name']).encode('ascii','ignore').decode().upper().strip()
        s=re.sub(r'^(?:TV|PRIME|UK-NOWTV|D\+|US|UK)\s*\|\s*','',s)
        place=re.search(r'\((US|UK|AU|NZ)\)$',s)
        s=re.sub(r'\s*\((US|UK|AU|NZ)\)$','',s)
        s=re.sub(r'\s+(HDTV|FHD|HD|RAW|SD|HEVC)$','',s.strip())
        s=re.sub(r'\bJUNIOR\b','JR',s)
        s=re.sub(r'[^A-Z0-9+]','',s)
        mapping={'DISCOVERYFAMILYCHANNEL':'DISCOVERYFAMILY','DISCOVERYCHANNEL':'DISCOVERY','DISCOVERYCHANNELWEST':'DISCOVERYWEST','SKYCINEMASCIFIHORROR':'SKYCINEMASCIFI','SKYCINEMASELECTFEELGOOD':'SKYCINEMASELECT','FXMOVIECHANNEL':'FXM','NATIONALGEOGRAPHIC':'NATGEO','NATIONALGEO':'NATGEO','SKYSPORTSPL':'SKYSPORTSPREMIERLEAGUE','SKYSPORTSNEWSHQ':'SKYSPORTSNEWS','SKYSPORTS+':'SKYSPORTSPLUS','SYFYHD':'SYFY'}
        s=re.sub('^SKYSPORT(?!S)','SKYSPORTS',s)
        return mapping.get(s,s),place[1] if place else ''
    def alike(x,y):
        a,b=schedules[gid(x)],schedules[gid(y)]
        if gid(x) and gid(x)==gid(y):return True
        shared=a.keys()&b.keys()
        return len(shared)>=4 and len(shared)>=.85*max(len(a),len(b)) and sum(a[k]==b[k] for k in shared)>=.75*len(shared)
    held={};parked={}
    def hold(x,y):
        assert sid(x)!=sid(y)
        held[sid(x)]=sid(y)
    # Positions are protected by the exact QA source digest above.
    for cat,rules in {
       '11':{7:[8,9,163],10:[11],2:[162],165:[12],0:[167],19:[14],25:[18,26],35:[31,32,36],34:[33],38:[37],46:[43,44],50:[49],79:[80],62:[60,61],65:[58,66],76:[69,70],86:[84,87],85:[59],95:[94],108:[107],131:[130],136:[135],112:[111]},
       '13':{0:[1],3:[5],6:[7],48:[13,15],16:[18],24:[27],45:[46],51:[52,58],56:[57]},
       '14':{0:[3],4:[15],6:[7],9:[10,58],11:[14,59],5:[57],16:[122],72:[60],96:[62],48:[49]},
       '31':{0:[24],1:[17,18,28],2:[33],3:[21],4:[22],5:[23],6:[26,35],8:[30],9:[29],14:[20],16:[25],27:[36,38]},
       '5':{6:[5],45:[44],109:[108],113:[112],119:[118],120:[122]},
       '8':{86:[87]},
    }.items():
        for j,alts in rules.items():
            for k in alts:hold(groups[cat][k],groups[cat][j])
    for j in range(34,43):parked[sid(groups['13'][j])]='numbered, unverified'
    for cat,b in groups.items():
        if cat in ('7','25'):continue
        buckets=collections.defaultdict(list)
        for x in b:
            if sid(x) in held or sid(x) in parked:continue
            slots=schedules[gid(x)]
            if slots and set(slots.values())=={'channel no longer available'}:
                parked[sid(x)]='unavailable guide slate'
                continue
            buckets[norm(x)[0]].append(x)
        for family in buckets.values():
            chosen=[]
            for x in sorted(family,key=lambda x:(bool(schedules[gid(x)]),bool(norm(x)[1]),bool(x['stream_icon'])),reverse=True):
                country=norm(x)[1]
                for y in chosen:
                    other=norm(y)[1]
                    if country and other and country!=other:continue
                    same_brand=country==other and cat in ('5','6','15','18','19','20','21','22','23')
                    if alike(x,y) or same_brand or (not country and not other and x['stream_icon'] and x['stream_icon']==y['stream_icon']):
                        hold(x,y)
                        break
                else:chosen.append(x)
    byid={sid(x):x for x in rows}
    def primary(i):
        seen=set()
        while i in held:
            assert i not in seen
            seen.add(i);i=held[i]
        assert i not in parked
        return byid[i]
    for i in list(held):held[i]=sid(primary(i))
    visible={k:[x for x in b if sid(x) not in held and sid(x) not in parked] for k,b in groups.items()}
    def select(cat,indices):
        return [primary(sid(groups[str(cat)][i])) for i in indices]
    def unique(b):return list({sid(x):x for x in b}.values())
    # Lead with recognisable programmes across genres. Preserve specialist placements.
    us=lambda *items:select(27,items)
    uk=lambda *items:select(28,items)
    movie=lambda *items:select(11,items)
    kids=lambda *items:select(13,items)
    doc=lambda *items:select(14,items)
    american=us(0,1,2,3,9)+movie(43,31,58,126,108)+us(5,6,8,15,16,17,10,11,13,14,4)+select(7,[44,85,120])+us(18,19,20,21,22,23,24)+select(6,[77,35,36])+us(26)+movie(25,16,29,41,47,53,60,63,69,71,124,156)+select(26,[4,3])+us(7,25)+select(5,[11,16,66,109,120,124,85,63])+kids(3,6,14,50,45,53)+movie(86)+us(12,29,30,31)+doc(20,48,179,185,76)+us(27,28,32)
    british=uk(0,1,2,3,4,5,6,8,14,28)+movie(5,3,7)+uk(15,12,13,19,32)+kids(59)+uk(16,7,20,21,22,23,9,10,11)+select(31,[7,8,9,14,16])+movie(0,1,2,4,10,109,122)+uk(24,25,26,27)+select(3,[30,32,36,43,10,21,9,18])+kids(9,48,51,16,29,32,54)+uk(18,29,30,31)+doc(30,26,16,84,96,178,163,131)+uk(17,33)
    for cat,items in [('27',american),('28',british)]:
        picked=unique(items+groups[cat])
        assert len(picked)>=60
        visible[cat]=[dict(x,category_id=cat) for x in picked]
    # Surface a mix of affiliates with guide data. Keep every regional feed.
    lead=select(7,[22,44,85,120,158,180])
    visible['7']=unique(lead+sorted(groups['7'],key=lambda r:not schedules[gid(r)]))
    visible['11']=unique(movie(5,3,7,1,19,25,35,46,65,126,108)+visible['11'])
    final=[r for b in visible.values() for r in b]
    assert all(b and len({sid(x) for x in b})==len(b) for b in visible.values())
    assert all(len({x['name'].casefold() for x in visible[c]})==len(visible[c]) for c in ('27','28'))
    uniqueids={sid(x) for x in final}
    assert uniqueids==set(byid)-held.keys()-parked.keys()
    assert all(gid(x)==gid(byid[sid(x)]) for x in final)
    assert visible['25']==groups['25'] and len(visible['7'])==181
    print('QA comparison',len(uniqueids),len(held),len(parked),len(visible['27']),len(visible['28']),flush=True)
    return visible,final,{i:sid(primary(i)) for i in held},parked


def prepare(r):
    # No write or export from production. QA builds from its own immutable assets.
    Path('review.bundle').write_bytes(cleanup.bundle_cipher().encrypt(b'vqa-live-52959616411-1'))

@functools.lru_cache(None)
def stamp_utc(s):
    return dt.datetime.strptime(s,'%Y%m%d%H%M%S %z').astimezone(dt.timezone.utc)

def deploy(r):
    qa=sync.QA
    old,tag=sync.active(r,qa)
    baseline=cleanup.bundle_cipher().decrypt(Path('review.bundle').read_bytes()).decode()
    assert old['release']==old['epg_release']==baseline=='vqa-live-52959616411-1'
    backup=sync.catalogue(r,qa,baseline)
    previousGuide=sync.get(r,qa,'releases/'+baseline+'/epg/guide.xml.gz')[0]
    original=json.loads(backup[sync.LIVE])
    groups,rows,held,parked=revise(original,previousGuide)
    assert len(rows)==12341 and len(held)==201 and len(parked)==13
    cats=json.loads(backup[sync.CATEGORIES])
    labels={c['category_id']:c['category_name'] for c in cats}
    assert list(groups)==list(labels)
    template=playlist(backup,original,rows,labels)
    assert template.count(b'{{USER}}')>=len(rows)
    data={sync.LIVE:sync.encode(rows),sync.CATEGORIES:backup[sync.CATEGORIES],sync.PLAYLIST:template,
          'review/alternates.json':sync.encode(held),'review/parked.json':sync.encode(parked)}
    for k,b in groups.items():data[f'catalog/by-category/{k}.json']=sync.encode(b)
    assert sum(map(len,data.values()))<64000000
    release='vqa-live-'+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT']
    root='releases/'+release+'/'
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
    assert not missing
    assert {x['stream_id'] for x in rows}<=registry()
    assert sync.active(r,qa)==(old,tag)
    new=dict(old,release=release)
    try:
        sync.put_json(r,qa,sync.POINTER,new,IfMatch=tag)
        assert sync.active(r,qa)[0]==new
        for k in (sync.LIVE,sync.CATEGORIES,sync.PLAYLIST,'review/rollback.json'):
            assert sync.get(r,qa,root+k)[0]==data[k]
        assert sync.get(r,qa,'releases/'+baseline+'/epg/guide.xml.gz')[0]==previousGuide
        assert sync.catalogue(r,qa,release)=={k:v for k,v in data.items() if k.startswith('catalog/')}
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
