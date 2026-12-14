#!/usr/bin/env python3
"""Refresh the approved guide using its frozen Lounge ID → upstream ID mappings."""
import argparse
import base64
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import gzip
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

from epg_compiler import open_guide, best_program_quality, fetch, read_programmes

BUCKET = 'loungetv-xtream-private'
PRODUCTION_BUCKET = 'loungetv-xtream-production-private'
INPUTS = 'refresh-inputs'
MAX_REFRESH_BYTES = 2_000_000_000
RELEASE_ID = re.compile(r'v[a-zA-Z0-9_-]{1,48}\Z')
FREEVIEW = {
    900000001: 'mjh-tvnz-1', 900000002: 'mjh-tvnz-2', 900000003: 'mjh-three',
    900000004: 'mjh-maori-tv', 900000005: 'mjh-te-reo',
}
FREEVIEW_SOURCE = {
    'id': 'loungetv_freeview',
    'url': 'https://raw.githubusercontent.com/Gazzamoo111/lounge-tv-player/epg-data/epg/guide.xml',
}


HOURS = 192
DAY = 86400


def merge_schedule(fresh, old):
    """Fresh corrections win. Reuse complete non-conflicting previous programmes only."""
    from bisect import bisect_left
    if not fresh:
        return old
    fresh = sorted(fresh, key=lambda x: x[:2])
    starts, ends = [], []
    for a, b, _ in fresh:
        starts.append(a)
        ends.append(max(b, ends[-1]) if ends else b)
    kept = []
    for a, b, xml in old:
        index = bisect_left(starts, b)
        if not index or ends[index-1] <= a:
            kept.append((a, b, xml))
    return fresh + kept


def days(rows, now):
    """Union of covered seconds per rolling UTC day. Never double-count overlaps."""
    result = [0]*7
    cursor = 0
    for start, stop, _ in sorted(rows, key=lambda r: r[0]):
        a = max(cursor, int((start-now).total_seconds()))
        b = min(7*DAY, int((stop-now).total_seconds()))
        if a >= b:
            continue
        cursor = b
        while a < b:
            i = a // DAY
            end = min(b, (i+1)*DAY)
            result[i] += end-a
            a = end
    return result


def coverage48(visible, streams, data, now):
    """Count each stream once. Require full intervals, including the current programme."""
    cache = {}
    groups = defaultdict(lambda: [0]*11)
    for sid, channel in visible.items():
        gid = streams.get(sid)
        cat = str(channel.get('category_id'))
        if gid not in cache:
            rows = data.get(gid, []) if gid else []
            first, second = days(rows, now)[:2]
            current, upcoming = best_program_quality(rows, now)
            total = first + second
            ordered = sorted((a,b) for a,b,_ in rows if b>now and a<now+timedelta(hours=48))
            contiguous = now
            for a,b in ordered:
                if a>contiguous:break
                contiguous = max(contiguous,b)
            next_ok = any(a<=now and b<contiguous for a,b in ordered)
            full = contiguous >= now+timedelta(hours=48)
            cache[gid]=[1,int(bool(gid)),int(current),int(next_ok),int(first==DAY),
                        int(full),int(bool(total) and not full),int(not total),total,first,
                        int(contiguous>=now+timedelta(hours=6))]
        keys=['all',cat]
        if gid:keys.append('mapped')
        if cat in ('1','2','3','4','5','6','7','8','11','13','14','15','16'):
            keys.append('linear')
        for key in keys:
            groups[key]=[a+b for a,b in zip(groups[key],cache[gid])]
    return groups


def check48(values):
    issues=[]
    for key in ['mapped','linear']:
        n,m,cur,nxt,first,full,part,empty,seconds,d1,six = values.get(key,[0]*11)
        if not n or m!=n:issues.append(key+' inventory')
        if not n or min(cur,nxt)<n:issues.append(key+' now/next')
        if not n or d1*100<n*DAY*99:issues.append(key+' 24h')
        if not n or seconds*100<n*2*DAY*98 or full*100<n*98:issues.append(key+' 48h')
    return issues


def audit(visible, streams, previous, schedules, now, winners):
    from collections import Counter
    weights = Counter(streams[sid] for sid in visible if sid in streams)
    stats = {}
    inventory = visible if isinstance(visible, dict) else dict.fromkeys(visible,{})
    active48 = coverage48(inventory,streams,previous,now)
    test48 = coverage48(inventory,streams,schedules,now)
    if isinstance(visible, dict): print('CORE_ACTIVE',json.dumps(active48),flush=True)
    if isinstance(visible, dict): print('CORE_TEST',json.dumps(test48),flush=True)
    if isinstance(visible, dict): print('CORE_HOLD',json.dumps(dict(checks=check48(test48))),flush=True)
    for label, data in [('active', previous), ('candidate', schedules)]:
        totals = [0]*7
        complete = [0]*7
        full = 0
        missed = Counter()
        stats[label] = {}
        for gid, n in weights.items():
            seconds = days(data.get(gid, []), now)
            stats[label][gid] = seconds
            missed[winners[gid][0]] += (7*DAY-sum(seconds))*n
            full += n*(min(seconds)==DAY)
            for i, value in enumerate(seconds):
                totals[i] += n*value
                complete[i] += n*(value==DAY)
        print('WEEK_GUIDE', json.dumps(dict(
            sample=label, visible=len(visible), mapped=sum(weights.values()),
            unmapped=len(visible)-sum(weights.values()), continuous_week=full,
            full_days=complete, all_airtime_pct=[round(x*100/(len(visible)*DAY),3) for x in totals],
            mapped_airtime_pct=[round(x*100/(sum(weights.values())*DAY),3) for x in totals],
            freeview_full=sum(min(stats[label].get(g,[0]))==DAY for g in FREEVIEW.values()),
            largest_missing_source_hours=sorted([round(x/3600) for x in missed.values()], reverse=True)[:5]
        )), flush=True)
    regressed = sum(n for gid,n in weights.items()
                    if any(a>b for a,b in zip(stats['active'][gid],stats['candidate'][gid])))
    improved = {gid for gid in weights if sum(stats['candidate'][gid])>sum(stats['active'][gid])}
    print('WEEK_COMPARE', json.dumps(dict(regressed_streams=regressed, improved_guide_ids=len(improved))),flush=True)
    if os.environ.get('LTV_WEEK_AUDIT'):
        groups = defaultdict(lambda: [0,0,0,0,0])
        for sid, item in visible.items():
            gid = streams.get(sid)
            group = groups[str(item.get('category_id'))]
            group[0] += 1
            group[1] += int(bool(item.get('epg_channel_id')))
            group[2] += int(gid is not None)
            group[3] += int(gid is None and item.get('epg_channel_id') in winners)
            group[4] += int(gid is not None and stats['candidate'][gid][-1]>0)
        nz_stats = [(nz_label(v['name']),round(sum(stats['candidate'][streams[sid]])/6048,2))
                     for sid,v in visible.items() if str(v.get('category_id'))=='1' and sid in streams]
        print('WEEK_NZ_UNLINKED', json.dumps([nz_label(v['name']) for sid,v in visible.items()
              if str(v.get('category_id'))=='1' and sid not in streams]),flush=True)
        print('WEEK_NZ_AIRTIME',json.dumps(nz_stats),flush=True)
        print('WEEK_GROUPS',json.dumps(groups),flush=True)
        for source in sorted(set(v[0] for v in winners.values())):
            gids = [g for g in weights if winners[g][0]==source]
            if gids:
                print('WEEK_SOURCE',source,len(gids),sum(stats['candidate'][g][0]>0 for g in gids),
                      sum(stats['candidate'][g][-1]>0 for g in gids),flush=True)
    return regressed, improved


