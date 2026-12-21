"""Holt lizenzfreie Hochformat-Clips von Pexels (kostenloser API-Key)."""
import os
import random

import requests

SEARCH_URL = "https://api.pexels.com/videos/search"
FALLBACK_QUERIES = ["soccer ball grass", "football stadium", "soccer training", "soccer field night"]


def _search(query: str, key: str) -> list[dict]:
    r = requests.get(
        SEARCH_URL,
        headers={"Authorization": key},
        params={"query": query, "orientation": "portrait", "per_page": 15, "size": "medium"},
        timeout=30,
    )
    r.raise_for_status()
    return r.json().get("videos", [])


def _best_file(video: dict) -> str | None:
    files = [f for f in video.get("video_files", [])
             if f.get("file_type") == "video/mp4" and (f.get("height") or 0) >= 1280]
    if not files:
        return None
    # kleinste Datei, die noch mindestens 1280 px hoch ist -> schneller Download
    files.sort(key=lambda f: f["height"])
    return files[0]["link"]


def get_clip(query: str, out_path: str, used_ids: set, min_seconds: float) -> bool:
    key = os.environ["PEXELS_API_KEY"]
    for q in [query] + random.sample(FALLBACK_QUERIES, len(FALLBACK_QUERIES)):
        try:
            videos = _search(q, key)
        except requests.RequestException:
            continue
        random.shuffle(videos)
        for v in videos:
            if v["id"] in used_ids or v.get("duration", 0) < min(min_seconds, 4):
                continue
            link = _best_file(v)
            if not link:
                continue
            with requests.get(link, stream=True, timeout=120) as r:
                r.raise_for_status()
                with open(out_path, "wb") as f:
                    for part in r.iter_content(1 << 20):
                        f.write(part)
            used_ids.add(v["id"])
            return True
    return False
