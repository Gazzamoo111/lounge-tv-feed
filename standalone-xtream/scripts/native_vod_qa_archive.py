"""Verify and transfer the immutable Issue 29 VOD archive between private R2 buckets."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import sys
import tarfile
import tempfile

from cryptography.fernet import Fernet
from base64 import urlsafe_b64encode

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "vod"))
import refresh

RELEASE = "v0474549ed95eb581b84507c4"
PREFIX = f"vod/releases/{RELEASE}/"
ARCHIVE = Path("native-vod-qa.bundle")
PRODUCTION = "loungetv-xtream-production-private"
QA = "loungetv-xtream-private"


def cipher():
    # Use the same protected transfer secret as the existing catalogue QA workflow.
    secret = os.environ["LTV_CATALOGUE_D1_TOKEN"]
    if not secret:
        raise RuntimeError("Protected transfer secret absent")
    context = f"issue29-native-vod:{os.environ['GITHUB_RUN_ID']}"
    return Fernet(urlsafe_b64encode(sha256((context + "\0" + secret).encode()).digest()))


def manifest(raw):
    if not raw or "v" + sha256(raw).hexdigest()[:24] != RELEASE:
        raise RuntimeError("Archived VOD release digest mismatch")
    entries = json.loads(raw)
    if len(entries) != 7336 or any(
        not re.fullmatch(r"(?:counts\.json|playlist\.m3u|(?:movie|series)/(?:categories\.json|list/(?:all|\d+)\.json|(?:detail|play)/\d+\.json))", key)
        or not re.fullmatch(r"[a-f0-9]{64}", digest)
        for key, digest in entries.items()
    ):
        raise RuntimeError("Unexpected archive manifest")
    return entries


def checked(raw, digest):
    if raw is None or sha256(raw).hexdigest() != digest:
        raise RuntimeError("Archived VOD object digest mismatch")
    return raw


def export_archive(s3):
    raw = refresh.read_bytes(s3, PRODUCTION, PREFIX + "manifest.json")
    entries = manifest(raw)

    def fetch(item):
        key, digest = item
        return key, checked(refresh.read_bytes(s3, PRODUCTION, PREFIX + key), digest)

    with tempfile.TemporaryFile() as bundle:
        with tarfile.open(fileobj=bundle, mode="w:gz") as archive:
            add(archive, "manifest.json", raw)
            with ThreadPoolExecutor(max_workers=8) as pool:
                for index, (key, data) in enumerate(pool.map(fetch, entries.items()), 1):
                    add(archive, key, data)
                    if index % 1000 == 0 or index == len(entries):
                        print(f"Verified {index}/{len(entries)} source objects", flush=True)
        bundle.seek(0)
        ARCHIVE.write_bytes(cipher().encrypt(bundle.read()))


def add(archive, key, data):
    entry = tarfile.TarInfo(key)
    entry.size = len(data)
    archive.addfile(entry, io.BytesIO(data))


def stage_archive(s3):
    with tempfile.TemporaryDirectory() as tmp:
        output = Path(tmp)
        with tarfile.open(fileobj=io.BytesIO(cipher().decrypt(ARCHIVE.read_bytes())), mode="r:gz") as archive:
            raw = archive.extractfile("manifest.json").read()
            entries = manifest(raw)
            for key, digest in entries.items():
                target = output / key
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(checked(archive.extractfile(key).read(), digest))
        counts = json.loads((output / "counts.json").read_bytes())
        for key, expected in {"movies": 5142, "series": 1641, "episodes": 48369}.items():
            if counts.get(key) != expected:
                raise RuntimeError("Unexpected archived VOD catalogue count")
        print("Approved catalogue counts: 5142 movies, 1641 series, 48369 episodes", flush=True)
        baseline = refresh.read_bytes(s3, QA, "current.json")
        if not baseline:
            raise RuntimeError("Missing QA live/guide pointer")
        active_vod = refresh.read(s3, QA, refresh.POINTER)
        refresh.publish(s3, QA, output, active_vod, bootstrap=True)
        if refresh.read_bytes(s3, QA, "current.json") != baseline:
            raise RuntimeError("QA live/guide pointer changed during archive stage")
        print("QA live and guide pointer byte parity verified", flush=True)


if __name__ == "__main__":
    try:
        {"export": export_archive, "stage": stage_archive}[sys.argv[1]](refresh.storage())
    except Exception as error:
        raise SystemExit(str(error) if type(error) is RuntimeError else type(error).__name__) from None
