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
    template=qa3.playlist if False else None
    print('LIVE verified baseline',len(labels),flush=True)

if __name__=='__main__':
    try:
        assert __debug__ and os.environ['GITHUB_REF']=='refs/heads/qa/live-review-20270101'
        {'prepare':prepare,'publish':publish}[sys.argv[1]](cleanup.client())
    except Exception as exc:
        import traceback
        print(type(exc).__name__,[(t.name,t.lineno) for t in traceback.extract_tb(exc.__traceback__) if t.filename.endswith('.py')][-7:])
        sys.exit(1)
