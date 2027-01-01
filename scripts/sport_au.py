"""Extend only confirmed AU feeds, preserving valid listings and programme boundaries."""
import gzip,xml.etree.ElementTree as ET
from collections import defaultdict
AU={646971:'FoxCricket',646970:'FoxLeague',646969:'FoxSports503',646968:'FoxFooty',646967:'FoxSports505',646966:'FoxSports506',646965:'FoxSportsMore',646972:'FoxSportsNews',646977:'beINSports1',646976:'beINSports2',646975:'beINSports3'}
def extend(rows,channels,events,now,download,stamp):
    ids={AU[int(x['stream_id'])]+'.au':x['epg_channel_id'] for x in rows if int(x['stream_id']) in AU}
    if len(ids)!=11 or len(set(ids.values()))!=11 or not all(ids.values()):return
    def span(p):
        return tuple(int(stamp(p.get(k)).timestamp()) for k in ('start','stop'))
    existing=defaultdict(list)
    target=set(ids.values())
    for p in events:
        if p.get('channel') in target:existing[p.get('channel')].append(span(p))
    def count(when):return sum(any(a<=when<b for a,b in existing[g]) for g in target)
    before=count(now)
    try:
        from urllib.request import Request,urlopen
        req=Request('https://epgshare01.online/epgshare01/epg_ripper_AU1.xml.gz',headers={'User-Agent':'LoungeTV-Guide/1.0','Accept':'application/gzip, application/octet-stream'})
        with urlopen(req,timeout=35) as response:raw=response.read(10000000)
        tree=ET.fromstring(gzip.decompress(raw))
        names={c.get('id') for c in tree.findall('channel') if ''.join((c.findtext('display-name') or '').split()).lower()+'.au'==c.get('id','').lower()}
        extra=[]
        for p in tree.findall('programme'):
            key=p.get('channel')
            if key not in ids or key not in names or not (p.findtext('title') or '').strip():continue
            a,b=span(p)
            if b<=now or a>now+604800 or not 0<b-a<=86400:continue
            extra.append((a,b,ids[key],p))
    except Exception as exc:
        print('SPORTAU source unavailable',type(exc).__name__,getattr(exc,'code',None))
        import os
        if os.getenv('GITHUB_WORKFLOW')=='AU sports guide QA':raise
        return
    added=0
    for a,b,g,p in sorted(extra,key=lambda x:x[:3]):
        if any(a<end and b>start for start,end in existing[g]):continue
        p.set('channel',g)
        for k in ('start','stop'):p.set(k,stamp(p.get(k)).strftime('%Y%m%d%H%M%S +0000'))
        channels.setdefault(g,ET.Element('channel',id=g))
        events.append(p)
        existing[g].append((a,b))
        added+=1
    import os
    if os.getenv('GITHUB_WORKFLOW')=='AU sports guide QA':assert count(now)==11 and count(now+43200)==11
    print('SPORTAU before after 12h 24h added',before,count(now),count(now+43200),count(now+86400),added,flush=True)
