# Seven-day guide QA

This branch is for analysis only. Never merge this branch wholesale. It forks the standalone compiler pinned by the production workflow (74f413074f1aed75f4c20f1aa0942e0408b65be2). The companion branch qa/epg-week-audit-20261215 contains a branch-only dry run. It is not a replacement for the production schedule.

## How it works

The existing production workflow runs four times daily. It reads the active catalogue, approved mapping baseline, source index and previous compressed programme guide. The QA build looks ahead 192 hours, measures the next 168 and keeps the existing short listings at 60 per stream. The extra 24 hours is headroom only when the provider publishes far enough ahead. Streaming XML output reduces the need for a second in-memory document tree. The client still has to parse the larger guide.

Fresh listings have priority over overlapping old entries. Retain old complete listings that fit in new gaps. Keep the old schedule if any 24-hour bucket loses covered seconds or current or near-term coverage declines. Reject incomplete XML. In QA, compare alternate sources by country-qualified IDs and test one-to-one NZ regional display labels against fixed-ID feeds. Keep plus-one variants distinct. Check individual programme titles, time zones and stream identity before adopting any match. A matching label alone cannot prove a simulcast.

## Reproduce

From standalone-xtream/scripts run python test_week.py with Python 3.12. The local tests require no provider or storage credentials. For real data use the read-only workflow in the companion branch with the existing protected environment. The workflow sets LTV_WEEK_AUDIT=1 and passes --scheduled-production --dry-run. QA refuses publication. Aggregate log diagnostics exclude login data and feed credentials.

For a saved complete job log run python check_week.py < job.log. This is a separate review tool. A successful workflow only confirms that compilation completed. The checker reports missing logs, unavailable feeds, mapping gaps, airtime shortfalls, NZ Freeview gaps, safety regressions and storage pressure. It does not publish or automatically notify anyone.

## Interpret

- WEEK_GUIDE shows the 7 rolling UTC days, programme interval union clipped to each day, weighted by visible streams. A stream may be a variant. A gap of any length breaks continuous coverage. Mapped and total catalogue denominators are deliberately separate.
- WEEK_GROUPS columns are total, has an EPG ID, mapped to approved source, otherwise unmapped with known guide ID, and some day-seven airtime. Do not silently exclude event or loop channels to boost the reported percentage.
- WEEK_SOURCE shows number of distinct visible guide IDs, with some day-one coverage, and with some day-seven coverage after supplementation, grouped by primary source.
- WEEK_COMPARE tracks daily losses and distinct guide IDs with more scheduled seconds. It cannot detect incorrect titles or a time shift that preserves duration.
- WEEK_STORAGE projects 30 equal-size releases, not the live bucket balance. The existing compiler has a separate 2 GB guard and checks existing objects before publishing.

## Release safeguards

The tested alternate feeds are intentionally audit-only. Do not simply repoint the main workflow or remove the audit flag. Build a reviewed source and mapping list for the intended region, check rights and feed limits, then run the same candidate through repeated dry runs. Preserve the current pointer, catalogue version, short responses and last working release. Keep concurrent pointer checks. Review the existing shared refresh budget before increasing retention.

Start with NZ. Validate the XMLTV and short-guide paths on a clean Fire TV, including tomorrow, day seven, DST, restarts, large-guide memory and two alternate sports variants. Compare current programming against broadcaster schedules. A previous guide can bridge an outage only up to its last real listing. Leave uncertain feeds empty rather than repeat yesterday's programmes.

After approval, implement checks on every refresh for elapsed time since last success, source output type, actual airtime by day and region, and sudden mapping changes. Flag two missed six-hour cycles or any failed protected-channel check. On regression retain the active release or conditionally restore the previous guide reference without changing other pointer fields. A separate regional rollout should not be blocked by unrelated PPV entries. Keep event times and continuous-channel labels in their own reporting categories.

## 15 December 2026 NZDT test

[QA run](https://github.com/Gazzamoo111/lounge-tv-feed/actions/runs/49359920278) tested ad5d8303e7f70aba994d040662455b44b73adc9f. No live change. Fourteen local tests passed. All 24 mapped New Zealand entries had 168 hours, including alternate variants. Two Pop-Up 1 entries had no approved mapping. This measures time intervals only. The latest experiment reported 1,521 current and 1,518 upcoming listings across 1,830 mapped streams and zero daily losses. The three HTML responses from epgenius-63, -65 and -66 still need replacement. The standalone release check returned review required.

Compressed XML was 12,125,517 bytes. All staged assets were 24,498,977 bytes. Thirty such releases would require 734,969,310 bytes. No charge or deployment enabled.
