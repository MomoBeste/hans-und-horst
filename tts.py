"""Sprecherstimmen mit edge-tts (kostenlos) inkl. Wort-Zeitstempeln für Untertitel."""
import asyncio

import edge_tts


async def _speak(text: str, voice: str, rate: str, pitch: str, out_path: str) -> list[dict]:
    words = []
    communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, boundary="WordBoundary")
    with open(out_path, "wb") as f:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                words.append({
                    "text": chunk["text"],
                    "start": chunk["offset"] / 10_000_000,
                    "end": (chunk["offset"] + chunk["duration"]) / 10_000_000,
                })
    return words


def speak(text: str, voice: str, out_path: str, rate: str = "+0%", pitch: str = "+0Hz") -> list[dict]:
    """Erzeugt eine MP3 und gibt die Wörter mit Start/Ende in Sekunden zurück."""
    for versuch in range(3):
        try:
            return asyncio.run(_speak(text, voice, rate, pitch, out_path))
        except Exception:
            if versuch == 2:
                raise
    return []
