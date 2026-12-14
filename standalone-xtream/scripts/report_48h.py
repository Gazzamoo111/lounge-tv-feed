"""Generate the 48-hour scorecard from one complete read-only run."""
from check_48h import parse,blockers,DAY
import json,sys
def pct(a,b):
    return f'{a*100/b:.2f}%' if b else 'n/a'
def report(lines):
    d=parse(lines)
    categories=json.loads(next(line.split('WEEK_CATEGORIES ')[1] for line in lines if 'WEEK_CATEGORIES {' in line))
    a,b=d['CORE_ACTIVE'],d['CORE_TEST']
    print('# Lounge TV | Rolling 48-hour guide')
    print('\n[15 December 2026 NZDT audit](https://github.com/Gazzamoo111/lounge-tv-feed/actions/runs/49364122931) · Production inputs, read-only candidate. No change to live devices.\n')
    print('**Hold publication**' if blockers(d) else '**Pass for editorial review**')
    print('\nAirtime counts the union of programme intervals clipped to 48 hours, with missing streams counted as zero. Complete means no gaps from the start of the audit. Entries are streams and can include variants of one broadcaster. Listings are candidates pending title, regional and device checks.\n')
    print('|Scope|Entries|Mapped|Live airtime|QA airtime|Live full|QA full|Partial|Blank|')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    labels={'mapped':'Mapped only','linear':'13 selected TV categories','all':'Whole catalogue'}
    for k in ['mapped','linear','all']+sorted(categories,key=int):
        if k not in b:continue
        n,m,cur,nxt,d1,full,part,empty,t,f,h=b[k]
        name=labels.get(k,categories.get(k,k)).replace('|','/')
        print(f'|{name}|{n}|{m}|{pct(a[k][8],n*2*DAY)}|{pct(t,n*2*DAY)}|{a[k][5]}|{full}|{part}|{empty}|')
    print('\nThe 13 selected categories are NZ, AU, UK TV, UK Sports, US TV, US Sports, US Local, Sports Networks, Movie Channels, Kids, Documentaries, FAST and Music. This comparison includes unmapped streams. The whole catalogue also includes event slots, continuous loops, Movie Streams and other categories. The totals overlap.\n')
    print('## Mapped streams by time horizon\n')
    print('|Continuous from now|Live|QA|QA share|\n|---|---:|---:|---:|')
    for name,i in [('Now',2),('6 hours',10),('24 hours',4),('48 hours',5)]:
        print(f"|{name}|{a['mapped'][i]}|{b['mapped'][i]}|{pct(b['mapped'][i],b['mapped'][0])}|")
    print('\n## Release checks\n')
    for problem in blockers(d):print('- '+problem)
    print('\nThe proposed targets are 100% now and next, 99% first-day airtime, 98% for both 48-hour airtime and complete streams. Days three to seven are optional. Existing extra listings are preserved where possible. The audit does not switch production or send alerts. Run python check_48h.py and python report_48h.py separately with the complete job log on stdin. The previous seven-day report remains historical.')
if __name__=='__main__':report(list(sys.stdin))
