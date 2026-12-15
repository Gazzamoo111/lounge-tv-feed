"""Lounge TV display transformation and guarded release."""
import json, os, re, argparse
from collections import Counter,defaultdict


import tempfile
from pathlib import Path
# Existing category identifiers stay fixed. The API array supplies the menu order.
MENU = {
    '1':'New Zealand', '2':'Australia', '8':'World Sport',
    '4':'UK & Ireland Sport', '6':'US Sport', '11':'Movies',
    '13':'Kids & Family', '3':'UK Entertainment', '5':'US Entertainment',
    '14':'Documentaries & Lifestyle', '7':'US Local TV', '16':'Music',
    '15':'Free Streaming TV', '10':'Streaming Channels', '12':'Movie Streams',
    '17':'Relax', '24':'Holiday TV', '18':'24/7 Movies', '19':'24/7 Series',
    '20':'24/7 Comedy & Reality', '21':'24/7 Drama & Crime',
    '22':'24/7 Streaming', '23':'24/7 Kids & Cartoons', '25':'Live Events & PPV'
}
ICONS='🇳🇿 🇦🇺 🌍 🇬🇧 🇺🇸 🎬 🧸 🇬🇧 🇺🇸 🔎 📡 🎵 📺 📲 🎟️ 🌿 🎄 🍿 📺 😄 🎭 🎞️ 🧩 🏆'.split()
MENU={k:icon+' '+v.replace(' & ', ' and ') for (k,v),icon in zip(MENU.items(),ICONS,strict=True)}
# Reorder only after icons have been bound to category IDs.
kids=MENU.pop('13')
MENU=dict([*list(MENU.items())[:2], ('13',kids), *list(MENU.items())[2:]])
PRIORITY={
    '1':['tvnz 1','tvnz one','tv one','tvnz 2','tvnz two','tv 2','three','tv3','bravo','whakaata maori','maori tv','te reo','duke','tvnz duke','sky open','sky sport'],
    '2':['abc sydney','abc melbourne','abc tv','sbs','channel 7','seven','channel 9','nine','channel 10','ten','fox sports'],
    '3':['bbc one','bbc 1','bbc two','bbc 2','itv1','itv 1','channel 4','channel 5','sky showcase','sky atlantic'],
    '4':['sky sports main event','sky sports premier league','sky sports football','sky sports','tnt sports','premier sports'],
    '5':['abc','cbs','nbc','fox','fx','usa network','tnt','tbs'],
    '6':['espn','espn2','espn 2','fox sports','fs1','fs2','nfl network','nba tv','mlb network','nhl network'],
    '8':['espn','fox sports','bein sports','tnt sports','dazn','supersport','astro','now hk'],
    '11':['sky cinema premiere','sky cinema','hbo','cinemax','showtime','starz','tcm'],
    '13':['disney','nickelodeon','nick jr','cartoon network','cbeebies','cbbc','abc kids'],
    '14':['discovery','national geographic','nat geo','animal planet','history','bbc earth','sky documentaries','sky nature']
}
PRIORITY.update({
 '7':['abc','cbs','nbc','fox','pbs'],'16':['mtv','vevo','stingray','music choice','trace'],
 '15':['pluto tv','samsung tv','roku','tubi','plex','rakuten'],'10':['netflix','disney','prime','hbo','apple'],
 '12':['premiere','new','action','adventure','family','comedy'],'17':['nature','ocean','beach','rain','fireplace'],
 '24':['christmas','holiday','hallmark','santa'],'18':['harry potter','star wars','marvel','james bond','disney','pixar'],
 '19':['the office','friends','game of thrones','breaking bad','the simpsons'],
 '20':['friends','the office','the big bang theory','modern family','the simpsons'],
 '21':['breaking bad','the sopranos','law and order','ncis','csi'],
 '22':['netflix','disney','apple','amazon','hbo'],'23':['bluey','peppa','paw patrol','spongebob','disney','nick']
})
import unicodedata
def key(s):
    return ''.join(x for x in unicodedata.normalize('NFKD',s.casefold()) if not unicodedata.combining(x))
def natural(s):
    return tuple((1,int(x)) if x.isdigit() else (0,x) for x in re.split(r'(\d+)',key(s)))
def parts(name):
    m=re.match(r'^(NZ|AUS?|UK|GB|USA?)\s*[|:]\s*(.+)$',name.strip(),re.I)
    if not m:return '',name.strip()
    return {'USA':'US','AUS':'AU','GB':'UK'}.get(m[1].upper(),m[1].upper()),m[2].strip()
