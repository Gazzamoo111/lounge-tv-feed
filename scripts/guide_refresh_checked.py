"""Compile original provider listings and reviewed regional supplements together."""
from reviewed import *
sys.path.insert(0,str(Path.cwd()/'standalone-xtream/scripts'))
import refresh_epg as legacy
compile_base=legacy.compile_current

import guide_qa,guide_sport
guide_qa.sync=sync
def build_guide(rows,raw,previous):
    for x in rows:
        if x['stream_id'] in guide_sport.targets:
            n=guide_sport.targets[x['stream_id']]
            assert re.fullmatch('BEIN SPORTS? '+str(n)+' EN',x['name'])
            assert x['epg_channel_id'] in ('',guide_sport.gid(n))
            if '--dry-run' in sys.argv:x['epg_channel_id']=guide_sport.gid(n)
            assert x['epg_channel_id']==guide_sport.gid(n)
    working=defaultdict(list)
    for x in rows:working[x['category_id']].append(x.copy())
    for x in working['2']:
        if x['name'].endswith(('(NSW)','(VIC)')):x['name']='9NOW '+x['name']
    additions=[x for x in working['1'] if x['epg_channel_id'].startswith('ltv.nz.')]
    assert len(additions)==11 or (not additions and [x['name'] for x in working['1']]==['TVNZ 1','TVNZ 2','Three','Whakaata Māori','Te Reo','REDBULL TV (NZ)','TVSN SHOPPING (NZ)'])
    fresh=guide_qa.guides(working,additions,raw,previous)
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
    assert not additions or sum(x['epg_channel_id'] in active for x in additions)>=9
    print('LIVE guide current and 12h',len(active),len(future),flush=True)
    fresh['epg/base.xml.gz']=raw
    return fresh



def compile_review(client,now,bucket,**kwargs):
    assert bucket==PROD==legacy.PRODUCTION_BUCKET
    old,tag=sync.active(client,PROD)
    assets=sync.catalogue(client,PROD,old['release'])
    if 'catalog/review.json' not in assets:
        return compile_base(client,now,bucket,**kwargs)
    meta=json.loads(assets['catalog/review.json'])
    assert meta['base']==BASELINE and meta['menu']==sync.sha(assets[sync.CATEGORIES])
    guide='releases/'+old['epg_release']+'/epg/'
    source='releases/'+old['release']+'/'
    # Validate the legacy mapping only against its original approved inventory.
    class Inputs:
        def get_object(self,Bucket,Key):
            assert Bucket==PROD
            if Key=='current.json':
                assert sync.active(client,PROD)==(old,tag)
            elif Key==source+sync.LIVE:
                Key='releases/'+BASELINE+'/'+sync.LIVE
            elif Key==guide+'guide.xml.gz':Key=guide+'base.xml.gz'
            return client.get_object(Bucket=Bucket,Key=Key)
    p,etag,fresh,count=compile_base(Inputs(),now,bucket,**kwargs)
    assert (p,etag)==(old,tag)
    base=fresh.get('epg/guide.xml.gz') or sync.get(client,PROD,guide+'base.xml.gz')[0]
    previous=sync.get(client,PROD,guide+'guide.xml.gz')[0]
    result=build_guide(json.loads(assets[sync.LIVE]),base,previous)
    current=result['epg/guide.xml.gz']
    assert len(current)>.70*len(previous)
    if current==previous and not fresh:return p,etag,{},0
    return p,etag,result,gzip.decompress(current).count(b'<programme ')

if __name__=='__main__':
    try:
        assert __debug__ and os.environ['LTV_XTREAM_R2_BUCKET']==PROD
        legacy.compile_current=compile_review
        legacy.publish(cleanup.client(),dt.datetime.now(dt.timezone.utc),PROD,recover=True,maintenance=True,dry_run='--dry-run' in sys.argv)
    except Exception as e:
        import traceback
        print(type(e).__name__,[(t.name,t.lineno) for t in traceback.extract_tb(e.__traceback__)][-6:])
        sys.exit(1)

