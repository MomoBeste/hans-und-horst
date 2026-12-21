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


def _ask(model: str, prompt: str) -> str:
    resp = requests.post(
        API_URL,
        headers={
            "x-api-key": os.environ["ANTHROPIC_API_KEY"],
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        },
        json={
            "model": model,
            "max_tokens": 16000,  # genug Platz, auch wenn das Modell vorher intern nachdenkt
            "messages": [{"role": "user", "content": prompt}],
        },
        timeout=300,
    )
    if resp.status_code >= 400:
        raise RuntimeError(f"Claude-API-Fehler {resp.status_code}: {resp.text[:500]}")
    data = resp.json()
    text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
    if not text.strip():
        typen = [b.get("type") for b in data.get("content", [])]
        raise RuntimeError(f"Leere Antwort (stop_reason={data.get('stop_reason')}, Blöcke={typen})")
    return text


def _parse(text: str) -> dict:
    text = re.sub(r"```(?:json)?", "", text)
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise RuntimeError(f"Kein JSON in der Antwort:\n{text[:800]}")
    return json.loads(text[start:end + 1])


def write_script(cfg: dict, history: list[dict]) -> dict:
    folge = len(history) + 1
    titel = [h.get("titel", "") for h in history]
    prompt = _prompt(cfg, folge, titel)
    modelle = list(dict.fromkeys([cfg.get("claude_modell", "claude-sonnet-5-5"), "claude-haiku-5-5"]))

    ids = {f["id"] for f in cfg["figuren"]}
    fehler = []
    for model in modelle:
        for versuch in range(2):
            try:
                script = _parse(_ask(model, prompt))
                zeilen = [z for z in script.get("zeilen", [])
                          if z.get("figur") in ids and z.get("text", "").strip()]
                if len(zeilen) < 4:
                    raise RuntimeError(f"Skript zu kurz: {script}")
                script["zeilen"] = zeilen
                script["folge"] = folge
                print(f"    (geschrieben mit {model})")
                return script
            except (RuntimeError, ValueError, requests.RequestException) as e:
                fehler.append(f"{model} Versuch {versuch + 1}: {e}")
                print(f"    {fehler[-1]}")
    raise RuntimeError("Drehbuch konnte nicht erstellt werden:\n" + "\n".join(fehler))
