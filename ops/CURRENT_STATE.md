## Issue #29 native VOD active for QA | 2 December 2026 Taipei

Cloudflare QA at `xtream-qa.loungetv.nz` serves Worker `f9dc43e9-3451-4aa4-85f5-63a127a6f673` from `fcc560d6c55ea86d401035c514fa6c3e7662f5e2`. Native Xtream VOD is enabled with the existing owner login and QA supplier mapping. [Archive staging](https://github.com/Gazzamoo111/lounge-tv-feed/actions/runs/46762906062/attempts/2) verified all 7,336 objects and preserved QA live and guide pointers. [Activation](https://github.com/Gazzamoo111/lounge-tv-feed/actions/runs/46789899292) verified 26 Worker tests, binding/runtime parity and auth rejection before and after deployment.

Archive `v0474549ed95eb581b84507c4` contains 5,142 movies, 1,641 series and 48,369 episodes. Exactly one archived series uses Xtream category 0 and remains in the all-series listing. The QA validator was corrected to recognise that sentinel without changing archive bytes. Authenticated checks exercised the six VOD actions. Sample posters returned images, movie and series synopses were present, and sample series 9097 returned one season with three episodes. Movie 5066 and episode 57502 returned authenticated gateway redirects. Media startup and sustained playback remain unverified; the redirects lead to credential-bearing upstream HTTP and automated media fetches were blocked. Physical Nuvio Android TV playback and UI acceptance are pending.

QA live categories, the DRM-aware 13,072-entry M3U and 188,927-programme XMLTV matched the pre-activation SHA-256 hashes. The existing Sky Sport 1 route returned its expected gateway redirect. The owner QA login expiry is 4 December 06:50 Taipei / 11:50 NZDT. No production deployment, archive rewrite or change to automatic catalogue sync, TorBox or AIOStreams. Roll back QA Worker to `ad8494b3-1905-4205-99dd-4af8c25c08a4`; the separate immutable VOD archive can remain staged.

## Issue #29 native VOD QA paused | 2 December 2026 Taipei

Owner paused pending credentials. The [QA activation](https://github.com/Gazzamoo111/lounge-tv-feed/actions/runs/46763772854) was cancelled before its activation job ran. Cancellation was also requested for the [QA archive copy](https://github.com/Gazzamoo111/lounge-tv-feed/actions/runs/46762906062); any partial immutable QA objects can be verified and resumed. The source export verified all 7,336 archive objects for `v0474549ed95eb581b84507c4`. The [source preflight](https://github.com/Gazzamoo111/lounge-tv-feed/actions/runs/46763534770) matched active QA Worker `ad8494b3-1905-4205-99dd-4af8c25c08a4` to `e7229194084e9ccca02cff293ccc5fcc0561e7db`.

The existing owner-only QA login was renewed through 4 December, 06:50 Taipei, with its original password and provider mapping. Authenticated QA Live TV and the DRM-aware M3U returned 25 categories and 13,072 streams. XMLTV contained 188,927 programmes; Sky Sport 1 decoded 10 sampled frames. VOD artwork delivery, authenticated VOD actions and movie and episode playback still need verification after activation. The QA-only workflow is on `qa/native-vod-29`. QA Worker rollback reference is `ad8494b3-1905-4205-99dd-4af8c25c08a4`. No production deployment or production catalogue write from this work.

## Channel 9 Sydney restored | 27 November 2026 NZDT

The [alternate BEST inventory probe](https://github.com/Gazzamoo111/lounge-tv-feed/actions/runs/45912859104)
found no distinct non-Perth main Channel 9 feed, but decoded Sydney again.
[PR #39](https://github.com/Gazzamoo111/lounge-tv-feed/pull/39) restored its
original stream ID, Sydney EPG and exact M3U route as the first Australia entry.
[Production verification](https://github.com/Gazzamoo111/lounge-tv-feed/actions/runs/45913291105)
published `vcat-cleanup-36-45913291105-1`, preserved the guide pointer
`vepg-auto-45877364012-1`, and passed reconciliation with zero changes.
Authenticated production M3U readback showed Sydney first and Perth absent.
Rollback snapshot is `vcat-cleanup-36-45913291105-1-rollback`.
See [Issue #38](https://github.com/Gazzamoo111/lounge-tv-feed/issues/38).

---

## Issue #36 catalogue cleanup | 27 November 2026 NZDT

[PR #37](https://github.com/Gazzamoo111/lounge-tv-feed/pull/37) merged. The
[production run](https://github.com/Gazzamoo111/lounge-tv-feed/actions/runs/45910023387)
staged the candidate in QA, published `vcat-cleanup-36-45910023387-1`,
and matched all live catalogue assets to the QA candidate by readback.
The catalogue has 12,631 entries in 24 categories with Events & PPV last.
Suppressed 6 ESPN, 76 replay, 9 Big Brother, Channel 9 Perth and temporarily
Channel 9 Sydney. Moved all 12 numbered kids feeds. No duplicate was removed
without a confirmed working equivalent.

Sydney's original stream row and regional guide are in the private cleanup
report and rollback snapshot. Its D1 registration was verified without changes.
[Issue #38](https://github.com/Gazzamoo111/lounge-tv-feed/issues/38) tracks
provider recovery and separate restoration. EPG pointer
`vepg-auto-45877364012-1` was preserved at publication. The rollback snapshot
is `vcat-cleanup-36-45910023387-1-rollback` and the prior production release
was `vcat-sync-45781618812-1`.

Post-publish reconciliation passed with zero proposed catalogue changes and
one mapped group held by existing overlap checks. The hourly and daily
schedules remain enabled. Public gateway health passed.

---

## BEST catalogue sync | 26 November 2026 NZDT

### Production additions-only catalogue sync live

The operator approved production publication and waived further manual Nuvio tests.
[Production dry run](https://github.com/Gazzamoo111/lounge-tv-feed/actions/runs/45781428959)
validated 79 event and 11 permanent source-category mappings, existing rows and
guide parity. [PR #35](https://github.com/Gazzamoo111/lounge-tv-feed/pull/35)
merged as `eee2bdcf2adf7a5975d493eb948a5444b3288b7f`.
The [production run](https://github.com/Gazzamoo111/lounge-tv-feed/actions/runs/45781618812)
published and read back `vcat-sync-45781618812-1` at 21:16 NZDT with ten additions
(two events and eight permanent entries), zero renames, zero removals, zero missing
and 3,680 pending classifications. D1 registration was verified before activation.
The category list, existing catalogue rows and EPG pointer were preserved.
The public gateway health check passed. Nuvio device playback was not verified.

The main-branch catalogue workflow is enabled. It runs hourly at :17 for
PPV and live events, and daily at 04:47 UTC for approved permanent additions.
To stop publishing, set `LTV_BEST_CATALOGUE_SYNC` to a value other than `enabled`.
For the initial production release, the rollback parent is
`vprod-order-45153376801-1`; use the workflow rollback to preserve the current guide.

### Two-event candidate active in QA

The [isolated QA inventory](https://github.com/Gazzamoo111/lounge-tv-feed/actions/runs/45779128194/attempts/2)
verified BEST access and a two-addition, zero-rename, zero-missing event delta.
The [QA release and rollback rehearsal](https://github.com/Gazzamoo111/lounge-tv-feed/actions/runs/45779433008)
staged and verified immutable assets, registered both category 25 IDs in QA D1,
verified activation, restored the baseline pointer, and reactivated
`vcat-sync-45779433008-1` for device testing. The QA guide and rollback baseline
are both `vqa-freeview-45136607167-1`. Existing catalogue rows and their order
were validated before the switch. No production mutation or schedule activation.
Physical Nuvio Sports Hub playback, policy approval and the wider rename
reconciliation remain pending.

### Live inventory restored and read-only event rehearsal

The operator-approved HTTP route and D1 credentials allowed the inventory job to
complete. [The successful readback](https://github.com/Gazzamoo111/lounge-tv-feed/actions/runs/45775113219/attempts/3)
found 189 provider groups and 16,768 streams. All 12,709 provider-backed
production entries matched, including 6,756 events. The five Freeview overrides
continue to use independent sources. The approved D1 token is stored in the
production and QA GitHub environments.

[Read-only event rehearsal](https://github.com/Gazzamoo111/lounge-tv-feed/actions/runs/45777171601)
validated a one-group candidate with two additions, zero renames and zero missing
IDs. Across all 79 provisional event-only groups, the same additions came
with 2,974 proposed renames, exceeding the normal 1,000-change cap.
Pending: QA provider secrets, private category policy approval, event label
reconciliation, candidate playback, QA rollback and physical Nuvio verification.
Production scheduled publishing stays disabled. Rollback reference
`vprod-order-45153376801-1`.

### Inventory and isolated QA readback, 26 November 2026 NZDT

The authorised BEST secrets are present in the production GitHub environment.
The [inventory attempt and retry](https://github.com/Gazzamoo111/lounge-tv-feed/actions/runs/45774918884) returned HTTP 530.
The [redacted diagnostic run](https://github.com/Gazzamoo111/lounge-tv-feed/actions/runs/45775113219)
identified Cloudflare error 1016 at the BEST categories endpoint. This is an
upstream origin DNS failure, so no authenticated inventory or category mappings
were validated. Obtain a working HTTPS Xtream API origin for the same BEST line
before retrying. No inference about the username or password is possible.

[Isolated QA baseline](https://github.com/Gazzamoo111/lounge-tv-feed/actions/runs/45775178488)
validated catalogue and guide `vqa-freeview-45136607167-1`, 25 categories,
13,070 streams, 6,756 events in final category 25 and 2,100 EPG-linked rows.
Xtream JSON and M3U parity passed against private QA R2. The
[branch validation workflow](https://github.com/Gazzamoo111/lounge-tv-feed/actions/runs/45775186367)
passed 11 Node and 4 Python checks, including redacted error reporting.
No candidate was published and no runtime or scheduled workflow was activated.
Cloudflare publication and rollback, playback and physical-device acceptance remain pending.


[Issue #34](https://github.com/Gazzamoo111/lounge-tv-feed/issues/34) and [draft PR #35](https://github.com/Gazzamoo111/lounge-tv-feed/pull/35).
Cloudflare dashboard confirms `tv.loungetv.nz` serves Worker version
`e0bce7dc-8f2d-45bd-80e2-0f8f14978882`. The [production read-only baseline](https://github.com/Gazzamoo111/lounge-tv-feed/actions/runs/45772091526)
validated catalogue `vprod-order-45153376801-1`, active guide `vepg-auto-45746342394-1`,
24 categories, 12,714 streams, 6,756 event/PPV IDs in final category 25, and 1,877 visible
streams carrying EPG IDs. The run checked catalogue, group assets and playlist order against the live private R2 assets.
Catalogue sync exists on the draft branch. Scheduled publishing, BEST-side inventory comparison,
provider category mappings, isolated Cloudflare write/rollback and device playback remain unverified.
Use [the sync runbook](CATALOGUE_SYNC.md) for the release gates and rollback.
No production mutation from the sync work.

---

## BEST VOD QA | 24 November 2026 NZDT

[Issue #29](https://github.com/Gazzamoo111/lounge-tv-feed/issues/29). Production `n` v39 and Plus v8 retained. Matching production n source was verified at `947488d573b2ee6429fe9408dd3fbb925552b873`. Standalone `lounge-vod-qa` v1 is owner and catalogue-line restricted. Readback matched all 17 files, bundle `74e55f8a82c1ddaf38a3f2ac7bc0cd55ae32794f056f078a0ab690c16d46a3e1`. Gateway checks returned 200 for all six VOD actions. QA has 5,142 movies and 1,641 series with qualifying episode mappings. Production detail checks returned `entitlement_unavailable` and direct provider checks from the database returned 451. Live remains on the established DRM-aware fallback. Physical device verification and a fresh upstream inventory remain pending. See [audit and QA evidence](https://github.com/Gazzamoo111/lounge-tv-feed/blob/5a6d165d4c9ace3b14e0b3720051d22ff7309d9d/ops/VOD_AUDIT_20261124.md).

## Sky Sport NZ playback incident | 22 November 2026 NZDT

Owner reports Sky Sport NZ 1–9 stop after approximately 30 seconds. This supersedes the 21 November acceptance for those channels. [Issue #20](https://github.com/Gazzamoo111/lounge-tv-feed/issues/20) is open. Standard gateway remains **n v39**. Deployed entrypoints match main, and Sky live returns a BEST redirect. [Draft PR #21](https://github.com/Gazzamoo111/lounge-tv-feed/pull/21) head `55b4347` fixes HD backup ordering and scopes HLS opt-in to Sky Sport NZ. Handler fixtures and [CI](https://github.com/Gazzamoo111/lounge-tv-feed/actions/runs/44920978868) passed. That PR remains undeployed. Authenticated BEST duration, concurrent sessions and 10-minute Nuvio acceptance remain pending.

A separate owner-only Supabase M3U, `lounge-sky-rugby-qa` v1, was deployed for on-device comparison. It uses the existing Plus account verifier with a single Vault read and direct BEST playback. Source is pinned at `bbc0d082e7194b3fc6d7aae658b9e8e8af487728`. Local fixtures passed and the running endpoint rejected missing and invalid credentials. Production n v39 / Plus v6 were untouched. Authenticated Nuvio playback and the 10-minute acceptance test are pending. Remove the standalone QA function to withdraw the test feed.

Owner reports pauses approximately every 20 seconds and requested the fix on the existing Xtream login. Deployed **Plus v7** (bundle `bee6ef02ac3ac362e7c4561ccec045e35f348ef2d1e8a7828accb28f62845685`) as an owner-only playback trial. It redirects the same Sky Sport 2–8 live IDs from the known regional/FHD routes to distinct BEST HD TS sources after checking the existing Plus verifier. Sky Sport 1/9 remain on their existing HD sources. Non-owner, other channels, playlist and guide behaviour retain their v6 routes. Standard `n` stays v39. Handler isolation checks passed and all 16 deployed files matched readback. No sustained playback is confirmed. Reopen the channel without refreshing. Rollback is the [Plus v6 bundle source](https://github.com/Gazzamoo111/lounge-tv-feed/tree/2d729001115c04fb3402f31359696bb164f8d81a/production/plus). Trial source `12f59a0d5ba505b30ea9de03a6bc703a286199c4`.

Owner clarified that Sky Sport 1 is affected. **Plus v8** scopes the same-login playback trial to the owner’s Sky Sport 1 only, switching BEST HD `636918` to FHD `2024778` over TS. Sky Sport 2–8 return to the pre-trial routes and Sky Sport 9 retains its prior route. Other accounts and catalogue/EPG are unaffected. Isolated handler checks and 16-file deployed readback passed. Device playback remains pending. [Rollback source for v6](https://github.com/Gazzamoo111/lounge-tv-feed/tree/2d729001115c04fb3402f31359696bb164f8d81a/production/plus). Trial source `814ee0da3981ee77680ed3e54455a4ba0819f4bc`.

## Owner Nuvio device acceptance | 21 November 2026 NZDT

The owner reports the existing Lounge TV Xtream connection with **production n v39 / Plus v6 is working perfectly** after the category and EPG updates. Treat this as **user-observed device acceptance of the current configuration**. The excellent EPG coverage, working playback and category presentation should be preserved. This is not independent automated verification of every channel, a fresh-customer provisioning test or evidence that every EPG gap is resolved. Do not change the working feeds as part of cleanup. The earlier reported missing Premier Sports/beIN/movie/documentary schedules remain research opportunities, not launch blockers based on this report.

---

## Category-only v39 update | 20 November 2026 NZDT

**Serving gateway:** Supabase `n` **v39 ACTIVE**, bundle `14d7c1bf0b1f89fb76d137b55df876fa7d2706564485d265b0617f34c6349d01`, 16 source files. **Plus:** `lounge-plus-qa` **v6 ACTIVE**, bundle `1dbe8638c928b41cc9e4f1d6593bb8343d4e1a8ecc3a73d2bd0f1c36ad98d9c7`, 15 source files. Released from merged [PR #19](https://github.com/Gazzamoo111/lounge-tv-feed/pull/19) head `2d729001115c04fb3402f31359696bb164f8d81a`.

- Source readback matched all 31 deployed files after the two-function release. No DB, stream routing, account auth, TVNZ DRM, Sky Sport routing, `direct-epg.json` or three-guide configuration changed.
- Added Movie Streams for UK Sky Store and US Cinemania/CM Hollywood plus one UK Cinemania Hollywood channel. Permanent movie networks stay in Movie Channels.
- Plus visible category names no longer include literal `&`, preventing `&amp;` rendering. Existing channel and category IDs stable. UK/US sports event feeds now classified explicitly.
- Direct JavaScript regression and invariants passed **19/19**. **Owner Nuvio device acceptance was reported on 21 November 2026**; production source parity and owner feedback do not establish independent channel-by-channel verification.
- Rollback source: archived `n` **v38** and `lounge-plus-qa` **v5** under snapshot commit `166d8eaee86cf8e3462fa70e781263290de867cb`. Former v37 also preserved. Restore both 16-file/15-file bundles together if category import is defective; do not restore v36.
- **Unresolved guide gaps:** Premier Sports, several beIN, some movie networks and documentaries lack verified programme data under current source/mapping. The earlier 967 guarded remappings are unchanged. Missing upstream schedules require separate verified matching in Issue #10; do not assign unrelated schedules.

---

# Lounge TV previous production state | 20 November 2026 (v38 historical reference)

**Authoritative serving source:** `production/n/` copied from ACTIVE Supabase Edge Function `n` v38, bundle digest `c67dd009bd4089e3897d6921063c8608353293de8b39bc7450e84344a6a8637e`. The authenticated public hostname is `https://n.loungetv.nz` (historically confirmed via Worker/origin logs). Post-release custom-domain and physical-device checks are not yet independently recorded.

**Plus:** `lounge-plus-qa` v5 (digest `9820504273ca9e5676fc30bcc9fbe7a6e11ecf6640e7e014db30381af37ee39b`) remains a separate deployed function; `n` v38 delegates the assigned Plus subscription and decorates its existing internal M3U fallback. Plus v5 was not redeployed for this update.

**Working EPG candidate deployed:** PR [#16](https://github.com/Gazzamoo111/lounge-tv-feed/pull/16), SHA `e4c758bb4c866c8ba8786681c105742ab48a3188`, with 967 guarded remappings, canonical guide then epg66 and epg64, and `&amp;` category-label correction. Existing stream URLs, IDs, category order, authentication and TVNZ DRM paths were preserved in source; the pre-release authenticated QA comparison passed. The production source was read back after deployment and matched PR #16.

**Rollback:** frozen `n` v37 (14 source files, digest `ea170d5bc88cb65cc58a46cd5172d352921c7f03eaa82a2b57f7f6ee62790e1c`), [snapshot commit `166d8eae`](https://github.com/Gazzamoo111/lounge-tv-feed/tree/166d8eaee86cf8e3462fa70e781263290de867cb/n-v37-rollback). Preserve current bindings and `lounge-plus-qa` v5. This is source recoverability, not a completed rollback rehearsal. Never restore v36 in place of v37.

**Core dependencies:** Supabase `liqocisegeqzbyuqloql` schemas, Vault and account entitlements, `lounge-core-xtream`, `lounge-core-live-m3u`, `lounge-core-live-xmltv`, `lounge-core-sky-nz-epg`, `lounge-shared-epg-sync`, `tvnz-license-qa`, BEST provider bindings, Cloudflare domain worker and relevant scheduled jobs. The player repo `epg-data` head was frozen at `4df2d2ab90e8fb739fd68132553f1144a9d64a41` under `release/locked-epg-data-20261120`. **Keep the actively updated `epg-data` branch.**

**Cleanup facts:** 73 Edge Functions, 22 active scheduled jobs, 128 application tables, one private international EPG bucket, and no Supabase hosted dev branches observed on 20 November. The last 24-hour Edge logs showed 21 called functions, but inactivity alone does not justify deletion. See [Issue #17](https://github.com/Gazzamoo111/lounge-tv-feed/issues/17).

**Outstanding:** post-deploy physical Nuvio native Xtream guide import and protected playback, fresh customer acceptance, EPGenius paid-service permissions, private DB/secrets/Cloudflare backups. Do not claim full product acceptance. No data/table/cron/function deletion authorised solely by their age.
