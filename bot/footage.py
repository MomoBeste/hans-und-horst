"""Holt optional einen lizenzfreien Hintergrund-Clip.

Reihenfolge: Pixabay (PIXABAY_API_KEY) -> Pexels (PEXELS_API_KEY) -> keiner.
Ohne Schlüssel zeichnet render.py eine eigene Comic-Kulisse.
"""
import os
import random

import requests


def _download(url: str, out_path: str) -> None:
    with requests.get(url, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(out_path, "wb") as f:
            for part in r.iter_content(1 << 20):
                f.write(part)


def _pixabay(query: str, key: str) -> str | None:
    r = requests.get("https://pixabay.com/api/videos/",
                     params={"key": key, "q": query, "per_page": 20, "safesearch": "true"},
                     timeout=30)
    r.raise_for_status()
    hits = r.json().get("hits", [])
    random.shuffle(hits)
    for h in hits:
        if h.get("duration", 0) < 5:
            continue
        for size in ("large", "medium"):
            v = h.get("videos", {}).get(size, {})
            if v.get("url") and (v.get("height") or 0) >= 720:
                return v["url"]
    return None


def _pexels(query: str, key: str) -> str | None:
    r = requests.get("https://api.pexels.com/videos/search", headers={"Authorization": key},
                     params={"query": query, "orientation": "portrait", "per_page": 15}, timeout=30)
    r.raise_for_status()
    videos = r.json().get("videos", [])
    random.shuffle(videos)
    for v in videos:
        files = sorted((f for f in v.get("video_files", [])
                        if f.get("file_type") == "video/mp4" and (f.get("height") or 0) >= 1280),
                       key=lambda f: f["height"])
        if files and v.get("duration", 0) >= 5:
            return files[0]["link"]
    return None


def get_clip(query: str, out_path: str, used_ids: set | None = None, min_seconds: float = 5) -> bool:
    sources = []
    if os.environ.get("PIXABAY_API_KEY"):
        sources.append((_pixabay, os.environ["PIXABAY_API_KEY"]))
    if os.environ.get("PEXELS_API_KEY"):
        sources.append((_pexels, os.environ["PEXELS_API_KEY"]))
    if not sources:
        print("    Kein Video-Schlüssel hinterlegt – zeichne eigene Kulisse.")
        return False

    simple = " ".join(query.split()[:1])  # Fallback: nur das erste Wort, z. B. "kitchen"
    for fetch, key in sources:
        for q in dict.fromkeys([query, simple]):
            try:
                url = fetch(q, key)
                if url:
                    _download(url, out_path)
                    return True
            except requests.RequestException as e:
                print(f"    Clip-Suche fehlgeschlagen ({q}): {e}")
    return False
