"""Schreibt mit Claude eine neue Folge der Sketch-Serie (Dialog, Ort, Caption)."""
import json
import os
import re

import requests

API_URL = "https://api.anthropic.com/v1/messages"


def _prompt(cfg: dict, folge: int, bisherige: list[str]) -> str:
    figuren = "\n".join(f"- {f['id']} = {f['name']}: {f['charakter']}" for f in cfg["figuren"])
    gags = "\n".join(f"- {g}" for g in cfg.get("running_gags", []))
    schon = "\n".join(f"- {t}" for t in bisherige[-80:]) or "- (noch keine)"
    return f"""Du bist Autor der Comedy-Sketch-Serie „{cfg['serien_name']}" für Instagram Reels (30–50 Sekunden).

Figuren:
{figuren}

Running Gags (in etwa jeder zweiten Folge einen davon einbauen, nie alle auf einmal):
{gags}

Humor: {cfg['humor']}

Schreibe Folge {folge}.
- Eine konkrete Alltagssituation an EINEM Ort, die viele Leute aus eigener Erfahrung kennen.
- Zeile 1 ist ein Hook, der sofort neugierig macht.
- {cfg['zeilen_min']}–{cfg['zeilen_max']} Dialogzeilen, abwechselnd A und B (zweimal hintereinander dieselbe Figur ist erlaubt, aber selten).
- Insgesamt höchstens {cfg['max_woerter']} Wörter. Kurze, gesprochene Sätze, keine Regieanweisungen im Text.
- Eine klare Pointe am Ende, die überrascht. Die letzte Zeile ist die Pointe – KEIN „Folg uns"-Satz.
- Diese Folgen gab es schon, wähle eine andere Situation:
{schon}

Antworte NUR mit JSON:
{{"titel": "kurzer Folgentitel, z. B. 'Im Baumarkt'",
  "ort_suchbegriff": "englischer Stock-Video-Suchbegriff für den Ort, 2–3 Wörter, z. B. 'hardware store aisle'",
  "zeilen": [{{"figur": "A", "text": "..."}}, {{"figur": "B", "text": "..."}}],
  "caption": "1–2 Sätze, die zum Kommentieren einladen (z. B. eine Frage an die Zuschauer), 1–2 Emojis",
  "hashtags": ["#tag1", "#tag2", "#tag3", "#tag4"]}}"""


def write_script(cfg: dict, history: list[dict]) -> dict:
    folge = len(history) + 1
    titel = [h.get("titel", "") for h in history]
    resp = requests.post(
        API_URL,
        headers={
            "x-api-key": os.environ["ANTHROPIC_API_KEY"],
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        },
        json={
            "model": cfg.get("claude_modell", "claude-sonnet-5-5"),
            "max_tokens": 2000,
            "messages": [{"role": "user", "content": _prompt(cfg, folge, titel)}],
        },
        timeout=120,
    )
    resp.raise_for_status()
    text = "".join(b.get("text", "") for b in resp.json()["content"] if b.get("type") == "text")
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        raise RuntimeError(f"Claude hat kein JSON geliefert:\n{text}")
    script = json.loads(match.group(0))

    ids = {f["id"] for f in cfg["figuren"]}
    zeilen = [z for z in script.get("zeilen", []) if z.get("figur") in ids and z.get("text", "").strip()]
    if len(zeilen) < 4:
        raise RuntimeError(f"Skript zu kurz oder fehlerhaft: {script}")
    script["zeilen"] = zeilen
    script["folge"] = folge
    return script
