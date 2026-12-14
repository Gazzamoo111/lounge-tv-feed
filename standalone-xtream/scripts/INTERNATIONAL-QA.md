# Lounge TV | International EPG test, 15 December 2026 NZDT

[Source snapshot](https://github.com/Gazzamoo111/lounge-tv-feed/commit/d0aa0ec47a63b80140cc035c6ce64b10500e20b2) · [Final read-only job](https://github.com/Gazzamoo111/lounge-tv-feed/actions/runs/49362644376)

**Hold publication.** This test used production inputs without changing the live guide. We measured scheduled seconds, not playback or on-screen accuracy. Experimental alternate matches require editorial review, particularly time zones, sports feeds, local affiliates and channel variants. Do not merge the QA branch wholesale.

Current listings rose from 1,384 to 1,698 in testing. Of 1,830 mapped streams, 1,599 had a complete first day and 24 had a continuous week. Across mapped streams, coverage was 22.41% before and 52.71% after. Across all 12,633 visible entries it was 3.25% and 7.63%. Event slots and loops are included. Zero daily coverage losses were measured. Three original feeds supplied HTML instead of schedules.

|Category|Streams|Mapped|Hours covered before|Hours covered in QA|Full 168h|Any on day 7|Full first day|Unlinked leads|Any this week|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|🇳🇿 New Zealand|26|24|18.96%|92.31%|24|24|24|0|24|
|🇦🇺 Australia|57|48|19.33%|48.61%|0|13|39|1|40|
|🇬🇧 UK TV & Entertainment|73|67|18.92%|71.39%|0|48|63|0|66|
|🇬🇧 UK Sports|146|103|13.86%|35.44%|0|34|75|0|76|
|🇺🇸 US TV & Entertainment|156|153|22.03%|56.01%|0|36|139|0|140|
|🇺🇸 US Sports|171|151|20.72%|45.70%|0|29|135|0|137|
|🇺🇸 US Local & Regional TV|181|181|5.14%|35.78%|0|2|162|0|163|
|🌍 Sports Networks|193|180|28.06%|50.26%|0|18|165|0|168|
|📺 Streaming Services|602|54|1.33%|2.36%|0|0|29|0|52|
|🎬 Movie Channels|212|198|26.73%|61.78%|0|76|193|0|195|
|🎟️ Movie Streams|93|0|0.00%|0.00%|0|0|0|0|0|
|🧸 Kids and Family|79|55|17.95%|46.33%|0|23|50|0|54|
|🔎 Documentaries and Lifestyle|229|193|21.34%|51.93%|0|68|173|1|182|
|📡 FAST TV|470|359|18.42%|32.27%|0|29|305|0|355|
|🎵 Music|117|62|10.22%|24.23%|0|14|45|1|46|
|🌿 Relax|26|0|0.00%|0.00%|0|0|0|0|0|
|🍿 24/7 Movies|426|0|0.00%|0.00%|0|0|0|0|0|
|📺 24/7 Series|783|0|0.00%|0.00%|0|0|0|0|0|
|😄 24/7 Comedy & Reality|629|0|0.00%|0.00%|0|0|0|0|0|
|🎭 24/7 Drama & Crime|661|0|0.00%|0.00%|0|0|0|0|0|
|📺 24/7 Streaming & OnePlay|231|0|0.00%|0.00%|0|0|0|0|0|
|🧩 24/7 Kids & Cartoons|265|0|0.00%|0.00%|0|0|0|0|0|
|🎄 Christmas & Holidays|49|2|1.25%|1.99%|0|0|2|0|2|
|🏆 Live Sport / Events & PPV|6758|0|0.00%|0.00%|0|0|0|0|0|

All rates include unmapped streams. Unlinked leads are possible name matches with no approved link. No listing accuracy is inferred from duration.
Streams with reduced coverage on one or more days: 0

## What limits coverage

No returned match from the 15 additional regional feeds in this run reached the full 168-hour cutoff. Even the longest individual endpoints reached only 151.1 hours for AU, 158.4 for UK and 162.4 for US. These are maxima, not typical channel coverage. The guide used 220,016 entries and a 16.86 MB compressed XML file. Test physical device memory before release.

The short guide remains capped at 60 entries per stream. The full guide must be validated via XMLTV. Separate true 24/7 episode schedules, event start times and continuous title labels. Do not populate blanks with fabricated airtime. Distinguish stream inventory from unique broadcasters.

## Acceptance test for a replacement feed

Request a timestamped compressed XMLTV sample with stable IDs and regional variants for all four countries. Require at least eight forward days, preferably 10 to 14. Include local US affiliates, time-shifted variants, Sky Sports UK, Foxtel AU, movies, FAST, family, documentaries and music. Require event feeds to identify participating teams, dates and times. Check commercial use, caching rights and update frequency before committing.

Run score_supplier.py locally with Python 3.12 and three positional paths in order: inventory.csv, current.xml.gz and supplier.xml.gz. The CSV header is stream_id,category,current_id,supplier_id. Include every stream, leaving unknown IDs blank. Use reviewed mappings. Keep all three inputs private. The tool evaluates the new feed and gap recovery together, with missing IDs counted. Recheck each six hours over at least two daily refreshes, verify current programme names and local start times against broadcasters and test the Fire TV guide on day seven. Do not pay based on claimed channel count alone.

Use region_report.py with a complete regional job log on standard input to reproduce the table. check_week.py separately flags missing or reduced coverage. The diagnostic scripts are not scheduled production monitors.
