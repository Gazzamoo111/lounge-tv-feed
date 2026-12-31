from daily import *
import daily
cleanup=importlib.import_module('catalogue-cleanup')
sync=qa3.sync=daily.sync=cleanup.sync
PROD=sync.PROD
BASELINE='vcat-cleanup-36-50768579049-1'
def prepare(r):
    q,_=sync.active(r,sync.QA)
    assert q['release']=='vqa-curated-53026490844-1'
    assets=sync.catalogue(r,sync.QA,q['release'])
    assert len(json.loads(assets[sync.LIVE]))==12264
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for k,raw in assets.items():z.writestr(k,raw)
    Path('review.bundle').write_bytes(cleanup.bundle_cipher().encrypt(buf.getvalue()))

def publish(r):
    old,tag=sync.active(r,PROD)
    print('LIVE baseline',old['release'],old['epg_release'],flush=True)
    backup=sync.catalogue(r,PROD,old['release'])
    with zipfile.ZipFile(io.BytesIO(cleanup.bundle_cipher().decrypt(Path('review.bundle').read_bytes()))) as z:
        assets={k:z.read(k) for k in z.namelist()}
    src=json.loads(backup[sync.LIVE])
    rows=json.loads(assets[sync.LIVE])
    original={x['stream_id']:x for x in src}
    added=[x for x in rows if x['stream_id'] not in original]
    known={x['stream_id'] for x in sync.d1(PROD,'SELECT stream_id FROM stream_ids')}
    print('LIVE source, reviewed, added, missing, remaps',len(src),len(rows),len(added),sum(x['stream_id'] not in known for x in rows),sum(x['epg_channel_id']!=original[x['stream_id']]['epg_channel_id'] for x in rows if x['stream_id'] in original),flush=True)
    print('LIVE source digest',sync.sha(backup[sync.LIVE]),flush=True)
    assert old['release']==BASELINE and len(src)==12529 and len(added)==11
    assert all(x['category_id']=='1' and x['epg_channel_id'].startswith('ltv.nz.') for x in added)
    sync.guide_contract(r,PROD,backup)
    labels={c['category_id']:c['category_name'] for c in json.loads(assets[sync.CATEGORIES])}
    assert sync.sha(backup[sync.LIVE])=='dff5f0be41c85034ca0b5473c2ec5f5e54e6702924ed67bdf89e911710919337'
    assert len(rows)==12264 and len(labels)==30 and len({x['stream_id'] for x in rows})==12179
    for k in labels:
        part=[x for x in rows if x['category_id']==k]
        assert part and len({x['name'].casefold() for x in part})==len(part)
        assert part==json.loads(assets[f'catalog/by-category/{k}.json'])
    # Production playback blocks are authoritative. Use only reviewed display metadata.
    header,*blocks=re.split(rb'(?m)(?=^#EXTINF:)',backup[sync.PLAYLIST])
    assert len(blocks)==len(src)
    routes={x['stream_id']:b.partition(b'\n')[2] for x,b in zip(src,blocks)}
    _,*reviewed=re.split(rb'(?m)(?=^#EXTINF:)',assets[sync.PLAYLIST])
    assert len(reviewed)==len(rows)
    output=[header]
    for x,b in zip(rows,reviewed):
        sid=x['stream_id']
        link=routes.get(sid,b'{{BASE}}/live/{{USER}}/{{PASS}}/'+str(sid).encode()+b'.ts\n')
        assert b'/'+str(sid).encode()+b'.' in link
        assert b.partition(b'\n')[2].rstrip()==link.rstrip()
        output.append(b.partition(b'\n')[0]+b'\n'+link)
    assets[sync.PLAYLIST]=b''.join(output)
    assets['catalog/review.json']=sync.encode({'base':BASELINE,'menu':sync.sha(assets[sync.CATEGORIES])})
    raw=sync.get(r,PROD,'releases/'+old['epg_release']+'/epg/guide.xml.gz')[0]
    data={**assets,**build_guide(rows,raw)}
    release='vcurated-'+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT']
    root='releases/'+release+'/'
    data['review/rollback.json']=sync.encode(dict(pointer=old,hashes={k:sync.sha(v) for k,v in backup.items()},guide=sync.sha(raw)))
    data['review/original.xml.gz']=raw
    def stage(k):
        opts={'ContentType':'application/json'}
        if k==sync.PLAYLIST:opts['ContentType']='audio/x-mpegurl'
        if k.endswith('.gz'):opts['ContentType']='application/gzip'
        if k.startswith('epg/short/'):opts['ContentEncoding']='gzip'
        r.put_object(Bucket=PROD,Key=root+k,Body=data[k],IfNoneMatch='*',**opts)
        assert sync.get(r,PROD,root+k)[0]==data[k]
    assert len(data)<2200 and sum(map(len,data.values()))<80000000
    with ThreadPoolExecutor(max_workers=20) as pool:list(pool.map(stage,data))
    print('LIVE stage verified',release,len(data),flush=True)
    assert sync.active(r,PROD)==(old,tag)
    assert sync.catalogue(r,PROD,BASELINE)==backup
    assert sync.catalogue(r,PROD,release)==assets
    assert {x['stream_id'] for x in rows}-known=={x['stream_id'] for x in added}
    sync.register(PROD,added)
    assert {x['stream_id'] for x in rows}<={x['stream_id'] for x in sync.d1(PROD,'SELECT stream_id FROM stream_ids')}
    updated=dict(old,release=release,epg_release=release,previous_epg_release=old['epg_release'])
    try:
        sync.put_json(r,PROD,sync.POINTER,updated,IfMatch=tag)
        assert sync.active(r,PROD)[0]==updated
        assert sync.catalogue(r,PROD,release)==assets
        for k in ('epg/guide.xml.gz','review/rollback.json'):
            assert sync.get(r,PROD,root+k)[0]==data[k]
        print('LIVE activated and verified',release,len(rows),flush=True)
    except Exception:
        current,etag=sync.active(r,PROD)
        if current==updated:
            sync.put_json(r,PROD,sync.POINTER,old,IfMatch=etag)
            assert sync.active(r,PROD)[0]==old
        raise

