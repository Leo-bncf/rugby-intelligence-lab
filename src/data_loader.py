# Loading the data: my reference tables and the raw World Rugby statistics.
#
# World Rugby's terms allow personal, non-commercial use only. So I download each
# file ONCE, keep it on my computer (data/raw is never shared or put on GitHub) and
# work from that copy. A small "manifest" file records where and when every file
# came from, plus its SHA-256 fingerprint, so I can check later that no file was changed.

import hashlib
import json
import os
import time
import urllib.request
from datetime import datetime, timezone

import pandas as pd

# Folders of the project
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REFERENCE_DIR = os.path.join(PROJECT_ROOT, "data", "reference")
RAW_DIR = os.path.join(PROJECT_ROOT, "data", "raw", "world_rugby")
PROCESSED_DIR = os.path.join(PROJECT_ROOT, "data", "processed")
DERIVED_DIR = os.path.join(PROJECT_ROOT, "data", "derived")

MATCHES_CSV = os.path.join(REFERENCE_DIR, "france_rwc2023_matches.csv")
TOURNAMENT_CSV = os.path.join(REFERENCE_DIR, "rwc2023_matches.csv")
DICTIONARY_CSV = os.path.join(REFERENCE_DIR, "data_dictionary.csv")
MANIFEST_CSV = os.path.join(RAW_DIR, "manifest.csv")

# Web addresses of World Rugby's match centre data
API = "https://api.wr-rims-prod.pulselive.com/rugby/v3"
COMPETITION = "Men's Rugby World Cup 2023"


# ---------------------------------------------------------------------------
# Reference tables (written by me, safe to share)
# ---------------------------------------------------------------------------
def load_matches():
    # France's five matches: ids, date, stage, venue and score.
    return pd.read_csv(MATCHES_CSV, parse_dates=["date"])


def load_tournament_matches():
    # All 48 matches of the 2023 World Cup.
    return pd.read_csv(TOURNAMENT_CSV, parse_dates=["date"])


def load_data_dictionary():
    # One line per variable: name, feed key, unit, definition.
    return pd.read_csv(DICTIONARY_CSV, keep_default_na=False)


# ---------------------------------------------------------------------------
# Downloading (once) and reading the raw files
# ---------------------------------------------------------------------------
def download_once(file_name, url):
    # Download url into data/raw/world_rugby/file_name, unless I already have it.
    path = os.path.join(RAW_DIR, file_name)
    if os.path.exists(path):
        return path

    request = urllib.request.Request(url, headers={"User-Agent": "rugby-student-project (non-commercial)"})
    response = urllib.request.urlopen(request, timeout=30)
    content = response.read()
    json.loads(content)  # stops here with an error if the answer is not valid JSON

    os.makedirs(RAW_DIR, exist_ok=True)
    with open(path, "wb") as f:
        f.write(content)
    add_to_manifest(file_name, url, content)
    time.sleep(1)  # wait one second between downloads, to be polite to the server
    return path


def add_to_manifest(file_name, url, content):
    new_line = {
        "file": file_name,
        "source_url": url,
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sha256": hashlib.sha256(content).hexdigest(),
        "bytes": len(content),
    }
    if os.path.exists(MANIFEST_CSV):
        manifest = pd.read_csv(MANIFEST_CSV)
        manifest = manifest[manifest["file"] != file_name]  # replace an old line for the same file
    else:
        manifest = pd.DataFrame()
    manifest = pd.concat([manifest, pd.DataFrame([new_line])], ignore_index=True)
    manifest = manifest.sort_values("file")
    manifest.to_csv(MANIFEST_CSV, index=False)


def raw_path(match_id):
    return os.path.join(RAW_DIR, f"match_{match_id}_stats.json")


def fetch_match_stats(match_id):
    return download_once(f"match_{match_id}_stats.json", f"{API}/match/{match_id}/stats")


def timeline_path(match_id):
    return os.path.join(RAW_DIR, f"match_{match_id}_timeline.json")


def fetch_match_timeline(match_id):
    # Every event of the match (tackles, rucks, kicks, lineouts, tries, substitutions...)
    # with its time, its player and its place on the pitch.
    return download_once(f"match_{match_id}_timeline.json", f"{API}/match/{match_id}/timeline")


def load_raw_timeline(match_id):
    path = timeline_path(match_id)
    if not os.path.exists(path):
        raise FileNotFoundError(f"{path} is missing. Run: python scripts/build_events.py")
    with open(path) as f:
        return json.load(f)


def fetch_match_list(start="2023-09-08", end="2023-10-28"):
    # The match list comes in pages of 100 matches. I read pages until there are no more.
    all_matches = []
    page = 0
    while True:
        url = (f"{API}/match?startDate={start}&endDate={end}&sort=asc&pageSize=100"
               f"&sports=mru&states=C&page={page}")
        path = download_once(f"match_list_{start}_{end}_p{page}.json", url)
        with open(path) as f:
            data = json.load(f)
        all_matches = all_matches + data["content"]
        page = page + 1
        if page >= data["pageInfo"]["numPages"]:
            return all_matches


def fetch_rankings(date="2023-09-04"):
    # World Rugby ranking on a given day. 4 September 2023 is 4 days before the World Cup.
    path = download_once(f"rankings_{date}.json", f"{API}/rankings/mru?date={date}")
    with open(path) as f:
        data = json.load(f)
    rows = []
    for entry in data["entries"]:
        rows.append({"team": entry["team"]["name"], "rank": entry["pos"], "rating_points": entry["pts"]})
    return pd.DataFrame(rows)


def load_raw_match(match_id):
    path = raw_path(match_id)
    if not os.path.exists(path):
        raise FileNotFoundError(f"{path} is missing. Run: python scripts/build_dataset.py")
    with open(path) as f:
        return json.load(f)


def verify_raw_hashes():
    # Recompute the fingerprint of every raw file and compare it with the manifest.
    manifest = pd.read_csv(MANIFEST_CSV)
    fingerprints_now = []
    for file_name in manifest["file"]:
        with open(os.path.join(RAW_DIR, file_name), "rb") as f:
            fingerprints_now.append(hashlib.sha256(f.read()).hexdigest())
    manifest["sha256_now"] = fingerprints_now
    manifest["unchanged"] = manifest["sha256"] == manifest["sha256_now"]
    return manifest
