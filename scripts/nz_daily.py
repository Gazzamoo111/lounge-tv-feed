"""QA only. Publish guide independently after initial catalogue consolidation."""
from qa3 import *
import qa3
from collections import defaultdict
import unicodedata

BASE='vqa-live-53024850769-1'
def prepare(r):
    p,_=sync.active(r,sync.PROD)
    raw=sync.get(r,sync.PROD,'releases/'+p['epg_release']+'/epg/guide.xml.gz')[0]
    assert 1000000<len(raw)<32000000
    Path('review.bundle').write_bytes(cleanup.bundle_cipher().encrypt(raw))

# Approved within-category aliases. Never group on a programme or logo alone.
pairs={
'30':[('Fox Sports News (alternate)','Fox Sports News'),('FOX Cricket','Fox Sports 501')],
'6':[('RED BULL','RED BULL TV HD'),('WAYPOINT','WAYPOINT TV'),('WIRED2FISH','WIRED2FISH TV'),('YES','YES NETWORK'),('TNA','TNA WRESTLING Channel')],
'4':[('LFC','LFC TV'),('PREMIER SPORT 1','PREMIER SPORTS 1'),('PREMIER SPORT 2','PREMIER SPORTS 2'),('PREMIER SPORT LALIGA TV','LALIGATV')],
'11':[('ACTIONMAX EAST','CINEMAX ACTION EAST (US)'),('MOREMAX EAST','CINEMAX MOREMAX (US)'),('PARAMOUNT+ WITH SHOWTIME EAST','SHOWTIME EAST (US)'),('PARAMOUNT+ WITH SHOWTIME WEST','SHOWTIME WEST (US)')],
'14':[('EARTHX','EARTHX TV (UK)'),('FYI','FYI (US)'),('WE TV','WE TV (US)'),('OXYGEN TRUE CRIME','OXYGEN (US)'),('D+| ID','INVESTIGATION DISCOVERY (UK)'),('HISTORY 2 (UK)','SKY HISTORY 2 (UK)')],
'3':[('W! - WATCH','W')],
'16':[('VH1','VH1 (US)')],
'15':[('CRIME 360','A&E CRIME 360'),('THE THREE STOOGES +','THREE STOOGES')],
'23':[('THE FAIRLY ODDPARENTS','FAIRLY ODDPARENTS')]}
def consolidate_more(v):
    held={}
    for k,b in v.items():
        index={x['name']:x for x in b}
        byname={}
        for a,c in pairs.get(k,[]):
            if a in index and c in index:byname[a]=index[c]
        primary={}
        keep=[]
        for x in b:
            name=x['name']
            key=' '.join(unicodedata.normalize('NFKC',name).casefold().split())
            if k=='25':key=re.sub(r' (?:fhd|hd|sd)$','',key)
            winner=byname.get(name) or primary.get(key)
            if winner:
                held[str(x['stream_id'])]=winner['stream_id']
                continue
            primary[key]=x
            keep.append(x)
        assert keep and len(keep)>=len(b)*.70
        v[k]=keep
    assert len(held)<150
    return held

def playlist(assets,rows,ordered,labels):
    output={}
    require=sync.require
    header,*blocks=re.split(rb'(?m)(?=^#EXTINF:)',assets[sync.PLAYLIST])
    routes=re.compile(rb'^\{\{BASE\}\}/live/\{\{USER\}\}/\{\{PASS\}\}/(\d+)\.(?:ts|mpd|m3u8)\r?$',re.M)
    entries={int(routes.search(b)[1]):b for b in blocks}
    require(len(blocks)==len(rows) and set(entries)=={r['stream_id'] for r in rows},'Ambiguous playlist routes')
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
        if row['stream_icon'].startswith('https://') and row['category_id'] in ('1','29'):
            logo=html.escape(row['stream_icon'],quote=True).encode()
            first,n=re.subn(rb'tvg-logo="[^"]*"',lambda _:b'tvg-logo="'+logo+b'"',first)
            if not n:first=first.replace(b'group-title=',b'tvg-logo="'+logo+b'" group-title=',1)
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

