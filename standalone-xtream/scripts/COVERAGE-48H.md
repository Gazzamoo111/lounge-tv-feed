# Lounge TV | Rolling 48-hour guide

[15 December 2026 NZDT audit](https://github.com/Gazzamoo111/lounge-tv-feed/actions/runs/49364122931) · Production inputs, read-only candidate. No change to live devices.

**Hold publication**

Airtime counts the union of programme intervals clipped to 48 hours, with missing streams counted as zero. Complete means no gaps from the start of the audit. Entries are streams and can include variants of one broadcaster. Listings are candidates pending title, regional and device checks.

|Scope|Entries|Mapped|Live airtime|QA airtime|Live full|QA full|Partial|Blank|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|Mapped only|1830|1830|69.18%|89.28%|910|1561|139|130|
|13 selected TV categories|2110|1774|58.64%|75.67%|903|1530|116|464|
|Whole catalogue|12633|1830|10.02%|12.93%|910|1561|139|10933|
|🇳🇿 New Zealand|26|24|60.98%|92.31%|7|24|0|2|
|🇦🇺 Australia|57|48|56.47%|70.03%|27|39|1|17|
|🇬🇧 UK TV & Entertainment|73|67|58.33%|88.88%|34|61|5|7|
|🇬🇧 UK Sports|146|103|43.63%|50.82%|47|66|10|70|
|🇺🇸 US TV & Entertainment|156|153|66.05%|89.25%|89|137|3|16|
|🇺🇸 US Sports|171|151|64.18%|79.35%|74|130|7|34|
|🇺🇸 US Local & Regional TV|181|181|15.59%|89.76%|26|158|5|18|
|🌍 Sports Networks|193|180|82.38%|86.04%|150|162|6|25|
|📺 Streaming Services|602|54|4.43%|5.84%|6|29|23|550|
|🎬 Movie Channels|212|198|81.47%|91.22%|152|189|6|17|
|🎟️ Movie Streams|93|0|0.00%|0.00%|0|0|0|93|
|🧸 Kids and Family|79|55|54.52%|67.85%|36|49|5|25|
|🔎 Documentaries and Lifestyle|229|193|65.21%|77.73%|120|170|12|47|
|📡 FAST TV|470|359|59.75%|68.04%|114|301|54|115|
|🎵 Music|117|62|31.72%|38.84%|27|44|2|71|
|🌿 Relax|26|0|0.00%|0.00%|0|0|0|26|
|🍿 24/7 Movies|426|0|0.00%|0.00%|0|0|0|426|
|📺 24/7 Series|783|0|0.00%|0.00%|0|0|0|783|
|😄 24/7 Comedy & Reality|629|0|0.00%|0.00%|0|0|0|629|
|🎭 24/7 Drama & Crime|661|0|0.00%|0.00%|0|0|0|661|
|📺 24/7 Streaming & OnePlay|231|0|0.00%|0.00%|0|0|0|231|
|🧩 24/7 Kids & Cartoons|265|0|0.00%|0.00%|0|0|0|265|
|🎄 Christmas & Holidays|49|2|3.90%|4.08%|1|2|0|47|
|🏆 Live Sport / Events & PPV|6758|0|0.00%|0.00%|0|0|0|6758|

The 13 selected categories are NZ, AU, UK TV, UK Sports, US TV, US Sports, US Local, Sports Networks, Movie Channels, Kids, Documentaries, FAST and Music. This comparison includes unmapped streams. The whole catalogue also includes event slots, continuous loops, Movie Streams and other categories. The totals overlap.

## Mapped streams by time horizon

|Continuous from now|Live|QA|QA share|
|---|---:|---:|---:|
|Now|1381|1698|92.79%|
|6 hours|1336|1672|91.37%|
|24 hours|1281|1602|87.54%|
|48 hours|910|1561|85.30%|

## Release checks

- mapped now/next
- mapped 24h
- mapped 48h
- linear inventory
- linear now/next
- linear 24h
- linear 48h

The proposed targets are 100% now and next, 99% first-day airtime, 98% for both 48-hour airtime and complete streams. Days three to seven are optional. Existing extra listings are preserved where possible. The audit does not switch production or send alerts. Run python check_48h.py and python report_48h.py separately with the complete job log on stdin. The previous seven-day report remains historical.