def clean_xml(line):
    line = re.sub(rb'[\x00-\x08\x0b\x0c\x0e-\x1f]', b'', line)
    return re.sub(rb'&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)', b'&amp;', line)


def download_events(source, wanted, cache_dir, now):
    if not re.fullmatch(r'[a-zA-Z0-9_-]+', source['id']) or urlsplit(source['url']).scheme != 'https':
        raise ValueError('Invalid approved source configuration')
    cap_mb = int(source.get('max_mb', 600))
    path, status = fetch(source, cache_dir, refresh=True, max_mb=cap_mb)
    if path is None or status != 'downloaded':
        raise RuntimeError(f"Guide source unavailable: {source['id']}")
    try:
        return read_programmes(path, wanted, now, horizon_hours=HOURS)
    except ET.ParseError as error:
        print('WEEK_XML_ERROR', source['id'], error.code, error.position, flush=True)
        with open_guide(path) as handle:
            head = handle.read(4096).lower()
            print('WEEK_FORMAT', source['id'], 'xmltv' if b'<tv' in head else
                  'html' if b'<html' in head or b'<!doctype html' in head else 'other', flush=True)
        if error.code != 4 or b'<tv' not in head:
            raise
        # Only repair bare ampersands and invalid XML 1.0 control characters.
        # Require a complete new parse. Never recover partial or truncated XML.
        cleaned = path.with_suffix('.clean')
        size = 0
        with open_guide(path) as body, cleaned.open('wb') as out:
            for line in body:
                size += len(line)
                if size > cap_mb * 1024 * 1024 * 10:
                    raise RuntimeError('Expanded XML exceeds limit')
                out.write(clean_xml(line))
        got = read_programmes(cleaned, wanted, now, horizon_hours=HOURS)
        print('WEEK_XML_RECOVERED', source['id'], len(got), flush=True)
        return got


def nz_label(label):
    import unicodedata
    name = unicodedata.normalize('NFKD', label).encode('ascii','ignore').decode().lower()
    name = re.sub(r'^\s*nz\s*[:| -]+', '', name)
    name = re.sub(r'\b(?:uhd|fhd|hd|sd|raw|1080p|720p|4k)\b', '', name)
    name = re.sub('[^a-z0-9+]', '', name)
    aliases = {'tvnz1':'tvnzone','tvnz2':'tvnztwo','tvone':'tvnzone','tv2':'tvnztwo',
               'tv3':'three','maoritelevision':'maoritv','whakaatamaori':'maoritv'}
    name = re.sub(r'^skysports?nz(?=\d|pl|select|premierleague)', 'skysport',name)
    if name in {'skysportpl','skysportpremierleague','skysport8premierleague','skysport8pl',
                'skysportpremierleague8','skysport8epl','skysport8prem','skysport8premier'}:
        name='skysport8'
    return aliases.get(name,name)


def nz_candidate(visible, streams, now):
    targets = defaultdict(set)
    for sid, item in visible.items():
        if sid in streams and str(item.get('category_id'))=='1':
            label = nz_label(item['name'])
            if label:
                targets[label].add(streams[sid])
    if not targets:
        return {}
    for gid, name in zip(FREEVIEW.values(),['tvnzone','tvnztwo','three','maoritv','tereo']):
        targets[name].add(gid)
    out = {}
    with tempfile.TemporaryDirectory() as cache:
        for region in ['freeview','sky']:
            try:
                source = dict(id=region,url='https://nzxmltv.com/'+region+'/guide-static.xml.gz')
                path, status = fetch(source, Path(cache), refresh=True, max_mb=40)
                if status != 'downloaded':
                    print('WEEK_NZ_FETCH_FAILED',region,flush=True)
                    continue
                byname = defaultdict(set)
                with open_guide(path) as f:
                    for _,el in ET.iterparse(f):
                        if el.tag=='channel':
                            for name in el.findall('display-name'):
                                byname[nz_label(name.text or '')].add(el.attrib['id'])
                            el.clear()
                        elif el.tag=='programme':
                            break
                print('WEEK_NZ_SPORT_NAMES',json.dumps(sorted(k for k in byname if k.startswith('skysport'))),flush=True)
                pairs = {name:next(iter(byname[name])) for name in targets if len(byname[name])==1}
                rows = read_programmes(path, set(pairs.values()), now, horizon_hours=HOURS)
                for name, source_id in pairs.items():
                    events = rows.get(source_id,[])
                    for gid in targets[name]:
                        if sum(days(events,now)) > sum(days(out.get(gid,[]),now)):
                            out[gid] = events
                print('WEEK_NZ_LINKS',region,json.dumps(sorted(pairs)),flush=True)
            except Exception as error:
                print('WEEK_NZ_UNAVAILABLE',region,type(error).__name__,flush=True)
    return out