def compact(s):
    return re.sub('[^a-z0-9+]','',key(s))
def destination(c,body):
    v=compact(body)
    if c=='4' and re.match(r'^(?:nowhk|supersports?(?:action|blitz|cricket|events|football|golf|grandstand|liga|maximo|motorsport|play|psl|rugby|tennis|variety)|astro(?:grandstand|premierleague)|(?:uk)?beinsports?(?:au|asia))',v):
        return '8'
    if c=='13' and re.fullmatch('247kids[0-9]+',v):return '23'
    return c
COUNTRY={'1':'NZ','2':'AU','3':'UK','4':'UK','5':'US','6':'US','7':'US'}
def sortable(body,c):
    clean=re.sub(r'^(?:NOW TV|PRIME|TV)\s*[|:]\s*','',body,flags=re.I)
    clean=re.sub(r'\b(?:HEVC|UHD|FHD|HD|SD|RAW|1080p|720p)\b','',clean,flags=re.I).strip()
    clean=re.sub(r'^(?:24/7|247)\s*[|:.-]?\s*','',clean,flags=re.I)
    rank=next((i for i,p in enumerate(PRIORITY.get(c,())) if re.match(re.escape(p)+r'(?:\b|\d)',key(clean))),100)
    if re.fullmatch(r'(?:realityshow|chuchutv|247kids)\d+',compact(clean)):rank=200
    return rank,natural(clean),natural(body)
def compile_lineup(groups,rows):
    # Resolve nested provider prefixes and name collisions before returning any view.
    # Reject cycles. Never allow a second category move or loss of identity.
    initial={x['stream_id']:x for x in rows}
    for attempt in range(5):
        menu,ordered,buckets=one_pass(groups,rows)
        for x in ordered:
            old=initial[x['stream_id']]
            expected=destination(str(old['category_id']),parts(old['name'])[1])
            if str(x['category_id'])!=expected:
                raise ValueError('Unexpected category change')
        if ordered==rows and menu==groups:
            return menu,ordered,buckets
        groups,rows=menu,ordered
    raise ValueError('Unstable labels')

def one_pass(groups,rows):
    g={str(x['category_id']):x for x in groups}
    byid={x['stream_id']:x for x in rows}
    if len(g)!=len(groups) or set(g)!=set(MENU) or len(byid)!=len(rows):
        raise ValueError('Catalogue structure changed')
    menu=[dict(g[c],category_name=name) for c,name in MENU.items()]
    # Country suffixes disambiguate shared brands in the all-channels view.
    shared=Counter(key(parts(x['name'])[1]) for x in rows)
    buckets=defaultdict(list)
    for x in rows:
        c=str(x['category_id'])
        if c not in g:raise ValueError('Orphan channel')
        country,body=parts(x['name'])
        d=destination(c,body)
        name=x['name']
        if c!='25':
            name=re.sub(r'\s+',' ',x['name']).strip()
            if country and country==COUNTRY.get(c) and not parts(body)[0] and (c!=d or shared[key(body)]==1):
                name=re.sub(r'\s+',' ',body).strip()
            elif country:
                name=re.sub(r'\s+',' ',body).strip()+' ('+country+')'
        buckets[d].append(dict(x,name=name,category_id=g[d]['category_id'] if c!=d else x['category_id']))
    ordered=[]
    for c in MENU:
        items=buckets[c]
        if not items:raise ValueError('Empty category')
        if c!='25':
            # Retain original qualifiers where simplifying creates ambiguity.
            collisions=Counter(key(x['name']) for x in items)
            for x in items:
                if collisions[key(x['name'])]>1:x['name']=byid[x['stream_id']]['name']
            items.sort(key=lambda x:sortable(x['name'],c))
        ordered.extend(items)
    if Counter(x['stream_id'] for x in ordered)!=Counter(x['stream_id'] for x in rows):
        raise ValueError('Stream membership changed')
    for x in ordered:
        old=byid[x['stream_id']]
        if not x['name'].strip() or old!=dict(x,name=old['name'],category_id=old['category_id']):
            raise ValueError('Protected field changed')
    if buckets['25']!=[x for x in rows if str(x['category_id'])=='25']:
        raise ValueError('Event schedule changed')
    return menu,ordered,buckets

