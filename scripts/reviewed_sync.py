import re, json, importlib, sys
from collections import defaultdict
sync=importlib.import_module('catalogue-sync')
marker='catalog/review.json'
snapshot=sync.snapshot
def reviewed_snapshot(client,bucket,pointer,mode):
    if bucket!=sync.PROD or mode not in ('daily','events'):return snapshot(client,bucket,pointer,mode)
    assets=sync.catalogue(client,bucket,pointer['release'])
    if marker not in assets:return snapshot(client,bucket,pointer,mode)
    review=json.loads(assets[marker])
    assert review['base']=='vcat-cleanup-36-50768579049-1'
    assert sync.sha(assets[sync.CATEGORIES])==review['menu']
    # Use the unchanged approved inventory to identify new provider IDs only.
    # Original IDs remain excluded even when intentionally hidden in the current presentation.
    baseline=dict(pointer,release=review['base'])
    changed,plan,se,me,tracked=snapshot(client,bucket,baseline,mode)
    assert not plan['renames'] and not plan['removals']
    rows=json.loads(assets[sync.LIVE])
    known={x['stream_id'] for x in rows}
    names={(x['category_id'],x['name'].casefold()) for x in rows}
    groups=defaultdict(list)
    for x in rows:groups[x['category_id']].append(x)
    missing={x['stream_id'] for x in plan['missing']}
    print('LIVE absent from provider comparison by category',
          {k:sum(x['stream_id'] in missing for x in b) for k,b in groups.items()},flush=True)
    print('LIVE unique absent',len(known & missing),flush=True)
    # Retain all existing cross-category placements and the exact existing M3U blocks.
    proposed={x['stream_id'] for x in plan['additions']}
    blocks=re.split(rb'(?m)(?=^#EXTINF:)',changed[sync.PLAYLIST])[1:]
    source=json.loads(changed[sync.LIVE])
    assert len(source)==len(blocks)
    header,*prior=re.split(rb'(?m)(?=^#EXTINF:)',assets[sync.PLAYLIST])
    assert len(prior)==len(rows)
    parts=defaultdict(list)
    for x,b in zip(rows,prior):parts[x['category_id']].append(b)
    selected=set()
    for x,b in zip(source,blocks):
        sid=x['stream_id']
        if sid not in proposed or sid in known:continue
        k=x['category_id']
        key=(k,x['name'].casefold())
        if k not in groups or key in names or re.search(r'\bHK\b|NFL Network \(N\d+\)',x['name'],re.I):continue
        if k!='25' and k in ('1','2','8','27','28'):continue
        assert not x.get('epg_channel_id') and b'/'+str(sid).encode()+b'.' in b
        names.add(key)
        selected.add(sid)
        groups[k].append(x)
        parts[k].append(b)
    plan['additions']=[x for x in plan['additions'] if x['stream_id'] in selected]
    if selected:
        final=sum(groups.values(),[])
        assert [x for x in final if x['stream_id'] not in selected]==rows
        assets[sync.LIVE]=sync.encode(final)
        assets[sync.PLAYLIST]=header+b''.join(b for k in groups for b in parts[k])
        for k,b in groups.items():assets[f'catalog/by-category/{k}.json']=sync.encode(b)
    return assets,plan,se,me,tracked

if __name__=='__main__':
    sync.snapshot=reviewed_snapshot
    try:sync.main()
    except Exception as e:sys.exit('Catalogue safety check failed: '+type(e).__name__)
