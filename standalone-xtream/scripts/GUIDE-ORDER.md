# Lounge TV | Guide order

15 December 2026 NZDT

The catalogue builder reads the active release and prepares new menu, full and category views in temporary storage. Live service, synchronisation, VOD, accounts and databases are unchanged. Rerun on a fresh release before staging. No private catalogue export is retained.

## Viewing principles

Local stations come first. The first seven positions cover local TV, sport, movies and kids. Keep an individual's favourites in the player. Never create an extra set of duplicate stream IDs for favourites. Within genres put familiar networks first and sort numbered siblings naturally, e.g. Sky Sport 2 before Sky Sport 10. Keep variants including regional, language, time shift and playback options. Keep event order as supplied by the scheduler.

## Menu

|Position|Menu|Category ID|Streams|Repeated names|Missing icons|
|---:|---|---:|---:|---:|---:|
|1|New Zealand|1|26|0|5|
|2|Australia|2|57|0|0|
|3|World Sport|8|238|0|0|
|4|UK & Ireland Sport|4|101|1|0|
|5|US Sport|6|171|0|2|
|6|Movies|11|212|0|0|
|7|Kids & Family|13|67|0|0|
|8|UK Entertainment|3|73|0|0|
|9|US Entertainment|5|156|0|0|
|10|Documentaries & Lifestyle|14|229|0|0|
|11|US Local TV|7|181|0|0|
|12|Music|16|117|0|2|
|13|Free Streaming TV|15|470|0|1|
|14|Streaming Channels|10|602|0|4|
|15|Movie Streams|12|93|0|2|
|16|Relax|17|26|0|1|
|17|Holiday TV|24|49|0|0|
|18|24/7 Movies|18|426|0|0|
|19|24/7 Series|19|783|0|0|
|20|24/7 Comedy & Reality|20|629|0|0|
|21|24/7 Drama & Crime|21|661|0|0|
|22|24/7 Streaming|22|231|0|0|
|23|24/7 Kids & Cartoons|23|277|0|0|
|24|Live Events & PPV|25|6758|23|11|

## Verified rehearsal

[Full run](https://github.com/Gazzamoo111/lounge-tv-feed/actions/runs/49369188683)

All 12,633 IDs retained. 2,219 display names changed. 45 internationally branded entries moved from UK Sport to World Sport. 12 numbered kids loops moved to 24/7 Kids & Cartoons. The full list agrees with all 24 category views. Reprocessing the result produces the same guide. The original JSON round trip was checked locally on the runner. Live rollback was never invoked.

## Release checks

- Check the 45 sports and 12 kids moves against actual playback, including the market and any account category restrictions. Verify the player can still match listings after label changes.
- Verify five NZ missing icons against broadcaster identities. Check the one repeated sports label and 23 event repeats by source and time. Keep uncertain entries.
- In staging apply the builder to the complete snapshot before generating all client views, including M3U. Preserve the original release pointer. Keep the raw provider catalogue for future sync and guide matching.
- Test Nuvio on Fire TV with server ordering enabled. Verify the first seven categories, channel changes, saved favourites, Back focus, EPG and playback. Clients that re-sort by number or alphabetically may ignore this ordering. Test an hourly event update and a permanent update before live activation. If a release fails, restore the prior catalogue pointer and retain the independent EPG pointer.

Reference patterns include [Sky NZ channel groups](https://www.sky.co.nz/offers/starter), [Foxtel guide and favourites](https://www.foxtel.com.au/content/dam/foxtel/support/pdf/user-guide-iqhd-TDC850NF.pdf#page=18) and [Android TV remote focus](https://developer.android.com/design/ui/tv/guides/styles/focus-system).
