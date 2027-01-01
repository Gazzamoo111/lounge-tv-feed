from live_review import *
import urllib.request as url

def prepare(r):
    if os.environ.get('QA_CATALOGUE_ONLY','1')=='1':
        Path('review.bundle').write_bytes(cleanup.bundle_cipher().encrypt(b'vqa-live-53024372054-1'))
        return
    groups,streams=sync.provider_inventory()
    nz={str(c['category_id']) for c in groups if re.search(r'\bNZ\b|NEW ZEALAND',c['category_name'],re.I)}
    candidates={}
    for x in streams:
        if str(x['category_id']) not in nz or not x['name'].upper().startswith('NZ|'):continue
        label=re.sub(r'\s+(F?HD|SD)$','',x['name'][3:].strip().upper())
        for key in lineup:
            if re.search(r'\b'+key+r'\b',label) and '+' not in label:
                assert key not in candidates
                candidates[key]=int(x['stream_id'])
    pointer,_=sync.active(r,sync.PROD)
    guide=sync.get(r,sync.PROD,'releases/'+pointer['epg_release']+'/epg/guide.xml.gz')[0]
    print('CHECKQA matches',sorted(candidates),len(guide),flush=True)
    Path('review.bundle').write_bytes(cleanup.bundle_cipher().encrypt(json.dumps(candidates).encode()+b'\n'+guide))

def download(link):
    for i in range(3):
        try:
            with url.urlopen(link,timeout=20) as res:return res.read(18000000)
        except OSError:
            if i==2:raise
            time.sleep(2)

def consolidate(v):
    rules={'6':{'TENNIS':'TENNIS Channel'},'15':{'THE BOB ROSS Channel':'BOB ROSS Channel'},
           '16':{'MTV2':'MTV 2 (US)','CMT':'CMT (US)','AXS TV':'AXS TV (US)','FOX SOUL':'FOX SOUL (US)','REVOLT':'REVOLT (US)'}}
    held={}
    for k,ruleset in rules.items():
        index={x['name']:x['stream_id'] for x in v[k]}
        for key,primary in ruleset.items():held[index[key]]=index[primary]
        v[k]=[x for x in v[k] if x['name'] not in ruleset]
    assert len(held)==7 and not set(held).intersection(x['stream_id'] for b in v.values() for x in b)
    return held

def layout(rows,candidates):
    v=collections.defaultdict(list)
    for x in rows:v[x['category_id']].append(x.copy())
    held={};parked={};events=[]
    def hide(k,i,j):
        held[v[k][i]['stream_id']]=v[k][j]['stream_id']
    hide('1',6,4)
    for i,j in [(28,29),(30,29),(31,32),(33,32)]:hide('2',i,j)
    for i,j in [(39,38),(66,65),(67,65),(71,72),(192,191),(218,219)]:hide('8',i,j)
    for i in (187,188):held[v['8'][i]['stream_id']]=v['27'][0]['stream_id']
    for x in v['8']:
        if x['name'].startswith('NOW HK '):parked[x['stream_id']]='HK'
        if re.match(r'NFL Network \(N\d+\)',x['name']):
            events.append(dict(x,category_id='25',epg_channel_id=''))
        x['name']=x['name'].replace(' (UK) (UK)','')
    assert len(events)==88 and len(parked)==17
    for i in range(3):
        v['8'][34+i]['epg_channel_id']=v['2'][24+i]['epg_channel_id']
    for i in (29,32):v['2'][i]['name']=v['2'][i]['name'].replace(' National','')
    omit=set(held)|set(parked)|{x['stream_id'] for x in events}
    for k in v:v[k]=[x for x in v[k] if x['stream_id'] not in omit]
    v['25']+=events
    v['8'].insert(2,dict(v['27'][0],category_id='8'))
    existing={x['stream_id'] for x in rows}
    adds=[]
    for key,(name,code) in lineup.items():
        if key not in candidates:continue
        sid=candidates[key]
        assert sid>0 and sid not in existing
        adds.append(dict(v['1'][-1],name=name,stream_id=sid,num=max(x['num'] for x in rows)+1+len(adds),stream_icon='',epg_channel_id='ltv.nz.'+code))
    v['1'][5:5]=adds
    assert len(adds)>=6
    assert len(v['8'])==108 and all(len({x['stream_id'] for x in b})==len(b) for b in v.values())
    held.update(consolidate(v))
    return v,adds,held,parked
lineup={'TVNZ DUKE':('TVNZ DUKE','tvnz-duke'),'PRIME':('Sky Open','prime'),'EDEN':('eden','eden'),'RUSH':('RUSH','rush-nz'),
        'TAB TRACKSIDE 1':('Trackside 1','trackside-1'),'TAB TRACKSIDE 2':('Trackside 2','trackside-2'),
        'AL JAZEERA':('Al Jazeera (NZ)','al-jazeera'),'PARLIAMENT TV':('Parliament TV','parliament-tv'),
        'WAIRARAPA TV':('Wairarapa TV','wairarapa-tv'),'SHINE TV':('Shine TV','shine-tv'),'FIRSTLIGHT':('Firstlight','firstlight')}
