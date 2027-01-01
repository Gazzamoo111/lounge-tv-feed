"""Isolated player test for ten NZ channels with confirmed public manifests."""
import importlib, re, sys, os, json, traceback
from urllib.request import urlopen
from qa3 import lineup
cleanup=importlib.import_module('catalogue-cleanup')
s=cleanup.sync
def repair(r):
    bucket=s.QA
    p,tag=s.active(r,bucket)
    assert p['release']=='vqa-curated-53026490844-1'
    assets=s.catalogue(r,bucket,p['release'])
    rows=json.loads(assets[s.LIVE])
    original=assets[s.PLAYLIST]
    header,*blocks=re.split(rb'(?m)(?=^#EXTINF:)',original)
    assert len(rows)==len(blocks)==12264
    names={'ltv.nz.'+slug:(label,slug) for label,slug in lineup.values() if slug!='shine-tv'}
    with urlopen('https://i.mjh.nz/nz/kodi-tv.m3u8',timeout=25) as f:
        source=f.read(500000).decode()
    found=set()
    for i,x in enumerate(rows):
        gid=x['epg_channel_id']
        if gid not in names:continue
        label,slug=names[gid]
        assert x['name']==label and x['category_id']=='1' and gid not in found
        duke=slug=='tvnz-duke'
        dest='https://i.mjh.nz/.r/'+slug+('.mpd' if duke else '.m3u8')
        matches=[b.strip().splitlines() for b in source.split('#EXTINF:')[1:] if b.strip().splitlines()[-1]==dest]
        assert len(matches)==1
        metadata=matches[0][1:-1]
        if duke:
            required=['#KODIPROP:inputstream.adaptive.manifest_type=mpd',
                      '#KODIPROP:inputstream.adaptive.license_type=com.widevine.alpha',
                      '#KODIPROP:inputstream.adaptive.license_key=https://c.mjh.nz/tvnz-duke-wv']
            assert [l for l in metadata if l.startswith('#KODIPROP:')]==required
        else:
            assert not any('license' in l.lower() for l in metadata)
        first,sep,route=blocks[i].partition(b'\n')
        assert route.strip()==b'{{BASE}}/live/{{USER}}/{{PASS}}/'+str(x['stream_id']).encode()+b'.ts'
        blocks[i]=first+sep+('\n'.join((required if duke else [])+[dest])+'\n').encode()
        found.add(gid)
    assert found==set(names) and len(found)==10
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
