"""Activate only the QA Worker after parity checks, with automatic QA rollback."""
import os
from pathlib import Path
import re

import vod_worker_trial as trial

trial.WORKER = "loungetv-xtream-standalone-qa"
trial.ORIGIN = "https://xtream-qa.loungetv.nz"
trial.BASE = "ad8494b3-1905-4205-99dd-4af8c25c08a4"
trial.EXPECTED_FLAGS = {"ENABLE_VOD": "true"}


def main():
    if trial.current() != {trial.BASE: 100}:
        raise RuntimeError("QA Worker baseline changed")
    log = Path(os.environ["RUNNER_TEMP"], "native-vod-qa-upload.log").read_text()
    versions = re.findall(r"Version ID:\s*([0-9a-f-]{36})", log)
    if len(versions) != 1 or versions[0] == trial.BASE:
        raise RuntimeError("Wrangler did not return exactly one new version ID")
    trial.CANDIDATE = versions[0]
    old, _ = trial.bindings(trial.BASE)
    if old["ASSETS"].get("bucket_name") != "loungetv-xtream-private":
        raise RuntimeError("Unexpected QA bucket binding")
    if old["DB"].get("id") != "4f880ec7-f02d-4c52-836e-884ac4e5f21b":
        raise RuntimeError("Unexpected QA D1 binding")
    trial.main()
    code, body = trial.probe("/health")
    if code != 200 or body.get("version") != "m3u-v1":
        raise RuntimeError("QA gateway unexpected version label")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        raise SystemExit(str(error) if type(error) is RuntimeError else type(error).__name__) from None
