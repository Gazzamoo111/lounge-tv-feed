"""Isolated player test for TVNZ 1 and 2 with confirmed public manifests."""
import importlib, re, sys, os, json, traceback
from urllib.request import urlopen

cleanup=importlib.import_module('catalogue-cleanup')
s=cleanup.sync
def repair(r):
    bucket=s.QA
    p,tag=s.active(r,bucket)
    assert p['release']=='vqa-curated-53106568108-1'
    assets=s.catalogue(r,bucket,p['release'])
    rows=json.loads(assets[s.LIVE])
    original=assets[s.PLAYLIST]
    header,*blocks=re.split(rb'(?m)(?=^#EXTINF:)',original)
    assert len(rows)==len(blocks)==12253
    names={'TVNZ 1':'tvnz-1','TVNZ 2':'tvnz-2'}
    with urlopen('https://i.mjh.nz/nz/kodi-tv.m3u8',timeout=25) as f:
        source=f.read(500000).decode()
    found=set()
    for i,x in enumerate(rows):
        label=x['name']
        if label not in names or str(x['category_id'])!='1':continue
        slug=names[label]
        assert label not in found and str(x['stream_id'])=='90000000'+slug[-1]
        dest='https://i.mjh.nz/.r/'+slug+'.mpd'
        matches=[b.strip().splitlines() for b in source.split('#EXTINF:')[1:] if b.strip().splitlines()[-1]==dest]
        assert len(matches)==1
        metadata=matches[0][1:-1]
        assert re.fullmatch(r'#EXTVLCOPT:http-user-agent=[ -~]{1,250}',metadata[0])
        assert metadata[1:]==['#EXTVLCOPT:http-referrer=',
                      '#KODIPROP:inputstream.adaptive.manifest_type=mpd',
                      '#KODIPROP:inputstream.adaptive.license_type=com.widevine.alpha',
                      '#KODIPROP:inputstream.adaptive.license_key=https://c.mjh.nz/'+slug+'-wv']
        first,sep,route=blocks[i].partition(b'\n')
        assert b'nz-license.php' in route and b'com.widevine.alpha' in route
        blocks[i]=first+sep+('\n'.join(metadata+[dest])+'\n').encode()
        found.add(label)
    assert found==set(names)
    assets[s.PLAYLIST]=header+b''.join(blocks)
    assert re.findall(rb'(?m)^#EXTINF:.*',original)==re.findall(rb'(?m)^#EXTINF:.*',assets[s.PLAYLIST])
    release='vqa-curated-'+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT']
    root='releases/'+release+'/'
    def stage(k):
        mime='audio/x-mpegurl' if k==s.PLAYLIST else 'application/json'
        r.put_object(Bucket=bucket,Key=root+k,Body=assets[k],ContentType=mime,IfNoneMatch='*')
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=10) as pool:list(pool.map(stage,assets))
    assert s.catalogue(r,bucket,release)==assets
    s.put_json(r,bucket,root+'review/rollback.json',dict(pointer=p,original=s.sha(original)),IfNoneMatch='*')
    new=dict(p,release=release)
    try:
        s.put_json(r,bucket,s.POINTER,new,IfMatch=tag)
        assert s.active(r,bucket)[0]==new
        assert s.get(r,bucket,root+s.PLAYLIST)[0]==assets[s.PLAYLIST]
        print('NZCHECK QA verified',release,len(found),len(rows)-len(found))
    except Exception:
        current,token=s.active(r,bucket)
        if current==new:s.put_json(r,bucket,s.POINTER,p,IfMatch=token)
        raise

if __name__=='__main__':
    try:
        assert __debug__ and os.environ['GITHUB_REF']=='refs/heads/qa/live-review-20270101'
        repair(cleanup.client())
    except Exception as e:
        print(type(e).__name__,[(t.name,t.lineno) for t in traceback.extract_tb(e.__traceback__)][-5:])
        sys.exit(1)