def inspect(groups,rows):
    menu,ordered,buckets=compile_lineup(groups,rows)
    again=compile_lineup(menu,ordered)
    if again[:2]!=(menu,ordered):
        print('LINE_DRIFT',sum(a!=b for a,b in zip(ordered,again[1])))
        raise ValueError('Second pass changed guide')
    old={x['stream_id']:x for x in rows}
    moves=Counter((str(old[x['stream_id']]['category_id']),str(x['category_id'])) for x in ordered if old[x['stream_id']]['category_id']!=x['category_id'])
    print('LINE_REPEAT',len(ordered)-len({key(x['name'].strip()) for x in ordered}))
    print('LINE_MOVES',sorted(moves.items()))
    print('LINE_TOTAL',len(rows),len(ordered),'renamed',sum(old[x['stream_id']]['name']!=x['name'] for x in ordered))
    for c in MENU:
        items=buckets[c]
        print('LINE_GROUP',c,len(items),len(items)-len({key(x['name'].strip()) for x in items}),sum(not x.get('stream_icon') for x in items))
    # Validate serialised category and full views, with a private rollback snapshot.
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)
        def write(file,value):
            p=path/file
            p.write_text(json.dumps(value,ensure_ascii=False))
            return json.loads(p.read_text())
        rollback=write('before.json',[groups,rows])
        write('live_categories.json',menu)
        rebuilt=[x for c in MENU for x in write('live_'+c+'.json',buckets[c])]
        if rebuilt!=write('live_all.json',ordered) or rollback!=[groups,rows]:
            raise ValueError('Round trip failed')
        print('LINE_CHECKS views=26 rollback=pass protected=pass events=pass repeat=pass')

import html,importlib,sys
def guide_safe(client,bucket,assets,original):
    before=sync.guide_contract(client,bucket,original)
    after=sync.guide_contract(client,bucket,assets)
    for t in json.loads(assets[cleanup.MARKER])['standby']:
        row=t['row']
        if row['stream_id'] in before:
            if not after.get(t['primary']):return False
            after[row['stream_id']]=row['epg_channel_id']
    return after==before

def curate(buckets):
    held=[]
    for c in ('1','4'):
        items=buckets[c]
        byname=defaultdict(list)
        for x in items:byname[compact(x['name'])].append(x)
        def keep(a,b,label,shared=False):
            if not byname[b]:return
            if len(byname[a])!=1 or len(byname[b])!=1:raise ValueError('Unidentified pair')
            primary,alt=byname[a][0],byname[b][0]
            if shared and (not primary.get('epg_channel_id') or primary['epg_channel_id']!=alt.get('epg_channel_id')):return
            if alt.get('epg_channel_id') and not primary.get('epg_channel_id'):raise ValueError('Loss of guide')
            items.remove(alt)
            held.append(dict(primary=primary['stream_id'],row=alt,automatic=False))
            primary['name']=label
        if c=='1':
            for n in range(1,10):
                keep('skysportsnz'+('pl' if n==8 else str(n)),f'skysport{n}fhd',
                     'Sky Sport '+str(n)+(' Premier League' if n==8 else '')+' NZ')
            keep('skysportpopup1fhd','skysportsnzpopup1','Sky Sport Pop Up 1 NZ')
            for x in items:
                if compact(x['name'])=='skysportsnzselect':x['name']='Sky Sport Select NZ'
        else:
            for k in ('action','mix'):
                keep('skysports'+k+'hevcfhd','uknowtvskysports'+k+'fhd','Sky Sports '+k.title()+' UK',True)
            keep('skysportsnewsfhd','skysportsnewshevcfhd','Sky Sports News UK',True)
        items.sort(key=lambda x:sortable(x['name'],c))
    return held

def loop_title(raw):
    # A 24/7 loop is curated by title, never by the live network's guide.
    title=re.sub(r'^(?:UK|US)\s*\|\s*','',raw.strip(),flags=re.I)
    title=re.sub(r'\s*\((?:UK|US)\)$','',title,flags=re.I)
    return re.sub(r'^24/7\s+','',title,flags=re.I).strip()

