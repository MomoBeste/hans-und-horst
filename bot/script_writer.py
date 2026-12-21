"""Schreibt mit Claude eine neue Folge der Sketch-Serie (Dialog, Ort, Caption)."""
import json
import os
import re

import requests

API_URL = "https://api.anthropic.com/v1/messages"


BEISPIEL = """Beispiel für den gewünschten Stil (NICHT wiederverwenden, nur als Maßstab):
Titel: Die Selbstbedienungskasse
A: Horst, guck mal! Ich scanne jetzt selber. Wie ein Profi.
B: Hans. Das hier ist Folge drei von „Der Mann gegen die Maschine".
A: Pfff. Banane drauf … Piep! … Zack!
B: „Unerwarteter Artikel im Ablagebereich."
A: Was? Das ist meine Banane!
B: Sie glaubt dir nicht.
A: Ich leg sie nochmal hin … und nochmal …
B: Jetzt kommt gleich die Mitarbeiterin. Die mit dem Blick.
A: Hallo! Die Kasse ist kaputt!
B: Hans … du hast die ganze Zeit deinen Hausschlüssel gescannt.
Warum es funktioniert: Jeder hat an der Selbstbedienungskasse schon mal verloren. Konkrete Details
(„Unerwarteter Artikel im Ablagebereich", „die Mitarbeiterin mit dem Blick") lösen „Ja, genau so ist es!" aus.
Die Pointe ist überraschend, aber logisch."""


def _prompt(cfg: dict, folge: int, bisherige: list[str]) -> str:
    figuren = "\n".join(f"- {f['id']} = {f['name']}: {f['charakter']}" for f in cfg["figuren"])
    gags = "\n".join(f"- {g}" for g in cfg.get("running_gags", []))
    schon = "\n".join(f"- {t}" for t in bisherige[-80:]) or "- (noch keine)"
    return f"""Du bist Autor der deutschen Comedy-Sketch-Serie „{cfg['serien_name']}" für Instagram Reels (20–35 Sekunden, schnelles Tempo).

Figuren:
{figuren}

Running Gags (in etwa jeder dritten Folge EINEN davon, nie mehrere):
{gags}

Humor: {cfg['humor']}

DAS WICHTIGSTE: WIEDERERKENNUNG. Die Zuschauer sollen denken „Das bin ich!" oder „Das ist genau mein Vater!"
und das Reel jemandem schicken. Dafür:
1. Überlege dir zuerst still mindestens 8 alltägliche Situationen, die fast JEDER in Deutschland kennt
   (z. B. Selbstbedienungskasse, Paketbote klingelt nicht, Familien-WhatsApp-Gruppe, Passwort vergessen,
   Parkplatzsuche, „Wir müssen mal wieder was machen", Arztpraxis-Warteschleife, Sonntag alles zu, IKEA-Aufbau,
   Kühlschrank-Inventur, Drucker streikt, Urlaubs-Packliste). Nimm die mit dem stärksten „Ja, genau!"-Effekt,
   die es noch nicht gab.
2. Nutze 2–3 sehr konkrete, echte Details, die jeder schon erlebt oder gehört hat (typische Sätze, Geräusche,
   Ansagen, Gewohnheiten). Konkrete Details sind lustig, allgemeine Aussagen nicht.
3. Die Situation eskaliert leicht, Horst kommentiert trocken, was alle denken.
4. Die letzte Zeile ist eine überraschende, aber logische Pointe. Erkläre den Witz NIE. Keine Moral.
5. Kurze Zeilen (meist 3–10 Wörter), schneller Wechsel, gesprochene Alltagssprache.
6. Schreibe so, dass die Stimmen Emotion bekommen: Ausrufe, Fragen, „Hä?", „Pfff.", „Ach komm!",
   Pausen mit „…". KEINE Regieanweisungen in Klammern oder Sternchen – nur gesprochener Text.

{BEISPIEL}

Schreibe jetzt Folge {folge}.
- {cfg['zeilen_min']}–{cfg['zeilen_max']} Dialogzeilen, meist abwechselnd A und B. Höchstens {cfg['max_woerter']} Wörter insgesamt.
- Zeile 1 ist ein Hook, der sofort klar macht, worum es geht.
- Diese Situationen gab es schon, nimm etwas anderes:
{schon}

REGIE pro Zeile (macht die Animation lebendig, wähle bewusst und abwechslungsreich):
- "mimik" = Gesicht des Sprechers: neutral | freude | genervt | entsetzt | skeptisch | traurig
- "geste" = Geste des Sprechers: unten | hoch | zeigen | verschraenkt | schulterzucken | facepalm
- "reaktion" = Gesicht des ZUHÖRERS während der Zeile (gleiche Auswahl wie mimik) – die Kamera schneidet
  bei starken Reaktionen kurz auf ihn, also gezielt einsetzen (z. B. Horst genervt, Hans entsetzt).
- "schluss" = stumme Reaktion direkt nach der Pointe (Kamera zoomt drauf): wer und mit welchem Gesicht/Geste.
- "pointe_sfx" = Soundeffekt nach der Pointe: badumtss (klassischer Witz) | grillen (peinliche Stille) |
  boing (Slapstick/Überraschung).

Antworte NUR mit JSON:
{{"titel": "kurzer Folgentitel, z. B. 'Die Selbstbedienungskasse'",
  "zeilen": [{{"figur": "A", "text": "...", "mimik": "freude", "geste": "hoch", "reaktion": "skeptisch"}},
             {{"figur": "B", "text": "...", "mimik": "genervt", "geste": "verschraenkt", "reaktion": "neutral"}}],
  "schluss": {{"figur": "B", "mimik": "genervt", "geste": "facepalm"}},
  "pointe_sfx": "badumtss",
  "caption": "1 Satz, der zum Markieren oder Kommentieren einlädt, z. B. 'Markier jemanden, der IMMER so ist 😂'",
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
