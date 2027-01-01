"""Only match 1 and 2 explicitly labelled EN, never substitute for numbered regional channels."""
import gzip,xml.etree.ElementTree as ET
from urllib.request import Request,urlopen
from collections import defaultdict
import re
targets={483921:1,483920:2,735946:1,735945:2}
def gid(n):return 'ltv.bein.english.'+str(n)
def records(raw,now,stamp):
    root=ET.fromstring(gzip.decompress(raw))
    out=defaultdict(list)
    for lang in ('EN',):
        for n in [1,2]:
            key=f'beIN_SPORTS{n}_ENGLISH_Digital_Mono_{lang}.bein'
            if root.findtext(f"channel[@id='{key}']/display-name")!=key[:-5]:continue
            for p in root.findall(f"programme[@channel='{key}']"):
                title=(p.findtext('title') or '').strip()
                if not title or re.search('[\u0600-\u06ff]',title):continue
                a,b=[stamp(p.get(k)) for k in ('start','stop')]
                if not 0<(b-a).total_seconds()<=43200 or b.timestamp()<=now-86400 or a.timestamp()>now+604800:continue
                if any(a<y and x<b for x,y,_ in out[n]):continue
                q=ET.Element('programme',channel=gid(n),start=a.strftime('%Y%m%d%H%M%S +0000'),stop=b.strftime('%Y%m%d%H%M%S +0000'))
                ET.SubElement(q,'title',lang='en').text=title
                out[n].append((a,b,q))
    return {n:[p for _,_,p in sorted(out[n])] for n in (1,2)}
def fetch(now,stamp):
    req=Request('https://epgshare01.online/epgshare01/epg_ripper_BEIN1.xml.gz',headers={'User-Agent':'LoungeTV-Guide/1.0','Accept':'application/gzip, application/octet-stream'})
    with urlopen(req,timeout=25) as r:return records(r.read(3000000),now,stamp)
def extend(rows,channels,events,now,stamp):
    if not all(any(x['stream_id']==sid and x['epg_channel_id']==gid(n) for x in rows) for sid,n in targets.items()):return
    for delay in (0,2,6):
        try:
            __import__('time').sleep(delay)
            fresh=fetch(now,stamp)
            if all(fresh.values()):break
        except Exception as e:print('SPORTEN unavailable',type(e).__name__)
    else:return
    for n in (1,2):
        if not fresh[n]:continue
        k=gid(n)
        channels[k]=ET.Element('channel',id=k)
        events[:]=[p for p in events if p.get('channel')!=k]
        events.extend(fresh[n])

def guard(rows,channels,events,previous,now,stamp):
    import sport_au
    ids={x['epg_channel_id'] for x in rows if x['stream_id'] in sport_au.AU or x['stream_id'] in targets}
    assert len(ids)==13 and all(ids)
    spans=defaultdict(list)
    def include(p,prior=False):
        k=p.get('channel')
        if k not in ids or not (p.findtext('title') or '').strip():return
        a,b=[stamp(p.get(t)).timestamp() for t in ('start','stop')]
        if b<=now or b<=a:return
        if prior:
            if any(a<y and x<b for x,y in spans[k]):return
            channels.setdefault(k,ET.Element('channel',id=k))
            events.append(p)
        spans[k].append((a,b))
    for p in events:include(p)
    count=len(events)
    for _,p in ET.iterparse(gzip.GzipFile(fileobj=__import__('io').BytesIO(previous))):
        if p.tag=='programme':
            include(p,True)
            if events[-1] is not p:p.clear()
    def reaches(k):
        end=now
        for a,b in sorted(spans[k]):
            if a>end:break
            end=max(b,end)
        return end-now
    print('SPORT retained, now, continuous 12h, 24h',len(events)-count,*[sum(reaches(k)>h*3600 for k in ids) for h in (0,12,24)],flush=True)
    assert all(reaches(k)>=43200 for k in ids if k not in (gid(1),gid(2)))
    for k in (gid(1),gid(2)):
        if reaches(k)<43200:print("::warning::Short guide horizon on "+k+" seconds="+str(int(reaches(k))))
        if not spans[k]:print("::warning::No future listings on "+k)
