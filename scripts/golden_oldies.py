"""One-time, inventory-pinned Golden Oldies category release."""
import importlib
import json
import re
import sys

import lineup

cleanup = importlib.import_module('catalogue-cleanup')
sync = cleanup.sync
require = sync.require
LABEL = '📼 Golden Oldies'
# Ordered positions in the reviewed, immutable non-event lineup.
PICKS = [
    896, 1043, 797, 1024, 751, 843, 898, 925, 1047, 963, 994, 1007, 1065, 1079, 1201, 1770, 2059, 1621, 1622, 1699,
    1026, 784, 783, 782, 1019,
    803, 805, 807, 809, 798, 799, 800, 801, 802, 852, 844, 755, 761, 763, 774, 690, 733, 827, 830, 832, 833, 2911, 2957, 2922, 2923, 2902, 3106, 3080,
    1021, 1791, 742, 762, 773, 835, 859, 2673, 2674, 2221, 2359, 2449, 2647,
    3425, 2488, 2283, 2430, 2441, 2167, 2575, 2589, 4412, 2428, 3619, 2608, 2240, 2333, 2334, 2533, 2626, 2360, 2416, 2202, 2342, 2345, 2353, 2527, 2588, 2614, 2619, 2625, 2162, 3305, 3474, 3851,
    2270, 3255, 2644, 3850, 3548, 4927, 3252, 2465, 2599, 3320, 3860, 5008,
    1317, 1096, 1127, 1129, 1125, 1226, 1306, 3942,
    1506, 1580, 1581, 1582, 1511, 1512, 1579, 1600, 1601, 1602, 1605, 1611,
    127, 108, 1690, 2452, 2656, 2603, 5746, 3784, 2630, 5620, 2425,
]


def transform(assets):
    rows = json.loads(assets[sync.LIVE])
    menu = json.loads(assets[sync.CATEGORIES])
    marker = json.loads(assets[cleanup.MARKER])
    require(marker['categories_sha256'] == sync.sha(assets[sync.CATEGORIES]), 'Unexpected menu')
    require('26' not in {str(g['category_id']) for g in menu}, 'Category already present')
    preview = [[i, x['category_id'], x['name']] for i, x in enumerate(rows)
               if str(x['category_id']) != '25' and '://' not in x['name']]
    require(sync.sha(json.dumps(preview).encode()) == 'bdb6114790aeef257a32c9b31f187a47f39cf3f006da39ee4ba3747977a9682c',
            'Non-event inventory changed')
    at = next(i for i, g in enumerate(menu) if str(g['category_id']) == '11') + 1
    menu.insert(at, {'category_id': '26', 'category_name': LABEL, 'parent_id': 0})
    chosen = [rows[i] for i in PICKS]
    origins = {str(x['stream_id']): str(x['category_id']) for x in chosen}
    require(len(origins) == len(PICKS) and not set(origins.values()) & {'1','2','4','6','8','25'}, 'Invalid selection')
    new = [{**x, 'category_id': '26'} for x in chosen]
    remaining = [x for x in rows if str(x['stream_id']) not in origins]
    pos = max(i for i, x in enumerate(remaining) if str(x['category_id']) == '11') + 1
    ordered = remaining[:pos] + new + remaining[pos:]
    require(ordered == [x for g in menu for x in ordered if x['category_id'] == g['category_id']], 'Menu order differs')
    out = dict(assets)
    out[sync.CATEGORIES] = sync.encode(menu)
    out[sync.LIVE] = sync.encode(ordered)
    marker['golden_oldies_origins'] = origins
    marker['categories_sha256'] = sync.sha(out[sync.CATEGORIES])
    out[cleanup.MARKER] = sync.encode(marker)
    for cat in set(origins.values()) | {'26'}:
        out[f'catalog/by-category/{cat}.json'] = sync.encode([x for x in ordered if str(x['category_id']) == cat])
    header, *blocks = re.split(rb'(?m)(?=^#EXTINF:)', assets[sync.PLAYLIST])
    by_id = {x['stream_id']: block for x, block in zip(rows, blocks, strict=True)}
    for x in chosen:
        sid = x['stream_id']
        first, sep, rest = by_id[sid].partition(b'\n')
        first, count = re.subn(rb'group-title="[^"]*"', b'group-title="' + LABEL.encode() + b'"', first)
        require(count == 1, 'Missing M3U group')
        by_id[sid] = first + sep + rest
    out[sync.PLAYLIST] = header + b''.join(by_id[x['stream_id']] for x in ordered)
    sync.run_builder(out, baselineOnly=True)
    print('Verified category size', len(chosen), 'total', len(rows), 'linked', sum(bool(x.get('epg_channel_id')) for x in chosen))
    return out


if __name__ == '__main__':
    # Reuse the existing encrypted handoff, QA, rollback and conditional release.
    lineup.sync, lineup.cleanup, lineup.require = sync, cleanup, require
    lineup.transform = transform
    lineup.run(sys.argv[1])