def expire_cache(r):
    # Only this job's disposable guide cache, never catalogue releases or rollback pointers.
    qa=sync.QA
    active,etag=sync.active(r,qa)
    candidates=defaultdict(list)
    cutoff=time.time()-3*86400
    for obj in sync.objects(r,qa,'releases/vqa-refresh-'):
        m=re.fullmatch(r'releases/(vqa-refresh-\d+-\d+)/(?:epg/(?:guide\.xml\.gz|short/\d+\.json)|review/rollback\.json)',obj['Key'])
        if m and m[1] not in active.values():candidates[m[1]].append(obj)
    for group in candidates.values():
        if max(x['LastModified'].timestamp() for x in group)>=cutoff:continue
        for i in range(0,len(group),500):
            if sync.active(r,qa)!=(active,etag):return
            result=r.delete_objects(Bucket=qa,Delete={'Objects':[{'Key':x['Key']} for x in group[i:i+500]],'Quiet':True})
            assert not result.get('Errors')

def publish(r):
    qa=sync.QA
    old,tag=sync.active(r,qa)
    baseline=old['epg_release']
    initial=old['release']==BASE
    assert initial or re.fullmatch(r'vqa-curated-\d+-\d+',old['release'])
    backup=sync.catalogue(r,qa,old['release'])
    previousGuide=sync.get(r,qa,'releases/'+baseline+'/epg/guide.xml.gz')[0]
    original=json.loads(backup[sync.LIVE])
    v=defaultdict(list)
    for x in original:v[x['category_id']].append(x.copy())
    held=consolidate_more(v)
    assert not consolidate_more(v)
    assert len(held)==(52 if initial else 0)
    rows=sum(v.values(),[])
    assert (len(rows),len(v["1"])) in ((12264,18),(12253,7)) and all(x['stream_id'] for x in rows)
    assert [len(v[k]) for k in ('1','29','27','28','8')]==[len(v["1"]),11,78,73,108]
    data={}
    if initial:
        labels={x['category_id']:x['category_name'] for x in json.loads(backup[sync.CATEGORIES])}
        assert list(labels)==list(v)
        template=playlist(backup,original,rows,labels)
        data.update({sync.LIVE:sync.encode(rows),sync.PLAYLIST:template,sync.CATEGORIES:backup[sync.CATEGORIES]})
        for k,b in v.items():data['catalog/by-category/'+k+'.json']=sync.encode(b)
        for name in ['alternates','parked']:
            key='review/'+name+'.json'
            prior=json.loads(sync.get(r,qa,'releases/'+BASE+'/'+key)[0])
            if name=='alternates':prior.update(held)
            data[key]=sync.encode(prior)
    if not initial:expire_cache(r)
    print('CHECKQA rows, hidden',len(rows),len(held),flush=True)
    guide=cleanup.bundle_cipher().decrypt(Path('review.bundle').read_bytes())
    working={k:[x.copy() for x in b] for k,b in v.items()}
    for x in working['2']:
        if x['name'].endswith(('(NSW)','(VIC)')):x['name']='9NOW '+x['name']
    additions=[x for x in working['1'] if x['epg_channel_id'].startswith('ltv.nz.')]
    assert len(additions)==11 or (not additions and [x['name'] for x in working['1']]==['TVNZ 1','TVNZ 2','Three','Whakaata Māori','Te Reo','REDBULL TV (NZ)','TVSN SHOPPING (NZ)'])
    fresh=qa3.guides(working,additions,guide)
    assert [(x['stream_id'],x['name'],x['epg_channel_id']) for x in sum(working.values(),[])]==[(x['stream_id'],x['name'],x['epg_channel_id']) for x in rows]
    def coverage(raw):
        now=time.time()
        active=set();future=set()
        for _,p in ET.iterparse(gzip.GzipFile(fileobj=io.BytesIO(raw))):
            if p.tag!='programme':continue
            a,b=[stamp_utc(p.get(k)).timestamp() for k in ('start','stop')]
            if a<=now<b:active.add(p.get('channel'))
            if a<=now+12*3600<b:future.add(p.get('channel'))
            p.clear()
        return active,future
    before,_=coverage(previousGuide)
    active,future=coverage(fresh['epg/guide.xml.gz'])
    print('CHECKQA current IDs before, after, 12h',len(before),len(active),len(future),flush=True)
    assert len(active)>=max(850,.93*len(before)) and len(future)>=800
    assert all(x['epg_channel_id'] in future for x in v['1'][:5]+v['29'][:10])
    assert not additions or sum(x['epg_channel_id'] in active for x in additions)>=9
    if not initial and fresh['epg/guide.xml.gz']==previousGuide:
        print('CHECKQA unchanged, retained active guide',flush=True)
        return
    data.update(fresh)
    release=('vqa-curated-' if initial else 'vqa-refresh-')+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT']
    root='releases/'+release+'/'
    data['review/rollback.json']=sync.encode(dict(pointer=old,hashes={k:sync.sha(v) for k,v in backup.items()},guide=sync.sha(previousGuide)))
    def stage(k):
        opts={'ContentType':'application/json'}
        if k==sync.PLAYLIST:opts['ContentType']='audio/x-mpegurl'
        if k.endswith('.gz'):opts['ContentType']='application/gzip'
        if k.startswith('epg/short/'):opts['ContentEncoding']='gzip'
        r.put_object(Bucket=qa,Key=root+k,Body=data[k],IfNoneMatch='*',**opts)
        assert sync.get(r,qa,root+k)[0]==data[k]
    with ThreadPoolExecutor(max_workers=20) as pool:
        list(pool.map(stage,data))
    print('Private QA readback passed',release,len(data),flush=True)
    def registry():return {x['stream_id'] for x in sync.d1(qa,'SELECT stream_id FROM stream_ids')}
    known=registry()
    missing=[x for x in rows if x['stream_id'] not in known]
    assert not missing
    assert {x['stream_id'] for x in rows}<=registry()
    assert sync.active(r,qa)==(old,tag)
    new=dict(old,release=release if initial else old["release"],epg_release=release,previous_epg_release=baseline)
    try:
        sync.put_json(r,qa,sync.POINTER,new,IfMatch=tag)
        assert sync.active(r,qa)[0]==new
        for k in (sync.LIVE,sync.CATEGORIES,sync.PLAYLIST,'epg/guide.xml.gz','review/rollback.json'):
            if k in data:assert sync.get(r,qa,root+k)[0]==data[k]
        assert sync.get(r,qa,'releases/'+baseline+'/epg/guide.xml.gz')[0]==previousGuide
        if initial:assert sync.catalogue(r,qa,release)=={k:v for k,v in data.items() if k.startswith('catalog/')}
        print('QA active, registry and rollback verified',release,flush=True)
    except Exception:
        current,etag=sync.active(r,qa)
        if current==new:
            sync.put_json(r,qa,sync.POINTER,old,IfMatch=etag)
            assert sync.active(r,qa)[0]==old
        raise

if __name__=='__main__':
    try:
        assert __debug__ and os.environ['GITHUB_REF'] in ('refs/heads/qa/live-review-20270101','refs/heads/main')
        cleanup=importlib.import_module('catalogue-cleanup')
        sync=cleanup.sync
        qa3.sync=sync
        {'prepare':prepare,'qa':publish}[sys.argv[1]](cleanup.client())
    except Exception as exc:
        import traceback
        print(type(exc).__name__,[(t.name,t.lineno) for t in traceback.extract_tb(exc.__traceback__) if t.filename.endswith(('qa3.py','daily.py'))])
        sys.exit(1)
