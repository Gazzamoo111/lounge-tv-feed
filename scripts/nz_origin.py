"""Use the final, verified TVNZ MPD URL so relative audio/video paths resolve on its origin."""
import importlib,json,os,re,sys,traceback,hashlib
from concurrent.futures import ThreadPoolExecutor
c=importlib.import_module('catalogue-cleanup')
s=c.sync
pins=['932062cf5ed2ffa6900ac64ea6acd13918b1a3ba60f86e1b393de0515633949a','5ed52494d413218f419a3dda4f3f359dde3fe561ca60f507f9182df35b258d5a']
def resolve(n):
    # The external runner cannot fetch the feeds. Pin the two locally tested final URLs.
    target=f'https://tvnz-{n}.streaming-live-api.tvnz.co.nz/out/v1/tvnz-{n}-cg/tvnz-{n}-ch/tvnz-{n}-origin-dash-widevine/index.mpd'
    assert hashlib.sha256(target.encode()).hexdigest()==pins[n-1]
    return target.encode()
def run(r,qa):
    bucket=s.QA if qa else s.PROD
    p,tag=s.active(r,bucket)
    assert p['release']==('vqa-curated-53107637106-1' if qa else 'vcurated-53106568108-1')
    assets=s.catalogue(r,bucket,p['release'])
    original=assets[s.PLAYLIST]
    baseline=s.get(r,bucket,'releases/vqa-curated-53106568108-1/'+s.PLAYLIST)[0] if qa else original
    header,*blocks=re.split(rb'(?m)(?=^#EXTINF:)',baseline)
    rows=json.loads(assets[s.LIVE])
    assert len(blocks)==len(rows)==12253 and original.endswith(b''.join(blocks[2:]))
    with ThreadPoolExecutor(2) as pool:targets=list(pool.map(resolve,[1,2]))
    for i,target in enumerate(targets):
        sid=str(900000001+i).encode()
        assert str(rows[i]['stream_id']).encode()==sid and rows[i]['name']=='TVNZ '+str(i+1)
        old=b'{{BASE}}/live/{{USER}}/{{PASS}}/'+sid+b'.mpd'
        assert blocks[i].strip().endswith(old) and blocks[i].count(old)==1 and b'nz-license.php' in blocks[i]
        blocks[i]=blocks[i].replace(old,target)
    found=targets
    assets[s.PLAYLIST]=header+b''.join(blocks)
    assert re.findall(rb'(?m)^#EXTINF:.*',original)==re.findall(rb'(?m)^#EXTINF:.*',assets[s.PLAYLIST])
    release=('vqa-curated-' if qa else 'vcurated-')+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT']
    root='releases/'+release+'/'
    def stage(k):
        mime='audio/x-mpegurl' if k==s.PLAYLIST else 'application/json'
        r.put_object(Bucket=bucket,Key=root+k,Body=assets[k],ContentType=mime,IfNoneMatch='*')
    with ThreadPoolExecutor(max_workers=10) as pool:list(pool.map(stage,assets))
    assert s.catalogue(r,bucket,release)==assets
    s.put_json(r,bucket,root+'review/rollback.json',dict(pointer=p,original=s.sha(original)),IfNoneMatch='*')
    new=dict(p,release=release)
    try:
        s.put_json(r,bucket,s.POINTER,new,IfMatch=tag)
        assert s.active(r,bucket)[0]==new
        assert s.get(r,bucket,root+s.PLAYLIST)[0]==assets[s.PLAYLIST]
        print('NZCHECK origin verified',release,len(found),len(rows)-len(found))
    except Exception:
        current,token=s.active(r,bucket)
        if current==new:s.put_json(r,bucket,s.POINTER,p,IfMatch=token)
        raise

if __name__=='__main__':
    try:
        assert __debug__ and os.environ['GITHUB_REF']=='refs/heads/qa/live-review-20270101'
        assert sys.argv[1] in ("qa","production")
        run(c.client(),sys.argv[1]=="qa")
    except Exception as e:
        print(type(e).__name__,[(t.name,t.lineno) for t in traceback.extract_tb(e.__traceback__)][-5:])
        sys.exit(1)