def display_loops(buckets, marker):
    hidden=[]
    counts=Counter(x.get('stream_icon') for c in map(str,range(18,24)) for x in buckets[c])
    for c in map(str,range(18,24)):
        titles=defaultdict(list)
        for row in buckets[c]:
            raw=row['name']
            if row.get('epg_channel_id') or not re.match(r'^24/7\s+\S',raw,re.I):
                continue
            title=loop_title(raw)
            if title:titles[title.casefold()].append(row)
        for variants in titles.values():
            primary=min(variants,key=lambda r:(not r.get('stream_icon'),counts[r.get('stream_icon')],r['name'].endswith((' (US)',' (UK)')),r['stream_id']))
            title=loop_title(primary['name'])
            for x in variants:
                if x is primary:continue
                buckets[c].remove(x)
                hidden.append(dict(primary=primary['stream_id'],row=x,automatic=False,reason='alternate loop rotation'))
            primary['name']=title
        buckets[c].sort(key=lambda r:sortable(r['name'],c))
    for x in list(buckets['17']):
        name=x['name']
        if name.startswith('###') and 'RELAX' in name and not x.get('stream_icon') and not x.get('epg_channel_id'):
            buckets['17'].remove(x)
            marker.setdefault('section_labels',[]).append(x)
            marker['excluded_ids']=sorted(set(marker['excluded_ids'])|{x['stream_id']})
        elif name.startswith('4K| RELAX '):
            label=re.sub(r'\s+(?:ᵁᴴᴰ\s+)?3840P$','',name[10:]).strip()
            if label and not label.endswith('3840P'):
                x['name']=('Relax '+label if label.isdigit() else label.title())+' (4K)'
    buckets['17'].sort(key=lambda r:(bool(re.match(r'Relax \d+',r['name'])),natural(r['name'])))
    return hidden

def transform(assets):
    groups,rows=[json.loads(assets[k]) for k in (sync.CATEGORIES,sync.LIVE)]
    inspect(groups,rows)
    menu,ordered,buckets=compile_lineup(groups,rows)
    require(all(MENU[str(g['category_id'])]==g['category_name'] for g in groups),'Unknown category label')
    require(len(rows)>=12000 and len(buckets['25'])>=6758 and len(menu)==24,'Unexpected inventory')
    marker=json.loads(assets[cleanup.MARKER])
    require(marker['categories_sha256']==sync.sha(assets[sync.CATEGORIES]),'Unknown category revision')
    previous=marker.get('standby',[])
    require(len(buckets['1'])+sum(str(t['row']['category_id'])=='1' for t in previous)>=26,'NZ inventory missing')
    label_count=len(marker.get('section_labels',[]))
    standby=curate(buckets)+display_loops(buckets,marker)
    labels=len(marker.get('section_labels',[]))-label_count
    require([x for x in rows if str(x['category_id']) in ('1','2','25')]==buckets['1']+buckets['2']+buckets['25'],'Pinned categories changed')
    print('LINE_TOTAL folded',len(standby),'markers',labels,'relax',len(buckets['17']),'loops',sum(len(buckets[str(c)]) for c in range(18,24)))
    marker['standby']=previous+standby
    hidden={t['row']['stream_id'] for t in marker['standby']}
    marker['excluded_ids']=sorted(set(marker['excluded_ids'])|hidden)
    ordered=[x for c in MENU for x in buckets[c]]
    live={x['stream_id'] for x in ordered}
    require(not live & hidden and all(t['primary'] in live for t in marker['standby']),'Standby conflict')
    require(len(ordered)+len(standby)+labels==len(rows) and len(live)==len(ordered),'Lost channel')
    print('LINE_TOTAL visible',len(ordered),'standby',len(hidden),'events',len(buckets['25']),'NZ',len(buckets['1']))
    output=dict(assets)
    output[sync.CATEGORIES]=sync.encode(menu)
    marker['categories_sha256']=sync.sha(output[sync.CATEGORIES])
    output[cleanup.MARKER]=sync.encode(marker)
    output[sync.LIVE]=sync.encode(ordered)
    for cat,items in buckets.items():
        output[f'catalog/by-category/{cat}.json']=sync.encode(items)
    header,*blocks=re.split(rb'(?m)(?=^#EXTINF:)',assets[sync.PLAYLIST])
    routes=re.compile(rb'^\{\{BASE\}\}/live/\{\{USER\}\}/\{\{PASS\}\}/(\d+)\.(?:ts|mpd|m3u8)\r?$',re.M)
    entries={int(routes.search(b)[1]):b for b in blocks}
    require(len(entries)==len(blocks)==len(rows),'Ambiguous playlist routes')
    def block(row):
        first,sep,rest=entries[row['stream_id']].partition(b'\n')
        title=row['name'].encode()
        require(b'\n' not in title and b'\r' not in title,'Invalid label')
        group=html.escape(MENU[str(row['category_id'])],quote=True).encode()
        attr=html.escape(row['name'],quote=True).encode()
        first,n=re.subn(rb'group-title="[^"]*"',lambda _:b'group-title="'+group+b'"',first)
        require(n==1,'Missing playlist category')
        first=re.sub(rb'tvg-name="[^"]*"',lambda _:b'tvg-name="'+attr+b'"',first)
        # Locate the first delimiter outside quoted XMLTV attributes.
        quoted=False
        for i,ch in enumerate(first):
            if ch==34:quoted=not quoted
            if ch==44 and not quoted:
                require(b'group-title="' in first[:i],'Unexpected attribute order')
                return first[:i+1]+title+(b'\r' if first.endswith(b'\r') else b'')+sep+rest
        raise sync.SyncError('No playlist label delimiter')
    output[sync.PLAYLIST]=header+b''.join(block(x) for x in ordered)
    require(output.keys()==assets.keys(),'Asset inventory differs')
    sync.run_builder(output,baselineOnly=True)
    return output

