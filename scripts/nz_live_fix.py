"""Apply only verified NZ source entries. Keep original TVNZ licence relay."""
import importlib, re, sys, os, json, traceback
from urllib.request import urlopen
from qa3 import lineup
cleanup=importlib.import_module('catalogue-cleanup')
s=cleanup.sync
def repair(r):
    qa=sys.argv[1]=='qa'
    bucket=s.QA if qa else s.PROD
    p,tag=s.active(r,bucket)
    assert p['release']==('vqa-curated-53067665995-1' if qa else 'vcurated-53030516000-1')
    assets=s.catalogue(r,bucket,p['release'])
    rows=json.loads(assets[s.LIVE])
    original=assets[s.PLAYLIST]
    header,*blocks=re.split(rb'(?m)(?=^#EXTINF:)',original)
    assert len(rows)==len(blocks)==12264
    names={'ltv.nz.'+slug:(label,slug) for label,slug in lineup.values() if slug!='shine-tv'}
    for num in ('1','2'):names['mjh-tvnz-'+num]=('TVNZ '+num,'tvnz-'+num)
    with urlopen('https://i.mjh.nz/nz/kodi-tv.m3u8',timeout=25) as f:
        source=f.read(500000).decode()
    found=set()
    for i,x in enumerate(rows):
        gid=x['epg_channel_id']
        if gid not in names:continue
        label,slug=names[gid]
        assert x['name']==label and x['category_id']=='1' and gid not in found
        tvnz=slug in ('tvnz-1','tvnz-2')
        duke=slug.startswith('tvnz-')
        dest='https://i.mjh.nz/.r/'+slug+('.mpd' if duke else '.m3u8')
        matches=[b.strip().splitlines() for b in source.split('#EXTINF:')[1:] if b.strip().splitlines()[-1]==dest]
        assert len(matches)==1
        metadata=matches[0][1:-1]
        if duke:
            required=['#KODIPROP:inputstream.adaptive.manifest_type=mpd',
                      '#KODIPROP:inputstream.adaptive.license_type=com.widevine.alpha',
                      '#KODIPROP:inputstream.adaptive.license_key=https://c.mjh.nz/'+slug+'-wv']
            assert [l for l in metadata if l.startswith('#KODIPROP:')]==required
        else:
            assert not any('license' in l.lower() for l in metadata)
        first,sep,route=blocks[i].partition(b'\n')
        if tvnz:
            opts=route.decode().strip().splitlines()
            assert opts[-1]=='{{BASE}}/live/{{USER}}/{{PASS}}/'+str(x['stream_id'])+'.mpd'
            assert any('license_type=com.widevine.alpha' in opt for opt in opts)
            assert any('/nz-license.php?ch='+slug[-1] in opt for opt in opts)
            # Avoid an extra redirect before the DASH manifest. Preserve authenticated licensing.
            blocks[i]=first+sep+('\n'.join(opts[:-1]+[dest])+'\n').encode()
        else:
            replacement=('\n'.join((required if duke else [])+[dest])+'\n').encode()
            if qa:assert route==replacement
            else:assert route.strip()==b'{{BASE}}/live/{{USER}}/{{PASS}}/'+str(x['stream_id']).encode()+b'.ts'
            blocks[i]=first+sep+replacement
        found.add(gid)
    assert found==set(names) and len(found)==12
    assets[s.PLAYLIST]=header+b''.join(blocks)
    assert re.findall(rb'(?m)^#EXTINF:.*',original)==re.findall(rb'(?m)^#EXTINF:.*',assets[s.PLAYLIST])
    release=('vqa-curated-' if qa else 'vcurated-')+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT']
    root='releases/'+release+'/'
    def stage(k):
        mime='audio/x-mpegurl' if k==s.PLAYLIST else 'application/json'
        r.put_object(Bucket=bucket,Key=root+k,Body=assets[k],ContentType=mime,IfNoneMatch='*')
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=10) as pool:list(pool.map(stage,assets))
    assert s.catalogue(r,bucket,release)==assets
    before=s.catalogue(r,bucket,p['release'])
    assert before[s.PLAYLIST]==original
    before[s.PLAYLIST]=assets[s.PLAYLIST]
    assert before==assets
    assert s.active(r,bucket)==(p,tag)
    s.put_json(r,bucket,root+'review/rollback.json',dict(pointer=p,original=s.sha(original)),IfNoneMatch='*')
    new=dict(p,release=release)
    try:
        s.put_json(r,bucket,s.POINTER,new,IfMatch=tag)
        assert s.active(r,bucket)[0]==new
        assert s.get(r,bucket,root+s.PLAYLIST)[0]==assets[s.PLAYLIST]
        print('NZCHECK verified',release,len(found),len(rows)-len(found),p['release'])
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
