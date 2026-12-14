"""Read-only catalogue rehearsal. Only aggregate diagnostics leave the runner."""
import json, os, re, argparse
from collections import Counter,defaultdict
from refresh_epg import PRODUCTION_BUCKET, RELEASE_ID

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

def main():
    import boto3
    parser=argparse.ArgumentParser()
    parser.add_argument('--dry-run',action='store_true',required=True)
    parser.parse_args()
    account=os.environ['R2_ACCOUNT_ID']
    if not re.fullmatch('[a-f0-9]{32}',account):raise ValueError('Unexpected account')
    client=boto3.client('s3',endpoint_url=f'https://{account}.r2.cloudflarestorage.com',region_name='auto',
        aws_access_key_id=os.environ['R2_ACCESS_KEY_ID'],aws_secret_access_key=os.environ['R2_SECRET_ACCESS_KEY'])
    def read(key):
        with client.get_object(Bucket=PRODUCTION_BUCKET,Key=key)['Body'] as body:
            return json.load(body)
    release=read('current.json')['release']
    if not RELEASE_ID.fullmatch(release):raise ValueError('Invalid release')
    prefix=f'releases/{release}/catalog/'
    groups=read(prefix+'live_categories.json')
    rows=read(prefix+'live_all.json')
    inspect(groups,rows)
    if read('current.json')['release']!=release:raise ValueError('Catalogue changed during rehearsal')

if __name__=='__main__':main()