def build_guide(rows,raw):
    working=defaultdict(list)
    for x in rows:working[x['category_id']].append(x.copy())
    for x in working['2']:
        if x['name'].endswith(('(NSW)','(VIC)')):x['name']='9NOW '+x['name']
    additions=[x for x in working['1'] if x['epg_channel_id'].startswith('ltv.nz.')]
    assert len(additions)==11
    fresh=qa3.guides(working,additions,raw)
    assert [(x['stream_id'],x['name'],x['epg_channel_id']) for x in sum(working.values(),[])]==[(x['stream_id'],x['name'],x['epg_channel_id']) for x in rows]
    now=time.time()
    active=set();future=set()
    for _,p in ET.iterparse(gzip.GzipFile(fileobj=io.BytesIO(fresh['epg/guide.xml.gz']))):
        if p.tag!='programme':continue
        a,b=[stamp_utc(p.get(k)).timestamp() for k in ('start','stop')]
        if a<=now<b:active.add(p.get('channel'))
        if a<=now+43200<b:future.add(p.get('channel'))
        p.clear()
    assert len(active)>=1000 and len(future)>=850
    assert sum(x['epg_channel_id'] in active for x in additions)>=9
    print('LIVE guide current and 12h',len(active),len(future),flush=True)
    fresh['epg/base.xml.gz']=raw
    return fresh

if __name__=='__main__':
    try:
        assert __debug__ and os.environ['GITHUB_REF']=='refs/heads/qa/live-review-20270101'
        {'prepare':prepare,'publish':publish}[sys.argv[1]](cleanup.client())
    except Exception as exc:
        import traceback
        print(type(exc).__name__,[(t.name,t.lineno) for t in traceback.extract_tb(exc.__traceback__) if t.filename.endswith('.py')][-7:])
        sys.exit(1)
