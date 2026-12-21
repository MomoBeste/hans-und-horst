# Sketch-Reel-Bot: „Hans & Horst"

Erstellt jeden Tag automatisch eine neue Folge der Comedy-Serie „Hans & Horst" als Instagram Reel (30–50 s, Hochformat) und veröffentlicht sie:

1. **Drehbuch** – Claude schreibt einen Alltags-Sketch: Hook, 8–12 Dialogzeilen, Pointe, Running Gags. Keine Situation kommt doppelt (siehe `data/history.json`), die Folgen werden durchnummeriert.
2. **Stimmen** – Hans (Optimist) und Horst (Pessimist) haben je eine eigene deutsche KI-Stimme (edge-tts, kostenlos).
3. **Ort** – ein passender, lizenzfreier Hintergrund-Clip von Pexels (Baumarkt, Supermarkt, Küche …).
4. **Figuren** – beide Figuren werden vom Bot selbst gezeichnet, sehen also in jeder Folge gleich aus. Wer spricht, bewegt den Mund und wird hervorgehoben.
5. **Video** – ffmpeg schneidet alles zu 1080×1920, mit Untertiteln in der Farbe der jeweiligen Figur und dem Folgentitel oben.
6. **Upload** – über die offizielle Instagram API, mit KI-Kennzeichnung.

Läuft kostenlos auf GitHub Actions, täglich um 17:05 Uhr (Winterzeit) bzw. 18:05 Uhr (Sommerzeit).

**Laufende Kosten:** nur die Claude-API, ca. 1–2 Cent pro Folge. Pexels, edge-tts und GitHub Actions (öffentliches Repo) sind kostenlos.

---

## Einrichtung (ca. 45 Minuten, einmalig)

### 1. Instagram auf Creator-Konto umstellen
Instagram-App → Profil → ☰ → **Kontotyp und Tools** → **Zu professionellem Konto wechseln** → **Creator**. Kostenlos, jederzeit umkehrbar. Ohne professionelles Konto erlaubt Instagram keine automatischen Uploads.