def run(action):
    r=cleanup.client()
    bucket=sync.QA if action=='qa' else sync.PROD
    pointer,etag=sync.active(r,bucket)
    path=Path('cleanup.bundle')
    cipher=cleanup.bundle_cipher()
    release=f'vcat-cleanup-36-{os.environ["GITHUB_RUN_ID"]}-{os.environ["GITHUB_RUN_ATTEMPT"]}'
    if action=='prepare':
        original=sync.catalogue(r,bucket,pointer['release'])
        sync.run_builder(original,baselineOnly=True)
        assets=transform(original)
        require(guide_safe(r,bucket,assets,original),'EPG mismatch')
        groups,streams=sync.provider_inventory()
        def policy(a):
            return sync.approved_production_policy(a,json.loads(a[sync.LIVE]),groups,streams)['groups']
        old,new=policy(original),policy(assets)
        lost=set(old)-set(new)
        print('LINE_POLICY lost',len(lost),'targets',sorted(set(old[k]['target'] for k in lost)))
        require(not lost and len(new)>0,'Supplier group regression')
        data={'baseline':pointer['release'],'assets':{k:v.decode() for k,v in assets.items()}}
        path.write_bytes(cipher.encrypt(sync.encode(data)))
        print('LINE_VALIDATED',len(assets),sync.sha(assets[sync.LIVE]))
        return
    data=json.loads(cipher.decrypt(path.read_bytes()))
    assets={k:v.encode() for k,v in data['assets'].items()}
    sync.run_builder(assets,baselineOnly=True)
    manifest={'parent':pointer['release'],'production_baseline':data['baseline'],
              'assets':{k:sync.sha(v) for k,v in assets.items()}}
    if action=='publish':
        require(os.environ['GITHUB_REF']=='refs/heads/main','Main branch required')
        require(data['baseline']==pointer['release'],'Production changed during QA')
        original=sync.catalogue(r,bucket,pointer['release'])
        require(transform(original)==assets,'Production candidate drift')
        require(guide_safe(r,bucket,assets,original),'EPG changed')
        rollback=release+'-rollback'
        sync.stage(r,bucket,rollback,original,{'parent':pointer['release'],'assets':{k:sync.sha(v) for k,v in original.items()}})
        require(sync.catalogue(r,bucket,rollback)==original,'Rollback snapshot mismatch')
        manifest['rollback_snapshot']=rollback
    else:
        require(action=='qa','Invalid action')
    sync.stage(r,bucket,release,assets,manifest)
    require(sync.catalogue(r,bucket,release)==assets,'Readback failed')
    print('LINE_STAGED',action,release,len(assets))
    if action=='publish':
        try:
            sync.switch(r,bucket,pointer,etag,release)
            live,_=sync.active(r,bucket)
            require(live['release']==release and sync.catalogue(r,bucket,live['release'])==assets,'Active mismatch')
            print('LINE_LIVE',release,rollback,live.get('epg_release'),flush=True)
        except Exception:
            current,tag=sync.active(r,bucket)
            if current['release']==release:sync.rollback(r,bucket,current,tag,release)
            raise
if __name__=='__main__':
    cleanup=importlib.import_module('catalogue-cleanup')
    sync=cleanup.sync
    require=sync.require
    try:
        run(sys.argv[1])
    except Exception as exc:
        print('LINE_FAILED',type(exc).__name__,str(exc)[:100] if isinstance(exc,sync.SyncError) else '',flush=True)
        sys.exit(1)