def guides(v,adds,guide):
    tree=ET.fromstring(gzip.decompress(guide))
    channels={c.get('id'):c for c in tree.findall('channel')}
    now=time.time()
    def sky(x):
        key=x['name'].split(' ')[2].lower()
        if key=='pop':key='pop-up-1'
        link='https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/new-zealand/sky-sport-'+key+'-nz.png'
        img=download(link)
        assert img.startswith(b'\x89PNG') and len(img)>500
        x['stream_icon']=link
        return hashlib.sha256(img).digest()
    with ThreadPoolExecutor(6) as pool:
        assert len(set(pool.map(sky,v['29'])))==11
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
def playlist(assets,rows,ordered,labels):
    output={}
    require=sync.require
    header,*blocks=re.split(rb'(?m)(?=^#EXTINF:)',assets[sync.PLAYLIST])
    routes=re.compile(rb'^\{\{BASE\}\}/live/\{\{USER\}\}/\{\{PASS\}\}/(\d+)\.(?:ts|mpd|m3u8)\r?$',re.M)
    entries={int(routes.search(b)[1]):b for b in blocks}
    require(len(blocks)==len(rows) and len(entries) in (12257,12238),'Ambiguous playlist routes')
    def block(row):
        if row['stream_id'] not in entries:
            assert row['category_id']=='1' and row['epg_channel_id'].startswith('ltv.nz.')
            entries[row['stream_id']]=b'#EXTINF:-1 tvg-id="" tvg-logo="" tvg-name="" group-title="",x\n{{BASE}}/live/{{USER}}/{{PASS}}/'+str(row['stream_id']).encode()+b'.ts\n'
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

def deploy(r):
    qa=sync.QA
    old,tag=sync.active(r,qa)
    baseline=old['epg_release']
    payload=cleanup.bundle_cipher().decrypt(Path('review.bundle').read_bytes())
    only=payload==b'vqa-live-53024372054-1'
    if only:assert old['release']==baseline==payload.decode()
    else:
        assert baseline=='vqa-live-52959616411-1' and old['release']=='vqa-live-52962007599-1'
        payload,guide=payload.split(b'\n',1)
    backup=sync.catalogue(r,qa,old['release'])
    previousGuide=sync.get(r,qa,'releases/'+baseline+'/epg/guide.xml.gz')[0]
    original=json.loads(backup[sync.LIVE])
    if only:
        groups=collections.defaultdict(list)
        for x in original:groups[x['category_id']].append(x)
        def prior(key):return json.loads(sync.get(r,qa,'releases/'+baseline+'/review/'+key+'.json')[0])
        held,parked=prior('alternates'),prior('parked')
        held.update(consolidate(groups))
        adds,extra=[],{}
        assert len(held)==20 and len(original)==12323
    else:
        groups,adds,held,parked=layout(original,json.loads(payload))
        extra=guides(groups,adds,guide)
    rows=sum(groups.values(),[])
    cats=json.loads(backup[sync.CATEGORIES])
    labels={c['category_id']:c['category_name'] for c in cats}
    assert list(groups)==list(labels)
    template=playlist(backup,original,rows,labels)
    assert template.count(b'{{USER}}')>=len(rows)
    data={sync.LIVE:sync.encode(rows),sync.CATEGORIES:backup[sync.CATEGORIES],sync.PLAYLIST:template,
          'review/alternates.json':sync.encode(held),'review/parked.json':sync.encode(parked)}
    for k,b in groups.items():data[f'catalog/by-category/{k}.json']=sync.encode(b)
    data.update(extra)
    for x in groups['29']:assert x['stream_icon'].encode() in template
    print('CHECKQA assets',len(data),len(rows),len(adds),len(held),len(parked),flush=True)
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
    with ThreadPoolExecutor(max_workers=20) as pool:
        list(pool.map(stage,data))
    print('Private QA readback passed',release,len(data),flush=True)
    def registry():return {x['stream_id'] for x in sync.d1(qa,'SELECT stream_id FROM stream_ids')}
    known=registry()
    missing=[x for x in rows if x['stream_id'] not in known]
    assert {x['stream_id'] for x in missing}<={x['stream_id'] for x in adds}
    sync.register(qa,missing)
    assert {x['stream_id'] for x in rows}<=registry()
    assert sync.active(r,qa)==(old,tag)
    new=dict(old,release=release) if only else dict(old,release=release,epg_release=release,previous_epg_release=baseline)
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
        assert __debug__ and os.environ['GITHUB_REF']=='refs/heads/qa/live-review-20270101'
        cleanup=importlib.import_module('catalogue-cleanup')
        sync=cleanup.sync
        {'prepare':prepare,'qa':deploy}[sys.argv[1]](cleanup.client())
    except Exception as exc:
        import traceback
        print(type(exc).__name__,[(t.name,t.lineno) for t in traceback.extract_tb(exc.__traceback__) if t.filename.endswith('qa3.py')])
        sys.exit(1)