### 2. Meta-App anlegen und Zugangstoken holen
1. Auf [developers.facebook.com](https://developers.facebook.com) als Entwickler registrieren → **Meine Apps → App erstellen** → Anwendungsfall **Sonstiges** → Typ **Business** → Name + E-Mail.
   Falls Meta ein **Business-Portfolio** verlangt: einfach eins anlegen (Name z. B. „Hans und Horst“).
2. Im Dashboard bei **Instagram** auf **Einrichten** → dann **API-Einrichtung mit Unified Login** wählen.
3. **Zugriffstokens generieren → Konto hinzufügen** → dein Instagram-Konto als **Instagram-Tester** einladen.
4. Einladung annehmen: instagram.com im Browser → **Einstellungen → Website-Berechtigungen → Apps und Websites → Tester-Einladungen** → Annehmen.
5. Zurück im Dashboard neben dem Konto **Token generieren** → einloggen → Token kopieren (wird nur einmal angezeigt) → `IG_ACCESS_TOKEN`.
6. Instagram-ID abrufen (TOKEN ersetzen):
   `https://graph.facebook.com/v26.0/me/assigned_instagram_accounts?fields=id,username&access_token=TOKEN`
   → die Zahl bei `id` → `IG_USER_ID`.

Die App muss nicht veröffentlicht werden. Läuft der Token irgendwann ab, schlägt der tägliche Lauf fehl (GitHub schickt eine E-Mail) – dann einfach Schritt 5 wiederholen und das Secret aktualisieren.

### 3. Claude-API-Schlüssel
[console.anthropic.com](https://console.anthropic.com) → Konto anlegen → 5 € Guthaben aufladen (reicht für Monate) → **API Keys → Create Key**.

### 4. Pexels-API-Schlüssel
[pexels.com/api](https://www.pexels.com/api/) → kostenlos registrieren → Schlüssel kopieren.

### 5. GitHub-Repository
1. Kostenloses Konto auf [github.com](https://github.com) anlegen.
2. **New repository** → Name z. B. `reel-bot` → **Public** (nötig, damit Instagram das Video abrufen kann; deine Schlüssel bleiben trotzdem geheim) → Create.
3. **Add file → Upload files** und den kompletten Inhalt dieses Ordners hineinziehen – **auch den versteckten Ordner `.github`** (am Mac im Finder mit `Cmd + Shift + .` sichtbar machen). → Commit.

### 6. Geheimnisse eintragen
Im Repo: **Settings → Secrets and variables → Actions → New repository secret**:

| Name | Wert |
|---|---|
| `ANTHROPIC_API_KEY` | Claude-Schlüssel aus Schritt 3 |
| `PEXELS_API_KEY` | Pexels-Schlüssel aus Schritt 4 |
| `IG_ACCESS_TOKEN` | Instagram-Token aus Schritt 2.5 |
| `IG_USER_ID` | Zahl aus Schritt 2.6 |
| `GH_PAT` *(empfohlen)* | GitHub → Settings → Developer settings → **Fine-grained tokens** → Generate, nur dieses Repo, Berechtigung **Secrets: Read and write**. Damit verlängert der Bot den Instagram-Token automatisch. Ohne ihn musst du alle 60 Tage einen neuen Token eintragen. |

### 7. Testen
1. Repo → **Actions** → Workflows erlauben, falls gefragt.
2. **Täglicher Sketch (Reel) → Run workflow** (Häkchen „Testlauf" bleibt an) → nach 2–4 Minuten unten bei **Artifacts** das Video herunterladen und anschauen.
3. Passt es: nochmal **Run workflow**, diesmal Häkchen **aus** → das erste Reel geht live.

Ab dann läuft der Bot jeden Tag von selbst.

---

## Anpassen

Alles Wichtige steht in `config.json` (direkt auf GitHub bearbeitbar):
- `serien_name` und bei `figuren` je `name`, `charakter`, `stimme`, `tempo`, `tonhoehe` – so kannst du die Figuren umbenennen oder ihnen eine andere Persönlichkeit geben. Weitere Stimmen: `de-DE-ConradNeural`, `de-DE-KatjaNeural`, `de-DE-AmalaNeural`, `de-DE-SeraphinaMultilingualNeural`.
- `aussehen` – Kopfform (`rund`/`lang`), Farben für Haut, Haare, Shirt, Mütze, dazu Brille und Bart an/aus.
- `running_gags` – wiederkehrende Witze, die Claude einbaut. Je stärker die Figuren, desto mehr Leute folgen der Serie.
- `humor`, `zeilen_min`/`zeilen_max`, `max_woerter`, `feste_hashtags`
- **Uhrzeit:** in `.github/workflows/daily-reel.yml` die `cron`-Zeile (Zeit in UTC)
- **Musik:** lizenzfreie MP3s (z. B. Pixabay Music) in `assets/music/` hochladen – läuft leise unter dem Dialog.

## Gut zu wissen
- **Erste Folgen anschauen:** Nicht jeder KI-Witz zündet. Lass die ersten Tage den Testlauf laufen und schärfe bei Bedarf `charakter` und `running_gags` nach – das verbessert die Pointen am meisten.
- **Keine echten Personen, Marken oder fremden Figuren:** Ist im Drehbuch-Auftrag verboten, damit es keinen Ärger mit Urheber- oder Persönlichkeitsrechten gibt.
- **Reichweite:** Die Caption endet mit einer Frage an die Zuschauer. Auf Kommentare selbst zu antworten hilft deutlich, ebenso ein angepinntes erstes Reel, das die beiden Figuren vorstellt.
- **Fehler:** Schlägt ein Lauf fehl, bekommst du von GitHub eine E-Mail. Im Log unter Actions steht, welcher Schritt hakt (meist abgelaufener Token oder fehlendes Guthaben).
