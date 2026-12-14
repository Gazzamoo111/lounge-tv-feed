"""Render a per-category review table from an international dry-run log."""
import json,sys
def review(lines):
    records={}
    for line in lines:
        for label in ['WORLD_GROUPS','WEEK_CATEGORIES','WEEK_COMPARE']:
            if label+' {' in line:
                records[label]=json.loads(line.split(label+' ',1)[1])
    print('|Category|Streams|Mapped|Hours covered before|Hours covered in QA|Full 168h|Any on day 7|Full first day|Unlinked leads|Any this week|')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    groups=records['WORLD_GROUPS']
    for k in sorted(groups,key=int):
        n,m,a,b,f,d,c,l,w=groups[k]
        name=records['WEEK_CATEGORIES'][k].replace('|','/')
        print(f'|{name}|{n}|{m}|{a:.2f}%|{b:.2f}%|{f}|{d}|{c}|{l}|{w}|')
    print()
    print('All rates include unmapped streams. Unlinked leads are possible name matches with no approved link. No listing accuracy is inferred from duration.')
    print('Streams with reduced coverage on one or more days:',records['WEEK_COMPARE']['regressed_streams'])
if __name__=='__main__':review(sys.stdin)