REGIONS={'2':'au','3':'uk','4':'uk','5':'us','6':'us','7':'us'}
REGIONAL_FEEDS={
    'au-syd':'https://xmltv.net/xml_files/Sydney.xml',
    'au-mel':'https://xmltv.net/xml_files/Melbourne.xml',
    'us-merged':'https://vcicio.github.io/US-EPG/merged_epg.xml.gz',
    'au-pw':'https://epg.pw/xmltv/epg_AU.xml.gz',
    'us-pw':'https://epg.pw/xmltv/epg_US.xml.gz',
    'uk-pw':'https://epg.pw/xmltv/epg_GB.xml.gz',
    'au-sydney':'https://i.mjh.nz/au/Sydney/epg.xml.gz',
    'uk-sky':'https://raw.githubusercontent.com/Permanently/sky-epg-xmltv/main/guides/london_hd.xml',
    'uk-free':'https://raw.githubusercontent.com/dp247/Freeview-EPG/master/epg.xml',
    'uk-share':'https://epgshare01.online/epgshare01/epg_ripper_UK1.xml.gz',
    'us-share':'https://epgshare01.online/epgshare01/epg_ripper_US2.xml.gz',
    'us-guide':'https://raw.githubusercontent.com/acidjesuz/EPGTalk/master/US_guide.xml.gz',
    'us-local':'https://raw.githubusercontent.com/acidjesuz/EPGTalk/master/US_local_guide.xml.gz',
    'uk-guide':'https://raw.githubusercontent.com/acidjesuz/EPGTalk/master/UK_guide.xml.gz',
    'au-share':'https://epgshare01.online/epgshare01/epg_ripper_AU1.xml.gz',
}
def simplify(name):
    name=re.sub(r'^(?:US[A]?|UK|AU[S]?|GB)\s*[:|\-]\s*','',name.strip(),flags=re.I)
    name=re.sub(r'\b(?:hd|fhd|uhd|sd|raw|1080p|720p|4k)\b','',name.lower())
    return re.sub('[^a-z0-9+]','',name.replace('&','and'))

def market(item, gid, key):
    fixed=REGIONS.get(str(item.get('category_id')))
    if fixed:return fixed
    for label in (gid,key,item.get('epg_channel_id'),item.get('name')):
        m=re.search(r'(?:\.(uk|gb|us|au)$|^(gb|uk|us|usa|au|aus)\s*[:|\-])',str(label),re.I)
        if m:return {'gb':'uk','usa':'us','aus':'au'}.get((m[1] or m[2]).lower(),(m[1] or m[2]).lower())

def aliases(text, region, local=False):
    s=simplify(text)
    out=set()
    if region=='us':
        if local:
            for call in re.findall(r'(?<![A-Z0-9])([KW][A-Z]{2,3})(?:-TV|-DT)?(?![A-Z0-9])',text.upper()):
                if call not in {'WEST','KIDS','WGN','WILD','WWE'}:
                    out.add('call:'+call)
        if local:
            m=re.match(r'^(abc|fox|cbs|nbc|cw|pbs)\d*(atlanta|austin|boston|miami|phoenix|denver|newyork|losangeles|chicago|seattle|houston|dallas|orlando|philadelphia|portland|sandiego|tampa|detroit|lasvegas|nashville|neworleans|baltimore|sanfrancisco|indianapolis|pittsburgh|minneapolis|charlotte|cleveland|cincinnati)(?:[a-z]{2})?(?:[wk][a-z]{2,3})?$',s)
            if m and m[2]!='portland' and m[1]!='pbs':
                out.add('market:'+m[1]+m[2])
        s=re.sub(r'^tv(?=espn|foxsports|disney|nbc|cbs|abc|tnt|nfl|hbo|showtime)', '',s)
    if region=='uk':
        s=re.sub(r'^(?:nowtv|prime)(?=sky|tntsports|eurosport)', '',s)
        s=re.sub(r'^(?:bbcone|bbc1)(?=london$)','bbc1',s)
        s=re.sub(r'^(?:bbctwo)(?=england$|$)','bbc2',s)
        s=re.sub(r'^skysp(?:orts|ort|ts)?(?=main|prem|football|f1|golf|news|cricket|tennis|racing|arena|action|mix|plus|darts)', 'skysports',s)
        s={'skysportsme':'skysportsmainevent','skysportsmain':'skysportsmainevent',
           'skysportspl':'skysportspremierleague','skysportsprem':'skysportspremierleague',
           'skysportsfootb':'skysportsfootball','skysportsfoot':'skysportsfootball',
           'skysportsdarts':'skysportsdarts','bbconelon':'bbc1london',
           'bbc2england':'bbc2','skycinemaprem':'skycinemapremiere','skypremiere':'skycinemapremiere',
           'skyshowcaseuk':'skyshowcase','bbcthree':'bbc3','bbcfour':'bbc4','channel5':'5uk','skyspmainevent':'skysportsmainevent',
           'skyspfootball':'skysportsfootball','skysppremierleague':'skysportspremierleague',
           'skyspgolf':'skysportsgolf','skyspaction':'skysportsaction','skyspf1':'skysportsf1',
           'skyspcricket':'skysportscricket','skyspnews':'skysportsnews'}.get(s,s)
    if region=='au':
        s=re.sub(r'^channel(7|9|10)',r'\1',s)
        s=re.sub(r'^seven(?=sydney|melbourne|mate|flix|two|$)','7',s)
        s=re.sub(r'^nine(?=sydney|melbourne|gem|life|go|$)','9',s)
        s=re.sub(r'^ten(?=sydney|melbourne|bold|peach|$)','10',s)
        s=s.replace('7two','72').replace('abcnews24','abcnews')
        if s.startswith(('abc','sbs','7','9','10','nitv')):
            s=re.sub(r'(nsw|vic)australia$',r'\1',s)
            s=re.sub(r'nsw$', 'sydney',s)
            s=re.sub(r'vic$', 'melbourne',s)
            s=re.sub(r'^abctv(?=melbourne|sydney)','abc',s)
    if (len(s)>=3 and not s.isdigit() and s not in ('abc','nbc','fox','cbs','seven','nine','ten','bbc','itv','pbs')) or (region=='us' and s in ('fx','e+')):
        out.add(s)
    return out


