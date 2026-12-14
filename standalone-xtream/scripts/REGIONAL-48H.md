# Lounge TV | Regional guide audit

[Read-only run](https://github.com/Gazzamoo111/lounge-tv-feed/actions/runs/49366709242) · 15 December 2026 NZDT

Each row counts visible stream entries, including variants. Full requires uninterrupted listings from the audit start through hour 48. Airtime is the fraction of that window with listings, counting gaps and unlinked streams as zero. Both QA passes use the same downloads. The baseline is measured after the regional exclusions and before additional aliases and gap repair. Live refers to the saved guide at audit time. No publication was made.

| Scope | Entries | Live full | Baseline full | Candidate full | Partial | Blank | Baseline airtime | Candidate airtime |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Mapped streams | 1830 | 902 | 1560 | 1594 | 131 | 105 | 89.25% | 90.66% |
| 13 core categories | 2110 | 896 | 1529 | 1563 | 108 | 439 | 75.65% | 76.87% |
| NZ | 26 | 7 | 24 | 24 | 0 | 2 | 92.31% | 92.31% |
| Australia | 57 | 27 | 39 | 44 | 1 | 12 | 70.03% | 78.80% |
| UK entertainment | 73 | 34 | 60 | 61 | 5 | 7 | 88.85% | 88.87% |
| UK sports | 146 | 47 | 66 | 73 | 6 | 67 | 50.78% | 53.24% |
| US entertainment | 156 | 88 | 137 | 149 | 2 | 5 | 89.24% | 96.31% |
| US sports | 171 | 74 | 130 | 133 | 7 | 31 | 79.34% | 81.10% |
| US local | 181 | 26 | 158 | 158 | 5 | 18 | 89.75% | 89.75% |
| Sports networks | 193 | 150 | 162 | 162 | 6 | 25 | 86.03% | 86.03% |
| Movie channels | 212 | 150 | 189 | 189 | 6 | 17 | 91.21% | 91.21% |
| Kids and family | 79 | 36 | 49 | 51 | 3 | 25 | 67.83% | 67.91% |
| Documentaries and lifestyle | 229 | 120 | 170 | 174 | 11 | 44 | 77.72% | 79.04% |
| FAST | 470 | 110 | 301 | 301 | 54 | 115 | 67.99% | 67.99% |
| Music | 117 | 27 | 44 | 44 | 2 | 71 | 38.84% | 38.84% |
| Full catalogue | 12633 | 902 | 1560 | 1594 | 131 | 10908 | 12.93% | 13.13% |

The core categories include the 13 individual rows above. Aggregates overlap. Full catalogue counts event slots and loops too. A blank can be an unmapped stream or a mapping without usable listings. The presence of titles does not establish that the actual broadcast matches.

## Release decision

Hold the candidate. The existing publication checks remain in force. Check regional editions, current programmes and device behaviour before release. Keep unscheduled loops and event slots clearly labelled. Never repeat yesterday’s programme data to fill a gap.

The live comparison recorded 0 streams with a daily coverage regression.
Failed checks include mapped now/next, mapped 24h, mapped 48h, linear inventory, linear now/next, linear 24h, linear 48h.
