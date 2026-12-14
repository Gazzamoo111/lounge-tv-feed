"""Private offline XMLTV acceptance check. Supply a reviewed CSV, never a secret URL."""
import argparse
import csv
import json
from pathlib import Path
from datetime import datetime,timezone
from epg_compiler import read_programmes
from refresh_epg import days,DAY

def score(entries, available, existing, now):
    from collections import defaultdict
    from refresh_epg import improve
    from statistics import mean
    seen=set()
    groups=defaultdict(list)
    for item in entries:
        sid=item['stream_id'].strip()
        if not sid or sid in seen:raise ValueError('missing or duplicate stream ID')
        seen.add(sid)
        old=existing.get(item['current_id'].strip(),[])
        feed=available.get(item['supplier_id'].strip(),[])
        new=improve(old,feed,now)
        measures=days(new,now)
        groups[item['category']].append((sum(days(old,now)),sum(days(feed,now)),sum(measures),
                                           min(measures)==DAY,measures[-1],bool(feed)))
    if not seen:raise ValueError('empty inventory')
    return {name:dict(streams=len(rows),existing_pct=round(mean(a)/6048,2),
                      supplier_pct=round(mean(b)/6048,2),combined_pct=round(mean(c)/6048,2),
                      all_168h=sum(d),day7_pct=round(100*mean(e)/DAY,2),missing=len(rows)-sum(f))
            for name,rows in groups.items() for a,b,c,d,e,f in [list(zip(*rows))]}

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for field in ('inventory','existing','supplier'):parser.add_argument(field,type=Path)
    args=parser.parse_args()
    now=datetime.now(timezone.utc)
    with args.inventory.open(encoding='utf-8-sig',newline='') as src:
        entries=list(csv.DictReader(src))
    def read(path,col):
        return read_programmes(path,{e[col].strip() for e in entries if e[col].strip()},now,horizon_hours=192)
    print(json.dumps(score(entries,read(args.supplier,'supplier_id'),read(args.existing,'current_id'),now),indent=2))
