"""Täglicher Sketch-Bot: Folge schreiben -> Stimmen -> Ort-Clip -> Figuren -> Video -> Instagram."""
import argparse
import datetime as dt
import json
import os
import subprocess
import sys
import tempfile

import requests

sys.path.insert(0, os.path.dirname(__file__))
from characters import GESTEN, MIMIK  # noqa: E402
from sfx import EFFEKTE  # noqa: E402
from instagram import publish_reel, refresh_token  # noqa: E402
from render import assemble  # noqa: E402
from script_writer import write_script  # noqa: E402
from tts import speak  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HISTORY = os.path.join(ROOT, "data", "history.json")
OUT_DIR = os.path.join(ROOT, "output")


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def _ok(value, allowed, default):
    return value if value in allowed else default


def build_caption(script: dict, cfg: dict) -> str:
    tags = []
    for t in script.get("hashtags", []) + cfg.get("feste_hashtags", []):
        t = "#" + t.lstrip("#").replace(" ", "")
        if t.lower() not in (x.lower() for x in tags):
            tags.append(t)
    head = f"{cfg['serien_name']} – Folge {script['folge']}: {script['titel']}"
    return f"{head}\n\n{script['caption'].strip()}\n\n{' '.join(tags[:15])}"


def upload_to_release(video_path: str, tag: str):
    """Legt das Video als GitHub-Release-Datei ab und liefert eine Funktion für eine frische Direkt-URL."""
    repo = os.environ["GITHUB_REPOSITORY"]
    subprocess.run(["gh", "release", "create", tag, video_path, "--repo", repo,
                    "--title", tag, "--notes", "Automatisch erstelltes Reel"], check=True)
    public_url = f"https://github.com/{repo}/releases/download/{tag}/{os.path.basename(video_path)}"

    def fresh_url() -> str:
        r = requests.head(public_url, allow_redirects=False, timeout=30)
        return r.headers.get("Location", public_url)

    return fresh_url


def cleanup_releases(keep: int = 10) -> None:
    repo = os.environ["GITHUB_REPOSITORY"]
    out = subprocess.run(["gh", "release", "list", "--repo", repo, "--limit", "100",
                          "--json", "tagName", "-q", ".[].tagName"],
                         capture_output=True, text=True).stdout.split()
    for tag in sorted(t for t in out if t.startswith("reel-"))[:-keep]:
        subprocess.run(["gh", "release", "delete", tag, "--repo", repo, "--yes", "--cleanup-tag"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="Video erstellen, aber nicht hochladen")
    args = ap.parse_args()

    cfg = load_json(os.path.join(ROOT, "config.json"), {})
    figs = {f["id"]: f for f in cfg["figuren"]}
    history = load_json(HISTORY, [])
    os.makedirs(OUT_DIR, exist_ok=True)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d-%H%M")

    print("1/5 Folge schreiben …")
    script = write_script(cfg, history)
    title = f"{cfg['serien_name']} · {script['titel']}"
    print(f"    Folge {script['folge']}: {script['titel']}")

    work = tempfile.mkdtemp(prefix="reel_")
    print("2/5 Stimmen aufnehmen …")
    lines, zeilen = [], script["zeilen"]
    for i, z in enumerate(zeilen):
        f = figs[z["figur"]]
        audio = os.path.join(work, f"voice_{i}.mp3")
        prev = zeilen[i - 1]["text"] if i > 0 else ""
        nxt = zeilen[i + 1]["text"] if i + 1 < len(zeilen) else ""
        words = speak(z["text"], f, audio, prev, nxt)
        lines.append({"figur": z["figur"], "text": z["text"], "audio": audio, "words": words,
                      "mimik": _ok(z.get("mimik"), MIMIK, "neutral"),
                      "geste": _ok(z.get("geste"), GESTEN, None),
                      "reaktion": _ok(z.get("reaktion"), MIMIK, "neutral"),
                      "reaktion_geste": _ok(z.get("reaktion_geste"), GESTEN, None)})
        print(f"    {f['name']}: {z['text']}")

    print("3/5 Animation rendern …")
    s = script.get("schluss") or {}
    other = [k for k in figs if k != zeilen[-1]["figur"]][0]
    schluss = {"figur": s.get("figur") if s.get("figur") in figs else other,
               "mimik": _ok(s.get("mimik"), MIMIK, "genervt"),
               "geste": _ok(s.get("geste"), GESTEN, None)}
    sfx = _ok(script.get("pointe_sfx"), EFFEKTE, "badumtss")
    video = os.path.join(OUT_DIR, "reel.mp4")
    length = assemble(work, lines, figs, title, schluss, sfx,
                      os.path.join(ROOT, "assets", "music"), cfg.get("musik_lautstaerke", 0.08), video)
    caption = build_caption(script, cfg)
    with open(os.path.join(OUT_DIR, "caption.txt"), "w", encoding="utf-8") as fh:
        fh.write(caption)
    print(f"    {length:.1f} s, gespeichert unter {video}")

    entry = {"folge": script["folge"], "datum": stamp, "titel": script["titel"],
             "laenge_s": round(length, 1), "veroeffentlicht": False}

    if args.dry_run:
        print("5/5 Testlauf: kein Upload.")
    else:
        print("5/5 Bei Instagram veröffentlichen …")
        url_provider = upload_to_release(video, f"reel-{stamp}")
        result = publish_reel(url_provider, caption, cfg.get("ki_kennzeichnung", True))
        entry.update(veroeffentlicht=True, **result)
        print(f"    Online: {result.get('permalink')}")
        cleanup_releases()
        new_token = refresh_token()
        if new_token:
            with open(os.path.join(OUT_DIR, "new_token.txt"), "w") as fh:
                fh.write(new_token)

        # Nur veröffentlichte Folgen zählen für die Nummerierung
        history.append(entry)
        os.makedirs(os.path.dirname(HISTORY), exist_ok=True)
        with open(HISTORY, "w", encoding="utf-8") as fh:
            json.dump(history, fh, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
