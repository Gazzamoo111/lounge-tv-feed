"""Evaluate a complete QA job log on stdin. Missing measurements fail closed."""
import json
import sys
from refresh_epg import check48, DAY

def parse(lines):
    out={}
    for line in lines:
        for tag in ('CORE_ACTIVE','CORE_TEST','WEEK_COMPARE','WEEK_STORAGE','EPG_RECOVERY_COVERAGE','EPG_RECOVERY_STAGED'):
            if tag+' {' in line:
                out[tag]=json.loads(line.split(tag+' ',1)[1])
    return out

def blockers(log):
    required={'CORE_ACTIVE','CORE_TEST','WEEK_COMPARE','WEEK_STORAGE','EPG_RECOVERY_COVERAGE','EPG_RECOVERY_STAGED'}
    if required-set(log):return ['missing '+k for k in sorted(required-set(log))]
    a,b=log['CORE_ACTIVE'],log['CORE_TEST']
    issues=check48(b)
    for key in set(a)|set(b):
        if key not in a or key not in b or a[key][:2]!=b[key][:2]:
            issues.append('inventory changed '+key)
            continue
        n,m,cur,nxt,d1,full,part,empty,t,f,h=b[key]
        if (not n or not 0<=full<=d1<=h<=cur<=m<=n or not 0<=nxt<=cur
            or full+part+empty!=n or min(part,empty)<0 or full+part>m
            or not 0<=f<=m*DAY or not 0<=t-f<=m*DAY):
            issues.append('invalid totals '+key)
        if any(b[key][i]<a[key][i] for i in (2,3,4,5,8,9,10)):
            issues.append('coverage regression '+key)
    if log['WEEK_COMPARE']['regressed_streams'] or log['EPG_RECOVERY_COVERAGE']['visible_regressions']:
        issues.append('regression')
    if log['WEEK_STORAGE']['exceeds_budget']:issues.append('storage')
    return issues

if __name__=='__main__':
    problems=blockers(parse(sys.stdin))
    print(json.dumps({'hold':problems}))
    sys.exit(bool(problems))
