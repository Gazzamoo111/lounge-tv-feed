"""Compile original provider listings and reviewed regional supplements together."""
from reviewed import *
sys.path.insert(0,str(Path.cwd()/'standalone-xtream/scripts'))
import refresh_epg as legacy
compile_base=legacy.compile_current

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
    result=build_guide(json.loads(assets[sync.LIVE]),base)
    previous=sync.get(client,PROD,guide+'guide.xml.gz')[0]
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
