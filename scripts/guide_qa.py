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

import guide_sport
def guides(v,adds,guide,previous):
    tree=ET.fromstring(gzip.decompress(guide))
    channels={c.get('id'):c for c in tree.findall('channel')}
    now=time.time()
    au={x['name']:x for x in v['2']}
    sources={'nz':{x['epg_channel_id'][7:]:x for x in adds},'au/Sydney':{},'au/Melbourne':{}}
    for x in v['2']:
        m=re.fullmatch(r'9NOW 9(GEM|GO|LIFE|RUSH)!? \((VIC|NSW)\)',x['name'])
        if m:
            region=m[2].lower()
            sources['au/Sydney' if region=='nsw' else 'au/Melbourne'][m[1].lower()+'-'+region]=x
            x['name']=x['name'][5:]
    assert sum(len(b) for k,b in sources.items() if k.startswith('au'))==6
    sources['au/Sydney'].update({'abc-news':au['ABC News Sydney'],'sky-racing-1':au['SKY RACING 1'],'sky-racing-2':au['SKY RACING 2']})
    replace={}
    for area,targets in sources.items():
        src=ET.fromstring(gzip.decompress(download('https://i.mjh.nz/'+area+'/epg.xml.gz')))
        for key,x in targets.items():
            cid='mjh-'+key
            ch=src.find(f"channel[@id='{cid}']")
            assert ch is not None
            gid=x['epg_channel_id'] or 'ltv.au.'+key
            records=[]
            for p in src.findall(f"programme[@channel='{cid}']"):
                st,en=[stamp_utc(p.get(k)).timestamp() for k in ('start','stop')]
                if now-86400<en and st<now+604800 and en>st and p.findtext('title'):
                    p.set('channel',gid)
                    records.append(p)
            if not records:continue
            replace[gid]=records
            x['epg_channel_id']=gid
            icon=ch.find('icon')
            if icon is not None and icon.get('src','').startswith('https://') and x in adds:x['stream_icon']=icon.get('src')
            if gid not in channels:channels[gid]=ET.Element('channel',id=gid)
    print('CHECKQA regional imports',len(replace),flush=True)
    ss={'ACTION':449786,'BLITZ':450119,'CRICKET':449612,'EVENTS':444127,'FOOTBALL':450846,'GOLF':447909,'GRANDSTAND':449787,'LIGA':422295,'MOTORSPORT':451037,'PSL':452313,'RUGBY':422294,'TENNIS':450848,'VARIETY 1':422313,'VARIETY 2':442181,'VARIETY 3':422357,'VARIETY 4':451035}
    for region in ('AU','ZA'):
        raw=download('https://epg.pw/xmltv/epg_'+region+'.xml.gz')
        src=ET.fromstring(gzip.decompress(raw) if raw.startswith(b'\x1f\x8b') else raw)
        for x in v['2' if region=='AU' else '8']:
            label=x['name'].upper().removeprefix('SUPERSPORTS ')
            cid=442911 if label=='SBS VICELAND NATIONAL' else ss.get(label)
            if not cid:continue
            ch=src.find(f"channel[@id='{cid}']")
            if ch is None:continue
            title=ch.findtext('display-name').upper().removeprefix('SS ')
            if title!=dict(LIGA='LA LIGA').get(label,label.replace(' NATIONAL','')):continue
            gid='ltv.'+region.lower()+'.'+str(cid)
            records=[]
            for p in src.findall(f"programme[@channel='{cid}']"):
                if p.findtext('title') and stamp_utc(p.get('stop'))>stamp_utc(p.get('start')):
                    p.set('channel',gid)
                    records.append(p)
            if records:
                replace[gid]=records
                x['epg_channel_id']=gid
                channels[gid]=ET.Element('channel',id=gid)
    out=sum(v.values(),[])
    chosen={x['epg_channel_id']:x for x in out if x['epg_channel_id']}
    allp=[p for p in tree.findall('programme') if p.get('channel') in chosen and p.get('channel') not in replace]
    for b in replace.values():allp.extend(b)
    import sport_au
    sport_au.extend(out,channels,allp,now,download,stamp_utc)
    guide_sport.extend(out,channels,allp,now,stamp_utc)
    guide_sport.guard(out,channels,allp,previous,now,stamp_utc)
    tree[:]=[]
    for gid,x in chosen.items():
        if gid not in channels:continue
        ch=channels[gid]
        if ch.find('display-name') is None:ET.SubElement(ch,'display-name')
        ch.find('display-name').text=x['name']
        if x['stream_icon'].startswith('https://') and x['category_id'] in ('1','29'):
            for icon in ch.findall('icon'):ch.remove(icon)
            ET.SubElement(ch,'icon',src=x['stream_icon'])
        tree.append(ch)
    tree.extend(sorted(allp,key=lambda p:stamp_utc(p.get('start'))))
    data={}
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
    current=collections.Counter(p.get('channel') for p in allp if stamp_utc(p.get('start')).timestamp()<=now<stamp_utc(p.get('stop')).timestamp())
    for k in ('1','29','2','8','27','28','6','4','11','13','3','5','26','14','16','7','15'):
        print('CHECKQA guide',k,len(v[k]),sum(current[x['epg_channel_id']]==1 for x in v[k]),flush=True)
    nine=[x for x in v['2'] if x['name'].endswith(('(NSW)','(VIC)'))]
    print('CHECKQA nine',len(nine),[current[x['epg_channel_id']] for x in nine],flush=True)
    assert len(nine)==6 and all(current[x['epg_channel_id']]==1 for x in nine)
    assert all(current[x['epg_channel_id']]==1 for x in v['1'][:5]+v['29'][:10])
    return data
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
    assert not initial and len(original)==12253 and len(v['1'])==7
    data=dict(backup)
    ids=guide_sport.targets
    for x in v['4']:
        sid=x['stream_id']
        if sid in ids:
            assert re.fullmatch('BEIN SPORTS? '+str(ids[sid])+' EN',x['name'])
            assert x['epg_channel_id'] in ('',guide_sport.gid(ids[sid]))
            x['epg_channel_id']=guide_sport.gid(ids[sid])
    rows=sum(v.values(),[])
    assert [x['stream_id'] for x in rows]==[x['stream_id'] for x in original]
    data[sync.LIVE]=sync.encode(rows)
    data['catalog/by-category/4.json']=sync.encode(v['4'])
    blocks=re.split(rb'(?m)(?=^#EXTINF:)',backup[sync.PLAYLIST])
    changed=[]
    for i,b in enumerate(blocks):
        m=re.search(rb'/live/\{\{USER\}\}/\{\{PASS\}\}/(\d+)\.ts\r?$',b,re.M)
        if not m or int(m[1]) not in ids:continue
        sid=int(m[1])
        changed.append(sid)
        blocks[i],n=re.subn(rb'tvg-id="[^"]*"',b'tvg-id="'+guide_sport.gid(ids[sid]).encode()+b'"',b)
        assert n==1
    assert sorted(changed)==sorted(ids)
    data[sync.PLAYLIST]=b''.join(blocks)
    print('CHECKQA rows, English matches',len(rows),len(changed),flush=True)
    guide=cleanup.bundle_cipher().decrypt(Path('review.bundle').read_bytes())
    working={k:[x.copy() for x in b] for k,b in v.items()}
    for x in working['2']:
        if x['name'].endswith(('(NSW)','(VIC)')):x['name']='9NOW '+x['name']
    additions=[x for x in working['1'] if x['epg_channel_id'].startswith('ltv.nz.')]
    assert len(additions)==11 or (not additions and [x['name'] for x in working['1']]==['TVNZ 1','TVNZ 2','Three','Whakaata Māori','Te Reo','REDBULL TV (NZ)','TVSN SHOPPING (NZ)'])
    fresh=guides(working,additions,guide,previousGuide)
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
    for sid,n in guide_sport.targets.items():
        short=json.loads(gzip.decompress(fresh["epg/short/"+str(sid)+".json"]))["epg_listings"]
        assert short and short[0]["epg_id"]==guide_sport.gid(n) and short[0]["start_timestamp"]<=time.time()<short[0]["stop_timestamp"]
    print("CHECKQA four English short guides current",flush=True)
    active,future=coverage(fresh['epg/guide.xml.gz'])
    print('CHECKQA current IDs before, after, 12h',len(before),len(active),len(future),flush=True)
    assert len(active)>=max(850,.93*len(before)) and len(future)>=800
    assert all(x['epg_channel_id'] in future for x in v['1'][:5]+v['29'][:10])
    assert not additions or sum(x['epg_channel_id'] in active for x in additions)>=9
    if data[sync.LIVE]==backup[sync.LIVE] and fresh['epg/guide.xml.gz']==previousGuide:
        print('CHECKQA unchanged, retained active guide',flush=True)
        return
    data.update(fresh)
    release='vqa-curated-'+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT']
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
    new=dict(old,release=release,epg_release=release,previous_epg_release=baseline)
    try:
        sync.put_json(r,qa,sync.POINTER,new,IfMatch=tag)
        assert sync.active(r,qa)[0]==new
        for k in (sync.LIVE,sync.CATEGORIES,sync.PLAYLIST,'epg/guide.xml.gz','review/rollback.json'):
            if k in data:assert sync.get(r,qa,root+k)[0]==data[k]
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
        assert __debug__ and os.environ['GITHUB_REF'] in ('refs/heads/qa/live-review-20270101','refs/heads/main')
        cleanup=importlib.import_module('catalogue-cleanup')
        sync=cleanup.sync
        qa3.sync=sync
        {'prepare':prepare,'qa':publish}[sys.argv[1]](cleanup.client())
    except Exception as exc:
        import traceback
        print(type(exc).__name__,[(t.name,t.lineno) for t in traceback.extract_tb(exc.__traceback__) if t.filename.endswith(('qa3.py','guide_qa.py','guide_sport.py'))])
        sys.exit(1)