def bridge(primary, donor, now):
    """Use whole programmes across a gap only if both cutovers are clean."""
    ordered = sorted(primary, key=lambda x:x[:2])
    end = now + timedelta(hours=48)
    if not ordered or min(days(ordered, now)[:2]) == DAY:
        return primary
    runs = []
    for entry in sorted(donor, key=lambda x:x[:2]):
        if not runs or runs[-1][-1][1] != entry[0]:
            runs.append([])
        runs[-1].append(entry)
    for run in runs:
        if run[-1][1]<=now or run[0][0]>=end:
            continue
        starts = {a for a,b,_ in ordered}
        stops = {b for a,b,_ in ordered}
        left = next((i for i,(a,b,_) in enumerate(run)
                     if a<=ordered[0][0] or a in stops or a in starts),None)
        right = next((i for i in reversed(range(len(run)))
                      if run[i][1]>=ordered[-1][1] or run[i][1] in starts or run[i][1] in stops),None)
        if left is None or right is None or left>right:
            continue
        lo,hi = run[left][0],run[right][1]
        old = [x for x in ordered if x[0]<hi and x[1]>lo]
        if any(a<lo or b>hi for a,b,_ in old):
            continue
        new = run[left:right+1]
        # Reject a replacement when matching slots disagree about the show.
        titles = {(a,b):simplify(ET.fromstring(x).findtext('title') or '') for a,b,x in old}
        if any((a,b) in titles and titles[a,b]!=simplify(ET.fromstring(x).findtext('title') or '') for a,b,x in new):
            continue
        result = [x for x in ordered if x[1]<=lo] + new + [x for x in ordered if x[0]>=hi]
        if (sum(days(result,now)[:2])>sum(days(ordered,now)[:2]) and
            all(x or not y for x,y in zip(best_program_quality(result,now),best_program_quality(ordered,now)))):
            ordered=result
    return ordered


def extra_labels(title, region):
    raw = re.sub(r'\.(?:gb|uk|us|au)$','',title,flags=re.I)
    name = re.sub(r'(?<=[a-z0-9])(?:[uf]?hd|1080p|720p)$','',simplify(raw))
    name = re.sub(r'(?:hevc|h265|h264)$','',name)
    if region=='au':
        name = re.sub(r'^9now(?=9(?:gem|go|life|rush))','',name)
    if region=='us':
        name = re.sub(r'^tv(?=aande|comedytv|destinationamerica|freeform|fxx|logo|newsnation|starttv|tbs|trutv|tvland|ovation|own|cowboychannel|outdoorchannel|pursuitchannel|fandueltv|nesnplus|starzencore|babyfirst|teennick|cookingchannel|travelchannel|wetv)','',name)
        name = {'thecowboychannel':'cowboychannel','reelzchannel':'reelz','americanheroeschannel':'americaheroes','thedesignnetwork':'designnetwork','dabltv':'dabl','babyfirsttv':'babyfirst','primespeedsport1':'speedsport1','turnerclassicmovieswest':'tcmwest'}.get(name,name)
    if region=='uk':
        name = {'skypremiere+1':'skycinemapremiere+1','nowtvskyaction':'skycinemaaction','skysppl':'skysportspremierleague','skysportspl':'skysportspremierleague','skysppremierleague':'skysportspremierleague','skyspremierleague':'skysportspremierleague','nationalgeo':'nationalgeographic','natgeowild':'nationalgeographicwild','natgeo+1':'nationalgeographic+1','tvnatgeowild':'nationalgeographicwild','comedycentxtra+1':'comedycentralextra+1','greattvchannel+1':'greattv+1','crimeandinvestigation+1':'crimeinvestigation+1'}.get(name,name)
    name = re.sub(r'^(?:nowtv|prime|tv)(?=sky|tntsports|espn|discovery|nickelodeon|foxsports|disney|natgeo|cartoonnetwork)', '', name)
    if region=='us':
        name={'foxsports1':'fs1','foxsports2':'fs2','nationalgeographic':'natgeo','nationalgeographicwild':'natgeowild','espnnews':'espnews','discoverychannel':'discovery','bigtennetwork':'btn','turnerclassicmovies':'tcm'}.get(name,name)
    if region=='uk':
        name={'skysportsplus':'skysports+','skysp+':'skysports+','skysportsformula1':'skysportsf1','skysportsracing':'skysportsracing','natgeo':'nationalgeographic','skyshowcaseuk':'skyshowcase'}.get(name,name)
    return aliases(name,region)-{'kids','sports','movie','movies','live','plus','network'}

