"""Restore the pre-expansion NZ lineup without reintroducing the Te Reo duplicate."""
import os,sys,importlib,json,re,traceback
from concurrent.futures import ThreadPoolExecutor
c=importlib.import_module('catalogue-cleanup')
s=c.sync
def restore(r,qa):
    bucket=s.QA if qa else s.PROD
    pointer,tag=s.active(r,bucket)
    expected='vqa-curated-53106076445-1' if qa else 'vcurated-53106076445-1'
    assert pointer['release']==expected
    prior='vqa-curated-53026490844-1' if qa else 'vcurated-53030516000-1'
    assets=s.catalogue(r,bucket,expected)
    prev=s.catalogue(r,bucket,prior)
    key='catalog/by-category/1.json'
    assert prev[s.LIVE]==assets[s.LIVE] and prev[key]==assets[key]
    rows=json.loads(assets[s.LIVE])
    original=json.loads(assets[key])
    assert len(original)==18 and rows[:18]==original
    head,*blocks=re.split(rb'(?m)(?=^#EXTINF:)',assets[s.PLAYLIST])
    h,*backup=re.split(rb'(?m)(?=^#EXTINF:)',prev[s.PLAYLIST])
    assert head==h and len(blocks)==len(backup)==len(rows)
    assert blocks[18:]==backup[18:]
    keep=[i for i,x in enumerate(original) if not x['epg_channel_id'].startswith('ltv.nz.')]
    nz=[original[i] for i in keep]
    assert [x['name'] for x in nz]==['TVNZ 1','TVNZ 2','Three','Whakaata Māori','Te Reo','REDBULL TV (NZ)','TVSN SHOPPING (NZ)']
    for i in keep:
        assert b'/'+str(original[i]['stream_id']).encode()+b'.' in backup[i]
        if i<2:assert b'widevine' in backup[i] and b'nz-license.php' in backup[i]
        else:assert blocks[i]==backup[i]
    if not qa:
        old=s.get(r,bucket,'releases/vcat-cleanup-36-50768579049-1/'+s.PLAYLIST)[0]
        base=re.split(rb'(?m)(?=^#EXTINF:)',old)[1:]
        for x,b in zip(nz[:5],backup[:5]):
            match=[item for item in base if b'/'+str(x['stream_id']).encode()+b'.' in item]
            assert len(match)==1 and match[0].partition(b'\n')[2].rstrip()==b.partition(b'\n')[2].rstrip()
    data=dict(assets)
    data[s.PLAYLIST]=head+b''.join(backup[i] for i in keep)+b''.join(blocks[18:])
    data[s.LIVE]=s.encode(nz+rows[18:])
    data[key]=s.encode(nz)
    assert data[s.PLAYLIST].count(b'#EXTINF:')==len(rows)-11
    release=('vqa-curated-' if qa else 'vcurated-')+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT']
    root='releases/'+release+'/'
    def stage(k):
        mime='audio/x-mpegurl' if k==s.PLAYLIST else 'application/json'
        r.put_object(Bucket=bucket,Key=root+k,Body=data[k],ContentType=mime,IfNoneMatch='*')
    with ThreadPoolExecutor(max_workers=10) as pool:list(pool.map(stage,data))
    assert s.catalogue(r,bucket,release)==data
    s.put_json(r,bucket,root+'review/rollback.json',dict(pointer=pointer,original=s.sha(assets[s.PLAYLIST])),IfNoneMatch='*')
    new=dict(pointer,release=release)
    try:
        s.put_json(r,bucket,s.POINTER,new,IfMatch=tag)
        assert s.active(r,bucket)[0]==new
        assert s.get(r,bucket,root+s.PLAYLIST)[0]==data[s.PLAYLIST]
        print('NZCHECK restored',release,len(nz),len(rows)-11)
    except Exception:
        cur,t=s.active(r,bucket)
        if cur==new:s.put_json(r,bucket,s.POINTER,pointer,IfMatch=t)
        raise
if __name__=='__main__':
    try:
        assert __debug__ and os.environ['GITHUB_REF']=='refs/heads/qa/live-review-20270101' and sys.argv[1] in ('qa','production')
        restore(c.client(),sys.argv[1]=='qa')
    except Exception as e:
        print(type(e).__name__,[(t.name,t.lineno) for t in traceback.extract_tb(e.__traceback__)][-5:])
        sys.exit(1)
