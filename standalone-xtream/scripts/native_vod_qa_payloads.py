"""Verify native VOD payloads in QA R2 without logging title or credential data."""
import json
from urllib.parse import urlsplit
from urllib.request import build_opener, Request

from native_vod_qa_archive import QA, PREFIX, RELEASE, checked, manifest, refresh


def run():
    s3 = refresh.storage()
    pointer = json.loads(refresh.read_bytes(s3, QA, "vod/current.json") or b"{}")
    if pointer.get("release") != RELEASE:
        raise RuntimeError("QA VOD active pointer is missing or unexpected")
    entries = manifest(refresh.read_bytes(s3, QA, PREFIX + "manifest.json"))

    def read(key):
        return json.loads(checked(refresh.read_bytes(s3, QA, PREFIX + key), entries[key]))

    arts = []
    for kind, id_name, icon_field, count in (
        ("movie", "stream_id", "stream_icon", 5142),
        ("series", "series_id", "cover", 1641),
    ):
        rows = read(f"{kind}/list/all.json")
        categories = read(f"{kind}/categories.json")
        group_ids = {str(group["category_id"]) for group in categories}
        if not group_ids or len({int(row[id_name]) for row in rows}) != count or len(rows) != count:
            raise RuntimeError(f"Invalid {kind} list count, category list or duplicate ID")
        uncategorized = 0
        for row in rows:
            primary = str(row["category_id"])
            memberships = [str(category) for category in row["category_ids"]]
            # The archived builder uses the Xtream sentinel 0 for titles
            # that did not meet any curated category's inclusion rules.
            if primary == "0" and not memberships:
                uncategorized += 1
                continue
            if not memberships or primary != memberships[0] or not set(memberships) <= group_ids:
                raise RuntimeError(f"Invalid {kind} category membership")
        print(f"{kind}: {uncategorized} approved titles without a curated category")
        sample = next(row for row in rows if urlsplit(row[icon_field] or "").hostname == "image.tmdb.org")
        stable_id = sample[id_name]
        info = read(f"{kind}/detail/{stable_id}.json")
        if not info.get("info", {}).get("plot"):
            raise RuntimeError(f"{kind} sample is missing synopsis metadata")
        if kind == "movie":
            playback_id = stable_id
            ext = sample["container_extension"]
            if info["movie_data"]["stream_id"] != stable_id:
                raise RuntimeError("Sample movie detail ID differs from list")
        else:
            seasons = {int(season["season_number"]) for season in info["seasons"]}
            if not seasons or seasons != {int(key) for key in info["episodes"]}:
                raise RuntimeError("Sample series season navigation is inconsistent")
            episode = next(iter(info["episodes"].values()))[0]
            playback_id, ext = int(episode["id"]), episode["container_extension"]
            if not episode["episode_num"]:
                raise RuntimeError("Sample episode coordinate is invalid")
        shard = read(f"{kind}/play/{int(playback_id) % 256:03d}.json")
        if shard[str(playback_id)]["ext"] != ext:
            raise RuntimeError(f"Sample {kind} playback mapping differs from metadata")
        arts.append(sample[icon_field])
        print(f"{kind}: {count} unique stable IDs, {len(categories)} categories, sample details and playback mapping verified")
    opener = build_opener(refresh.NoRedirect())
    for url in arts:
        origin = urlsplit(url)
        if origin.scheme != "https" or origin.username or origin.password or origin.query:
            raise RuntimeError("Unexpected sample poster URL")
        request = Request(url, headers={"Range": "bytes=0-1023"})
        with opener.open(request, timeout=15) as response:
            if not response.headers.get_content_type().startswith("image/") or not response.read(1024):
                raise RuntimeError("Sample poster host did not return image bytes")
    print("Movie and series poster image delivery verified")


if __name__ == "__main__":
    try:
        run()
    except Exception as error:
        raise SystemExit(str(error) if type(error) is RuntimeError else type(error).__name__) from None