def regional(visible, streams, winners, now):
    from collections import Counter
    labels=defaultdict(lambda:defaultdict(set))
    extra=defaultdict(lambda:defaultdict(set))
    for sid,item in visible.items():
        cat=str(item.get('category_id'))
        if cat not in '2 3 4 5 6 7 8 10 11 12 13 14 15 16 24'.split():continue
        gid=streams.get(sid)
        key=winners.get(gid,('',None))[1]
        region=market(item,gid,key)
        if not region:continue
        for token in [item['name'],gid,key,item.get('epg_channel_id')]:
            if not token:continue
            if token!=item['name'] and not re.search(r'\.(?:uk|gb|au|us)$',token,re.I):continue
            raw=re.sub(r'\.(uk|us|au|gb)$','',token,flags=re.I)
            if gid and cat!='7':
                if region=='uk' and simplify(item['name']).startswith(('nowhk','astro','bein','supersport','premiersports1ireland','premiersports2ireland')):continue
                for label in extra_labels(raw,region):
                    extra[region][label].add(sid)
            for label in aliases(raw,region,cat=='7'):
                labels[region][label].add(sid)
    if not labels:return {}
    def one(name):
        region=name[:2]
        with tempfile.TemporaryDirectory() as tmp:
            path,status=fetch(dict(id=name,url=REGIONAL_FEEDS[name]),Path(tmp),refresh=True,max_mb=180)
            if status!='downloaded':
                print('WORLD_FAIL',name,'download',flush=True)
                return {}
            byname=defaultdict(set)
            alt=defaultdict(set)
            try:
                with open_guide(path) as f:
                    for _,el in ET.iterparse(f):
                        if el.tag=='programme':break
                        if el.tag!='channel':continue
                        cid=el.get('id','')
                        for title in [e.text for e in el.findall('display-name')]+[re.sub(r'\.(uk|us|au|gb)$','',cid,flags=re.I)]:
                            if not title:continue
                            for label in extra_labels(title,region):
                                alt[label].add(cid)
                            for label in aliases(title,region,True):
                                byname[label].add(cid)
                            if name in ('au-syd','au-mel','au-sydney'):
                                location='melbourne' if name=='au-mel' else 'sydney'
                                if not re.search('sydney|melbourne|nsw|vic$',simplify(title)):
                                    for label in extra_labels(title+location,'au'):
                                        alt[label].add(cid)
                                for label in aliases(title+location,'au'):
                                    byname[label].add(cid)
                        el.clear()
                matches=defaultdict(set)
                if name in ('au-syd','uk-sky','us-local','us-guide'):
                    print('WORLD_HINT',name,json.dumps([x[:26] for x in byname if x.startswith(('sky','espn','bbc','fox','abc','7','9','10','w','k','sbs'))][:32]),flush=True)
                for label,sids in labels[region].items():
                    if len(byname.get(label,()))!=1:continue
                    for sid in sids:
                        if label.startswith(('call:','market:')) and str(visible[sid]['category_id'])!='7':continue
                        matches[sid].update(byname[label])
                pairs={s:next(iter(ids)) for s,ids in matches.items() if len(ids)==1}
                other=defaultdict(set)
                for label,sids in extra[region].items():
                    for sid in sids:
                        if len(matches.get(sid,()))<=1:other[sid].update(alt.get(label,()))
                pairs.update({('extra',sid):next(iter(ids)) for sid,ids in other.items() if len(ids)==1 and not matches.get(sid)})
                data=read_programmes(path,set(pairs.values()),now,horizon_hours=HOURS)
                stops=[(max(b for a,b,x in rows)-now).total_seconds()/3600 for rows in data.values() if rows]
                print('WORLD_HORIZON',name,len(stops),sum(x>=168 for x in stops),round(max(stops,default=0),1),flush=True)
                print('WORLD_FEED',name,len(byname),len(pairs),len(data),sum(min(days(rows,now))==DAY for rows in data.values()),flush=True)
                return {s:data[k] for s,k in pairs.items() if data.get(k)}
            except Exception as e:
                print('WORLD_FAIL',name,type(e).__name__,flush=True)
                return {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        return dict(zip(REGIONAL_FEEDS,pool.map(one,REGIONAL_FEEDS)))


def improve(primary,other,now):
    combo = merge_schedule(primary,other)
    swapped = merge_schedule(other,primary)
    a, b = days(combo,now),days(swapped,now)
    def score(x):
        return (sum(x[:2]), x[0], sum(x))
    if (score(b)>score(a) and all(x>=y for x,y in zip(b,a)) and
        all(x or not y for x,y in zip(best_program_quality(swapped,now),best_program_quality(combo,now)))):
        return swapped
    return combo


def add_regional(visible,streams,winners,previous,schedules,now,extended):
    feeds=regional(visible,streams,winners,now)
    used=defaultdict(int)
    for name,results in feeds.items():
        for sid,rows in results.items():
            if isinstance(sid,tuple):continue
            gid=streams.get(sid)
            if not gid:continue
            old=schedules[gid]
            better=improve(old,rows,now)
            if sum(days(better,now))>sum(days(old,now)):
                schedules[gid]=better
                used[name]+=1
                extended.add(gid)
    print('MATCH_BASE',json.dumps(coverage48(visible,streams,schedules,now)),flush=True)
    for name,results in feeds.items():
        for token,rows in results.items():
            if not isinstance(token,tuple):continue
            sid=token[1]
            gid=streams[sid]
            old=schedules[gid]
            better=improve(old,rows,now)
            if sum(days(better,now)[:2])>sum(days(old,now)[:2]):
                print('MATCH_GAIN',name,simplify(visible[sid]['name'])[:28],flush=True)
                schedules[gid]=better
                extended.add(gid)
    for name,results in feeds.items():
        for token,rows in results.items():
            sid=token[1] if isinstance(token,tuple) else token
            gid=streams.get(sid)
            if not gid or gid in FREEVIEW.values():continue
            old=schedules[gid]
            better=bridge(old,rows,now)
            if sum(days(better,now)[:2])>sum(days(old,now)[:2]):
                print('MATCH_BRIDGE',name,simplify(visible[sid]['name'])[:28],flush=True)
                schedules[gid]=better
                extended.add(gid)
    print('WORLD_GAINS' ,json.dumps(used),flush=True)
    groups=defaultdict(lambda:[0]*9)
    examples=defaultdict(list)
    for sid,item in visible.items():
        gid=streams.get(sid)
        c=str(item.get('category_id'))
        row=groups[c]
        a=days(previous.get(gid,[]),now)
        b=days(schedules.get(gid,[]),now)
        row[0]+=1
        row[1]+=int(bool(gid))
        row[2]+=sum(a)
        row[3]+=sum(b)
        row[4]+=int(min(b)==DAY)
        row[5]+=int(b[6]>0)
        row[6]+=int(b[0]==DAY)
        row[7]+=int(not gid and any(sid in data for data in feeds.values()))
        row[8]+=int(sum(b)>0)
        if c in '2 3 4 5 6 7 8 11 13 14 15'.split() and len(examples[c])<7 and min(b)!=DAY:
            examples[c].append([simplify(item['name'])[:32],round(sum(b)/6048)])
    for row in groups.values():
        for i in [2,3]:row[i]=round(row[i]/(6048*row[0]),3)
    print('WORLD_GROUPS',json.dumps(groups),flush=True)
    print('WORLD_GAPS',json.dumps(examples),flush=True)


def build_assets(sources, mappings, catalogue, now, load_events, *,
                 previous=None, visible=None, maintenance=False):
    """Emit a guide only when every approved channel has a genuine schedule."""
    indexed = {source['id']: source for source in sources}
    wanted = defaultdict(set)
    winners = {}
    streams = {}
    display = {}
    for row in mappings:
        guide_id = row['matched_tvg_id']
        channel = catalogue[row['playlist_index']]
        upstream = (row['source'], row['source_id'])
        if channel['epg_channel_id'] != guide_id or winners.setdefault(guide_id, upstream) != upstream:
            raise ValueError('Approved EPG mappings do not agree with the active catalogue')
        stream_id = channel['stream_id']
        if stream_id in streams:
            raise ValueError('Duplicate approved stream mapping')
        streams[stream_id] = guide_id
        display.setdefault(guide_id, row['channel_name'])
        wanted[upstream[0]].add(upstream[1])
    extra = len(FREEVIEW) if previous is not None else 0
    if (len(catalogue), len(streams), len(winners)) != (14_717 + extra, 3_235 + extra, 2_849 + extra):
        raise ValueError('Approved catalogue or mapping count changed')

    # Compare exact, country-qualified XMLTV identifiers only in the isolated audit.
    probe = bool(os.environ.get('LTV_WEEK_AUDIT'))
    keys = {}
    if probe:
        for gid, (_, key) in winners.items():
            keys[gid] = {k for k in (gid, key) if re.fullmatch(
                r'[A-Za-z0-9_.+:-]{2,100}\.(?:us|uk|gb|au|nz|ca)', k, re.I)}
        common = set().union(*keys.values())
        for name, url in (
            ('sample-us', 'https://raw.githubusercontent.com/acidjesuz/EPGTalk/master/US_guide.xml.gz'),
            ('sample-uk', 'https://raw.githubusercontent.com/acidjesuz/EPGTalk/master/UK_guide.xml.gz'),
            ('sample-nz', 'https://epgshare01.online/epgshare01/epg_ripper_NZ1.xml.gz'),
            ('sample-au', 'https://epgshare01.online/epgshare01/epg_ripper_AU1.xml.gz')):
            if url not in REGIONAL_FEEDS.values() and not any(src.get('url') == url for src in indexed.values()):
                indexed[name] = dict(id=name, url=url, max_mb=150)
                wanted[name] = set()
        for ids in wanted.values():
            ids.update(common)
        print('WEEK_ELIGIBLE', len(common), flush=True)

    def load(ident):
        try:
            return load_events(indexed[ident], wanted[ident])
        except Exception as error:
            if previous is None:
                raise
            print('GUIDE_SOURCE_UNAVAILABLE', ident, type(error).__name__, flush=True)
            return {}

    with ThreadPoolExecutor(max_workers=6) as pool:
        events = dict(zip(wanted, pool.map(load, wanted)))
    nz = nz_candidate(visible,streams,now) if probe and visible else {}
    schedules = {}
    supplement = defaultdict(int)
    visible_gids = {g for sid,g in streams.items() if visible and sid in visible}
    extended = set()
    for guide_id, (source, ident) in winners.items():
        fresh = events[source].get(ident, [])
        if previous is not None:
            old = previous.get(guide_id, [])
            fresh = merge_schedule(fresh, old)
            if any(a>b for a,b in zip(days(old, now),days(fresh, now))):
                fresh = merge_schedule(old, fresh)
            old_quality = best_program_quality(old, now)
            new_quality = best_program_quality(fresh, now)
            # A source outage or narrower horizon must not displace usable live data.
            fresh_end = max((stop for _, stop, _ in fresh), default=now)
            old_end = max((stop for _, stop, _ in old), default=now)
            if (any(before and not after for before, after in zip(old_quality, new_quality))
                    or new_quality == old_quality and fresh_end < old_end):
                fresh = merge_schedule(old, fresh)
            elif fresh_end > old_end and any(new_quality):
                extended.add(guide_id)
        if probe and guide_id in visible_gids and guide_id not in FREEVIEW.values():
            for donor in sorted(events):
                if donor == source:
                    continue
                for key in sorted(keys[guide_id]):
                    alt = events[donor].get(key)
                    if not alt:
                        continue
                    merged = improve(fresh, alt, now)
                    if sum(days(merged, now)) > sum(days(fresh, now)):
                        fresh = merged
                        supplement[donor] += 1
                        extended.add(guide_id)
        if guide_id in nz:
            other = merge_schedule(nz[guide_id], fresh)
            if (sum(days(other,now)) > sum(days(fresh,now)) and
                    all(a>=b for a,b in zip(days(other,now),days(fresh,now))) and
                    all(a or not b for a,b in zip(best_program_quality(other,now),best_program_quality(fresh,now)))):
                fresh = other
                supplement['nz-verified-label'] += 1
                extended.add(guide_id)
        schedules[guide_id] = fresh
    if probe:
        if previous is not None:
            add_regional(visible,streams,winners,previous,schedules,now,extended)
        print('WEEK_EXACT_BACKFILL', json.dumps(supplement),flush=True)
    missing = sum(
        not any(best_program_quality(entries, now)) for entries in schedules.values()
    )
    if missing and previous is None:
        raise RuntimeError(f'{missing} approved guide IDs lack current or upcoming schedules; keeping the active guide')
    if previous is not None:
        regressed, improved = audit(visible, streams, previous, schedules, now, winners)
        extended.update(improved)
        if regressed:
            raise RuntimeError('Seven-day coverage regression')
        before = {sid: best_program_quality(previous.get(gid, []), now)
                  for sid, gid in streams.items() if sid in visible}
        after = {sid: best_program_quality(schedules[streams[sid]], now) for sid in before}
        lost = sum(any(a and not b for a, b in zip(before[sid], after[sid])) for sid in before)
        current_before = sum(quality[0] for quality in before.values())
        current_after = sum(quality[0] for quality in after.values())
        print('EPG_RECOVERY_COVERAGE', json.dumps({
            'current_before': current_before, 'current_after': current_after,
            'next_12h_before': sum(quality[1] for quality in before.values()),
            'next_12h_after': sum(quality[1] for quality in after.values()),
            'visible_regressions': lost, 'source_ids_without_near_term_programmes': missing,
        }), flush=True)
        if lost or (not maintenance and current_after <= current_before):
            raise RuntimeError('Recovery did not improve coverage without regression')
        if maintenance:
            upcoming_after = sum(quality[1] for quality in after.values())
            if not after:
                raise RuntimeError('No approved visible EPG mappings; keeping the active guide')
            below_floor = current_after * 100 < len(after) * 95 or upcoming_after * 100 < len(after) * 95
            if below_floor:
                upcoming_before = sum(quality[1] for quality in before.values())
                # A degraded guide must not become frozen when a source fails.
                # Keep the 95% target; publish only an improving recovery when already below it.
                already_degraded = current_before * 100 < len(before) * 95 or upcoming_before * 100 < len(before) * 95
                improving = (current_after >= current_before and upcoming_after >= upcoming_before
                             and (current_after > current_before or upcoming_after > upcoming_before
                                  or any(streams[sid] in extended for sid in before)))
                if not (already_degraded and improving):
                    raise RuntimeError('Scheduled candidate is below the mapped-channel coverage floor without recovery gains')
                print('EPG_DEGRADED_RECOVERY', json.dumps({
                    'current_before': current_before, 'current_after': current_after,
                    'next_12h_before': upcoming_before, 'next_12h_after': upcoming_after,
                    'mapped_visible': len(after), 'visible_regressions': lost,
                }), flush=True)
            if not all(after.get(sid) == (True, True) for sid in FREEVIEW):
                raise RuntimeError('Scheduled candidate is missing a protected Freeview listing')
            gained = any(before[sid] != after[sid] or streams[sid] in extended for sid in before)
            print('EPG_SCHEDULE_FRESHNESS', json.dumps({
                'mapped_visible': len(after), 'visible_schedules_extended': sum(
                    streams[sid] in extended for sid in after), 'will_publish': gained,
            }), flush=True)
            if not gained and not os.environ.get('LTV_WEEK_AUDIT'):
                return {}, 0

    import io
    buffer = io.BytesIO()
    writer = gzip.GzipFile(fileobj=buffer, mode='wb', compresslevel=6, mtime=0)
    writer.write(b'<?xml version="1.0" encoding="utf-8"?><tv generator-info-name="Lounge TV verified EPG">')
    for guide_id, name in display.items():
        channel = ET.Element('channel', {'id': guide_id})
        ET.SubElement(channel, 'display-name').text = name
        writer.write(ET.tostring(channel, encoding="utf-8"))
    short = {}
    count = 0
    utc_format = '%Y-%m-%d %H:%M:%S'
    for guide_id, entries in schedules.items():
        listings = []
        seen = set()
        rows = sorted(entries, key=lambda row: (row[0], row[1]))
        for start, stop, xml in rows:
            programme = ET.fromstring(xml)
            title = programme.findtext('title')
            identity = (start, stop, title)
            if identity in seen:
                continue
            seen.add(identity)
            programme.set('channel', guide_id)
            writer.write(ET.tostring(programme, encoding="utf-8"))
            count += 1
            if stop <= now or len(listings) >= 60:
                continue
            desc = programme.findtext('desc') or ''
            listings.append({
                'id': str(len(listings) + 1), 'epg_id': guide_id,
                'title': base64.b64encode(title.encode()).decode(),
                'description': base64.b64encode(desc.encode()).decode(),
                'start': start.strftime(utc_format), 'end': stop.strftime(utc_format),
                'start_timestamp': int(start.timestamp()), 'stop_timestamp': int(stop.timestamp()),
                'has_archive': 0,
            })
        short[guide_id] = gzip.compress(json.dumps({'epg_listings': listings}, separators=(',', ':')).encode(), mtime=0)
    writer.write(b'</tv>')
    writer.close()
    assets = {
        'epg/guide.xml.gz': buffer.getvalue(),
        **{f'epg/short/{stream_id}.json': short[guide_id] for stream_id, guide_id in streams.items()},
    }
    return assets, count


def compile_current(client, now, bucket=BUCKET, *, recover=False, maintenance=False):
    def get(key):
        result = client.get_object(Bucket=bucket, Key=key)
        with result['Body'] as body:
            return json.load(body), result['ETag']

    current, etag = get('current.json')
    catalogue_release = current['release']
    epg_release = current.get('epg_release', catalogue_release)
    if not RELEASE_ID.fullmatch(catalogue_release) or not RELEASE_ID.fullmatch(epg_release):
        raise ValueError('Invalid active R2 release pointer')
    sources, _ = get(f'{INPUTS}/Accepted_Sources.json')
    mappings, _ = get(f'{INPUTS}/LoungeTV_EPG_Mappings.json')
    catalogue, _ = get(f'releases/{catalogue_release}/catalog/live_all.json')
    visible = {row['stream_id']: row for row in catalogue}
    if os.environ.get('LTV_WEEK_AUDIT'):
        groups, _ = get(f'releases/{catalogue_release}/catalog/live_categories.json')
        print('WEEK_CATEGORIES',json.dumps({str(x['category_id']):x['category_name'] for x in groups}),flush=True)
    if bucket == PRODUCTION_BUCKET:
        original, _ = get(f'{INPUTS}/catalogue-index-baseline.json')
        approved_guides = {
            original[item['playlist_index']]['stream_id']: item['matched_tvg_id']
            for item in mappings['items']
        }
        if any(row['stream_id'] in approved_guides and
               row['epg_channel_id'] != approved_guides[row['stream_id']] for row in catalogue):
            raise ValueError('Approved EPG mappings do not agree with the visible production catalogue')
        catalogue = original
    with tempfile.TemporaryDirectory() as cache_dir:
        previous = None
        if recover:
            if bucket != PRODUCTION_BUCKET:
                raise ValueError('Recovery must target the production bucket')
            approved_guides = {row['matched_tvg_id'] for row in mappings['items']} | set(FREEVIEW.values())
            previous_path = Path(cache_dir) / 'previous.xml.gz'
            with client.get_object(Bucket=bucket, Key=f'releases/{epg_release}/epg/guide.xml.gz')['Body'] as body:
                previous_path.write_bytes(body.read())
            previous = read_programmes(previous_path, approved_guides, now, horizon_hours=HOURS)
            new_catalogue = list(catalogue)
            new_mappings = list(mappings['items'])
            for stream_id, guide_id in FREEVIEW.items():
                row = visible.get(stream_id)
                if not row or row['epg_channel_id'] != guide_id:
                    raise ValueError(f'Visible Freeview mapping changed for stream {stream_id}')
                new_mappings.append({'playlist_index': len(new_catalogue), 'channel_name': row['name'],
                    'matched_tvg_id': guide_id, 'source': FREEVIEW_SOURCE['id'], 'source_id': guide_id})
                new_catalogue.append(row)
            catalogue = new_catalogue
            mappings = {'items': new_mappings}
            sources = {'sources': [*sources['sources'], FREEVIEW_SOURCE]}
        assets, count = build_assets(
            sources['sources'], mappings['items'], catalogue, now,
            lambda source, wanted: download_events(source, wanted, Path(cache_dir), now),
            previous=previous, visible=visible, maintenance=maintenance,
        )
    return current, etag, assets, count


SCHEDULED_RELEASE = re.compile(r'vepg-auto-\d+-\d+\Z')
RETENTION = timedelta(days=7)


def remove_old_scheduled_assets(client, bucket, now, active, previous, active_etag):
    """Keep the live guide and its rollback indefinitely; age out only our own retired assets."""
    pages = client.get_paginator('list_objects_v2').paginate(Bucket=bucket, Prefix='releases/vepg-auto-')
    candidates = []
    for page in pages:
        for obj in page.get('Contents', []):
            _, release, path = obj['Key'].split('/', 2)
            if (SCHEDULED_RELEASE.fullmatch(release) and path.startswith('epg/')
                    and release not in {active, previous} and obj['LastModified'] < now - RETENTION):
                candidates.append({'Key': obj['Key']})
    if candidates:
        current = client.get_object(Bucket=bucket, Key='current.json')
        current['Body'].close()
        if current['ETag'] != active_etag:
            raise RuntimeError('Live guide changed before scheduled archive maintenance')
        for i in range(0, len(candidates), 1000):
            result = client.delete_objects(Bucket=bucket, Delete={'Objects': candidates[i:i+1000], 'Quiet': True})
            if result.get('Errors'):
                raise RuntimeError('Could not remove expired scheduled guide assets')
        print('EPG_RETIRED_ASSETS_PRUNED', len(candidates), flush=True)


def publish(client, now, bucket=BUCKET, *, recover=False, dry_run=False, maintenance=False):
    if not dry_run:
        raise RuntimeError('48-hour audit build is read only')
    current, etag, assets, count = compile_current(client, now, bucket, recover=recover, maintenance=maintenance)
    catalogue_release = current['release']
    epg_release = current.get('epg_release', catalogue_release)
    if not assets:
        print('EPG_SCHEDULE_VERIFIED_NO_CHANGE', epg_release, flush=True)
        return
    if dry_run:
        size = sum(map(len, assets.values()))
        print('WEEK_STORAGE', json.dumps(dict(release_bytes=size, guide_bytes=len(assets['epg/guide.xml.gz']),
              worst_case_30_releases=size*30, exceeds_budget=size*30>MAX_REFRESH_BYTES)), flush=True)
        print('EPG_RECOVERY_STAGED', json.dumps({'catalogue': catalogue_release, 'active_guide': epg_release,
              'streams': len(assets) - 1, 'programmes': count}), flush=True)
        return
    if maintenance:
        remove_old_scheduled_assets(client, bucket, now, epg_release, current.get('previous_epg_release'), etag)
    prior_usage = sum(
        obj['Size']
        for page in client.get_paginator('list_objects_v2').paginate(Bucket=bucket, Prefix='releases/vepg-')
        for obj in page.get('Contents', [])
    )
    if prior_usage + sum(map(len, assets.values())) > MAX_REFRESH_BYTES:
        raise RuntimeError('Guide storage budget reached; keeping the active guide')
    run_id = os.environ['GITHUB_RUN_ID']
    attempt = os.environ['GITHUB_RUN_ATTEMPT']
    if not run_id.isdigit() or not attempt.isdigit():
        raise ValueError('Invalid CI release identifier')
    release = f'vepg-{"auto-" if maintenance else ""}{run_id}-{attempt}'
    def upload(item):
        path, raw = item
        params = {'ContentType': 'application/gzip'}
        if path.endswith('.json'):
            params = {'ContentType': 'application/json', 'ContentEncoding': 'gzip'}
        client.put_object(Bucket=bucket, Key=f'releases/{release}/{path}',
                          Body=raw, IfNoneMatch='*', **params)
    with ThreadPoolExecutor(max_workers=16) as pool:
        for _ in pool.map(upload, assets.items()):
            pass
    if recover:
        prefix = f'releases/{release}/'
        stored = {obj['Key'].removeprefix(prefix): obj['Size']
                  for page in client.get_paginator('list_objects_v2').paginate(Bucket=bucket, Prefix=prefix)
                  for obj in page.get('Contents', [])}
        if stored != {name: len(raw) for name, raw in assets.items()}:
            raise RuntimeError('Staged guide assets do not match the expected inventory')
    updated = {
        **current,
        'release': catalogue_release,
        'epg_release': release,
        'previous_epg_release': epg_release,
    }
    client.put_object(Bucket=bucket, Key='current.json', Body=json.dumps(updated).encode(),
                      ContentType='application/json', CacheControl='no-store', IfMatch=etag)
    if recover:
        with client.get_object(Bucket=bucket, Key='current.json')['Body'] as body:
            if json.load(body) != updated:
                raise RuntimeError('The live EPG pointer did not match the staged release')
    print(json.dumps({'epg_release': release, 'streams': len(assets) - 1, 'programmes': count}))


if __name__ == '__main__':
    import boto3
    from botocore.config import Config

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--recover-production', action='store_true')
    parser.add_argument('--scheduled-production', action='store_true')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    account = os.environ['R2_ACCOUNT_ID']
    if not re.fullmatch(r'[a-f0-9]{32}', account):
        raise ValueError('Invalid Cloudflare account ID')
    r2 = boto3.client(
        's3', endpoint_url=f'https://{account}.r2.cloudflarestorage.com', region_name='auto',
        aws_access_key_id=os.environ['R2_ACCESS_KEY_ID'], aws_secret_access_key=os.environ['R2_SECRET_ACCESS_KEY'],
        config=Config(max_pool_connections=20, retries={'mode': 'standard', 'max_attempts': 8}),
    )
    bucket = os.environ.get('LTV_XTREAM_R2_BUCKET', BUCKET)
    if bucket not in (BUCKET, PRODUCTION_BUCKET):
        raise ValueError('Invalid Xtream R2 bucket')
    if args.scheduled_production and bucket != PRODUCTION_BUCKET:
        raise ValueError('Scheduled refresh must target the production bucket')
    publish(r2, datetime.now(timezone.utc), bucket, recover=args.recover_production or args.scheduled_production,
            dry_run=args.dry_run, maintenance=args.scheduled_production)

