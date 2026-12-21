"""Sprecherstimmen mit Wort-Zeitstempeln (für Untertitel und Mundbewegung).

ElevenLabs (ELEVENLABS_API_KEY gesetzt): ausdrucksstarke Stimmen, exakte Zeitstempel.
Sonst: kostenlose Microsoft-Stimme über edge-tts als Notlösung.
"""
import asyncio
import base64
import os
import time

import requests


# ---------- ElevenLabs ----------
def _words_from_alignment(al: dict) -> list[dict]:
    chars = al.get("characters", [])
    starts = al.get("character_start_times_seconds", [])
    ends = al.get("character_end_times_seconds", [])
    words, cur, w_start, w_end = [], "", None, None
    for ch, s, e in zip(chars, starts, ends):
        if ch.isspace():
            if cur:
                words.append({"text": cur, "start": w_start, "end": w_end})
            cur, w_start = "", None
            continue
        if not cur:
            w_start = s
        cur += ch
        w_end = e
    if cur:
        words.append({"text": cur, "start": w_start, "end": w_end})
    return words


def _elevenlabs(text: str, fig: dict, out_path: str, prev: str, nxt: str) -> list[dict]:
    el = fig.get("elevenlabs", {})
    body = {
        "text": text,
        "model_id": el.get("modell", "eleven_multilingual_v2"),
        "voice_settings": {
            "stability": el.get("stabilitaet", 0.3),          # niedriger = lebendiger
            "similarity_boost": 0.8,
            "style": el.get("stil", 0.5),                      # höher = mehr Ausdruck
            "use_speaker_boost": True,
            "speed": el.get("tempo", 1.0),
        },
        "previous_text": prev or None,
        "next_text": nxt or None,
    }
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{el['voice_id']}/with-timestamps"
    for versuch in range(3):
        r = requests.post(url, json=body, timeout=120,
                          headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"],
                                   "Content-Type": "application/json"},
                          params={"output_format": "mp3_44100_128"})
        if r.status_code == 200:
            data = r.json()
            with open(out_path, "wb") as f:
                f.write(base64.b64decode(data["audio_base64"]))
            return _words_from_alignment(data.get("alignment") or {})
        if versuch == 2 or r.status_code in (401, 403):
            raise RuntimeError(f"ElevenLabs-Fehler {r.status_code}: {r.text[:400]}")
        time.sleep(5)
    return []


# ---------- edge-tts (kostenlos, Notlösung) ----------
async def _edge(text: str, voice: str, rate: str, pitch: str, out_path: str) -> list[dict]:
    import edge_tts
    words = []
    communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, boundary="WordBoundary")
    with open(out_path, "wb") as f:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                words.append({"text": chunk["text"],
                              "start": chunk["offset"] / 10_000_000,
                              "end": (chunk["offset"] + chunk["duration"]) / 10_000_000})
    return words


def speak(text: str, fig: dict, out_path: str, prev: str = "", nxt: str = "") -> list[dict]:
    """Erzeugt eine MP3 für eine Dialogzeile und gibt die Wörter mit Start/Ende (Sekunden) zurück."""
    if os.environ.get("ELEVENLABS_API_KEY") and fig.get("elevenlabs", {}).get("voice_id"):
        return _elevenlabs(text, fig, out_path, prev, nxt)
    for versuch in range(3):
        try:
            return asyncio.run(_edge(text, fig["stimme"], fig.get("tempo", "+0%"),
                                     fig.get("tonhoehe", "+0Hz"), out_path))
        except Exception:
            if versuch == 2:
                raise
    return []


def speech_intervals(words: list[dict], gap: float = 0.15) -> list[tuple[float, float]]:
    """Fasst Wörter zu Sprechphasen zusammen (für die Mundbewegung)."""
    out = []
    for w in words:
        s, e = w["start"], w["end"]
        if out and s - out[-1][1] <= gap:
            out[-1] = (out[-1][0], max(out[-1][1], e))
        else:
            out.append((s, e))
    return out
