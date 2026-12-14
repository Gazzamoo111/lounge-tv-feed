"""Read a dry-run job log on stdin. Exit nonzero for a release needing review."""
import json
import sys


def assess(lines):
    summary = {}
    errors = set()
    for line in lines:
        if 'GUIDE_SOURCE_UNAVAILABLE ' in line:
            errors.add('a primary feed was unavailable')
        if 'WEEK_NZ_FETCH_FAILED ' in line or 'WEEK_NZ_UNAVAILABLE ' in line:
            errors.add('a regional check failed')
        for name in ('WEEK_GUIDE', 'WEEK_COMPARE', 'WEEK_STORAGE', 'EPG_RECOVERY_COVERAGE', 'EPG_RECOVERY_STAGED'):
            if name+' {' in line:
                data=json.loads(line.split(name+' ',1)[1])
                summary[data.get('sample',name)] = data
    for item in ('active','candidate','WEEK_COMPARE','WEEK_STORAGE','EPG_RECOVERY_COVERAGE','EPG_RECOVERY_STAGED'):
        if item not in summary:
            errors.add('missing '+item)
    if 'candidate' in summary and 'active' in summary:
        c,a = summary['candidate'],summary['active']
        if not c['mapped'] or a['mapped']!=c['mapped'] or c['visible']!=a['visible']:
            errors.add('mapping inventory needs review')
        if c['freeview_full']!=5:
            errors.add('at least one Freeview channel is missing airtime within seven days')
        if c['continuous_week']<a['continuous_week']:
            errors.add('fewer full-week channels')
        if len(c['mapped_airtime_pct'])!=7 or min(c['mapped_airtime_pct'])<95:
            errors.add('daily mapped airtime below 95%')
        if c['unmapped']:
            errors.add('unmapped entries require classification')
    if summary.get('WEEK_COMPARE',{}).get('regressed_streams'):
        errors.add('daily regressions')
    if summary.get('WEEK_STORAGE',{}).get('exceeds_budget'):
        errors.add('projected archive exceeds budget')
    near=summary.get('EPG_RECOVERY_COVERAGE',{})
    if near and 'candidate' in summary and (near['visible_regressions'] or
        min(near['current_after'],near['next_12h_after']) < 0.95*summary['candidate']['mapped']):
        errors.add('near-term guide below target or regressing')
    return sorted(errors)


if __name__=='__main__':
    problems=assess(sys.stdin)
    print(json.dumps({'review_required':problems}))
    sys.exit(bool(problems))
