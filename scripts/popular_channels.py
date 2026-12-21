"""One-time, inventory-pinned Popular US and UK category release."""
import importlib
import json
import re
import sys

import lineup

cleanup = importlib.import_module('catalogue-cleanup')
sync = cleanup.sync
require = sync.require
PICKS = {
    '27': ('🇺🇸 Popular US', [250,231,140,138,156,158,477,480,218,530,608,1037,1049,1042,1045,1064,1089,663,661,1088,1040,1087,1187,1202,1215,1209,1277,1290,1234,74,84,92,1587]),
    '28': ('🇬🇧 Popular UK', [384,460,382,380,377,383,386,392,393,394,469,967,968,969,971,973,1005,998,994,977,1020,1019,654,646,759,987,1022,1221,1222,1182,1018,97,106,1586]),
}

def transform(assets):
    rows = json.loads(assets[sync.LIVE])
    menu = json.loads(assets[sync.CATEGORIES])
    marker = json.loads(assets[cleanup.MARKER])
    require(marker['categories_sha256'] == sync.sha(assets[sync.CATEGORIES]), 'Unexpected menu')
    require(not set(PICKS) & {str(g['category_id']) for g in menu}, 'Category already present')
    preview = [[i, x['category_id'], x['name']] for i, x in enumerate(rows)
               if str(x['category_id']) != '25' and '://' not in x['name']]
    require(sync.sha(json.dumps(preview).encode()) == 'b4d8a8b24ec537e7f1cb841e243f808126a3512e0b75d5f8b1b9c7aed861ee1c',
            'Non-event inventory changed')
    at = next(i for i, g in enumerate(menu) if str(g['category_id']) == '13') + 1
    origins, labels, new = {}, {}, []
    for offset, (cat, (label, indexes)) in enumerate(PICKS.items()):
        menu.insert(at + offset, {'category_id': cat, 'category_name': label, 'parent_id': 0})
        for i in indexes:
            row = rows[i]
            sid = row['stream_id']
            require(sid not in labels and row.get('epg_channel_id') and
                    str(row['category_id']) not in {'1','2','25','26'}, 'Invalid popular selection')
            origins[str(sid)] = str(row['category_id'])
            labels[sid] = label
            new.append({**row, 'category_id': cat})
    remaining = [x for x in rows if x['stream_id'] not in labels]
    pos = max(i for i, x in enumerate(remaining) if str(x['category_id']) == '13') + 1
    ordered = remaining[:pos] + new + remaining[pos:]
    require(ordered == [x for g in menu for x in ordered if x['category_id'] == g['category_id']], 'Menu order differs')
    out = dict(assets)
    out[sync.CATEGORIES] = sync.encode(menu)
    out[sync.LIVE] = sync.encode(ordered)
    marker['popular_origins'] = origins
    marker['categories_sha256'] = sync.sha(out[sync.CATEGORIES])
    out[cleanup.MARKER] = sync.encode(marker)
    for cat in set(origins.values()) | set(PICKS):
        out[f'catalog/by-category/{cat}.json'] = sync.encode([x for x in ordered if str(x['category_id']) == cat])
    header, *blocks = re.split(rb'(?m)(?=^#EXTINF:)', assets[sync.PLAYLIST])
    by_id = {x['stream_id']: block for x, block in zip(rows, blocks, strict=True)}
    for sid, label in labels.items():
        first, sep, rest = by_id[sid].partition(b'\n')
        first, count = re.subn(rb'group-title="[^"]*"', b'group-title="' + label.encode() + b'"', first)
        require(count == 1, 'Missing M3U group')
        by_id[sid] = first + sep + rest
    out[sync.PLAYLIST] = header + b''.join(by_id[x['stream_id']] for x in ordered)
    sync.run_builder(out, baselineOnly=True)
    print('Verified category size', len(new), 'total', len(rows), 'linked', sum(bool(x.get('epg_channel_id')) for x in new))
    return out


if __name__ == '__main__':
    # Reuse the existing encrypted handoff, QA, rollback and conditional release.
    lineup.sync, lineup.cleanup, lineup.require = sync, cleanup, require
    lineup.transform = transform
    lineup.run(sys.argv[1])
