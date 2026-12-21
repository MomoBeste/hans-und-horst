"""Animiert eine Sketch-Folge Bild für Bild: Kameraschnitte, Mimik, Gesten, Blinzeln, Lippen, Soundeffekte."""
import glob
import json
import math
import os
import random
import subprocess

from characters import FIG_H, FIG_W, H, W, draw_backdrop, look_key, shadow, sprite
from sfx import write as write_sfx

FPS = 30
PAD = 0.12          # kurze Pause nach jeder Zeile (schnelles Tempo)
TAIL = 1.8          # Reaktion nach der Pointe
MOUTH_HZ = 9        # Mundwechsel pro Sekunde beim Sprechen
SUB_Y = 1650        # Höhe der Untertitel
CLOSE_Z, MEDIUM_Z = 1.85, 1.25

STANDARD_GESTE = {"freude": "hoch", "entsetzt": "schulterzucken", "genervt": "verschraenkt",
                  "skeptisch": "unten", "traurig": "unten", "neutral": "unten"}


def _run(cmd: list[str], cwd: str | None = None) -> None:
    res = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    if res.returncode != 0:
        raise RuntimeError(f"ffmpeg-Fehler:\n{' '.join(cmd)}\n{res.stderr[-3000:]}")


def duration(path: str) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", path],
                         capture_output=True, text=True, check=True).stdout
    return float(json.loads(out)["format"]["duration"])


# ---------------- Untertitel ----------------
def _ass_time(t: float) -> str:
    h, rem = divmod(max(t, 0), 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def _ass_color(hex_color: str) -> str:
    c = hex_color.lstrip("#")
    return f"&H00{c[4:6]}{c[2:4]}{c[0:2]}".upper()


def _clean(t: str) -> str:
    return t.replace("\\", "").replace("{", "(").replace("}", ")")


def write_subtitles(lines, starts, total, figs, title, path) -> None:
    styles = ["Style: Titel,DejaVu Sans,52,&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,-1,0,0,0,100,100,1,0,3,14,0,8,60,60,120,1"]
    for fid, f in figs.items():
        col = _ass_color(f.get("untertitel_farbe", "#FFFFFF"))
        styles.append(f"Style: Fig{fid},DejaVu Sans,76,{col},{col},&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,8,3,5,60,60,0,1")
    header = ("[Script Info]\nScriptType: v4.00+\nPlayResX: %d\nPlayResY: %d\nWrapStyle: 0\n\n[V4+ Styles]\n"
              "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
              "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
              "MarginR, MarginV, Encoding\n%s\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, "
              "MarginV, Effect, Text\n") % (W, H, "\n".join(styles))
    ev = [f"Dialogue: 1,{_ass_time(0)},{_ass_time(total)},Titel,,0,0,0,,{_clean(title)}"]
    for ln, off in zip(lines, starts):
        words, style = ln["words"], f"Fig{ln['figur']}"
        if not words:
            ev.append(f"Dialogue: 0,{_ass_time(off)},{_ass_time(off + ln['dauer'])},{style},,0,0,0,,"
                      f"{{\\pos({W // 2},{SUB_Y})}}{_clean(ln['text'])}")
            continue
        for i in range(0, len(words), 3):
            g = words[i:i + 3]
            s = off + g[0]["start"]
            e = off + words[i + 3]["start"] if i + 3 < len(words) else off + ln["dauer"]
            ev.append(f"Dialogue: 0,{_ass_time(s)},{_ass_time(max(e, s + 0.2))},{style},,0,0,0,,"
                      f"{{\\pos({W // 2},{SUB_Y})\\fad(40,0)\\t(0,70,\\fscx110\\fscy110)\\t(70,140,\\fscx100\\fscy100)}}"
                      f"{_clean(' '.join(w['text'] for w in g))}")
    with open(path, "w", encoding="utf-8") as f:
        f.write(header + "\n".join(ev) + "\n")


# ---------------- Regie: wer, wie, welche Kamera ----------------
def _intervals(words, gap=0.15):
    out = []
    for w in words:
        if out and w["start"] - out[-1][1] <= gap:
            out[-1] = (out[-1][0], max(out[-1][1], w["end"]))
        else:
            out.append((w["start"], w["end"]))
    return out


def plan(lines, starts, ids, schluss):
    """Erzeugt Kamera-Einstellungen [(t0, t1, art, ziel, extra)]."""
    shots, n = [], len(lines)
    other = {ids[0]: ids[1], ids[1]: ids[0]}
    for i, (ln, t0) in enumerate(zip(lines, starts)):
        t1 = t0 + ln["dauer"]
        if i == 0:
            kind = "wide"
        elif i == n - 1:
            kind = "close"
        else:
            kind = "medium" if i % 3 == 0 else "close"
        react = ln.get("reaktion", "neutral") not in ("", "neutral")
        if react and i < n - 1 and ln["dauer"] >= 1.8:
            cut = t1 - 0.75
            shots.append((t0, cut, kind, ln["figur"], None))
            shots.append((cut, t1, "close", other[ln["figur"]], None))
        else:
            shots.append((t0, t1, kind, ln["figur"], None))
    end = starts[-1] + lines[-1]["dauer"]
    shots.append((end, end + TAIL, "punch", schluss["figur"], None))
    return shots


def _camera(shot, t, head):
    t0, t1, kind, target, _ = shot
    p = (t - t0) / max(t1 - t0, 1e-3)
    if kind == "wide":
        z, cx, cy = 1.18 + 0.05 * p, W / 2, 1480
    elif kind == "medium":
        z, cx, cy = MEDIUM_Z * (1 + 0.04 * p), W / 2, 1350
    else:
        hx, hy = head[target]
        z = CLOSE_Z * (1 + 0.05 * p)
        if kind == "punch":
            z = CLOSE_Z * (1 + 0.22 * min((t - t0) / 0.12, 1))
        cx, cy = hx, hy + 170
    cw, ch = W / z, H / z
    x0 = min(max(cx - cw / 2, 0), W - cw)
    y0 = min(max(cy - ch / 2, 0), H - ch)
    if kind == "punch" and t - t0 < 0.35:  # Wackeln bei der Pointe
        rnd = random.Random(int(t * FPS))
        x0 = min(max(x0 + rnd.uniform(-14, 14), 0), W - cw)
        y0 = min(max(y0 + rnd.uniform(-14, 14), 0), H - ch)
    return (x0, y0, x0 + cw, y0 + ch)


# ---------------- Zusammenbau ----------------
def assemble(workdir, lines, figs, title, schluss, pointe_sfx, music_dir, music_volume, out_path) -> float:
    from PIL import Image

    ids = list(figs.keys())
    starts, t = [], 0.0
    for ln in lines:
        ln["dauer"] = duration(ln["audio"]) + PAD
        ln["iv"] = _intervals(ln["words"]) or [(0.0, ln["dauer"] - PAD)]
        starts.append(t)
        t += ln["dauer"]
    speech_end = t
    total = t + TAIL

    # Bühne
    backdrop = draw_backdrop(title)
    pos = {ids[0]: (-10, H - FIG_H - 10), ids[1]: (W - FIG_W + 10, H - FIG_H - 10)}
    facing = {ids[0]: 1, ids[1]: -1}
    head = {k: (x + FIG_W / 2, y + 300) for k, (x, y) in pos.items()}
    rng = random.Random(title)
    blinks = {k: [] for k in ids}
    for k in ids:
        tb = rng.uniform(0.8, 2.5)
        while tb < total:
            blinks[k].append(tb)
            tb += rng.uniform(2.2, 4.8)
    shots = plan(lines, starts, ids, schluss)

    def state(fid, tt):
        """Mimik, Mund, Geste, Wippen einer Figur zur Zeit tt."""
        if tt >= speech_end:  # Schlussreaktion
            if fid == schluss["figur"]:
                return schluss["mimik"], False, schluss.get("geste") or STANDARD_GESTE.get(schluss["mimik"], "unten"), 0
            ln = lines[-1]
            return (ln.get("mimik", "neutral") if ln["figur"] == fid else ln.get("reaktion", "neutral")), False, "unten", 0
        i = max(j for j, s in enumerate(starts) if s <= tt)
        ln, rel = lines[i], tt - starts[i]
        if ln["figur"] == fid:
            talking = any(a <= rel <= b for a, b in ln["iv"])
            mouth = talking and int(tt * MOUTH_HZ) % 2 == 0
            geste = ln.get("geste") or STANDARD_GESTE.get(ln.get("mimik", "neutral"), "unten")
            bob = -8 * abs(math.sin(2 * math.pi * 2.4 * tt)) if talking else 0
            return ln.get("mimik", "neutral"), mouth, geste, bob
        reakt = ln.get("reaktion", "neutral")
        geste = ln.get("reaktion_geste") or ("verschraenkt" if reakt == "genervt" else "unten")
        return reakt, False, geste, 0

    # Audio: Stimmen + Pointen-Effekt (+ optional Musik)
    inputs, filt = [], []
    for i, ln in enumerate(lines):
        inputs += ["-i", ln["audio"]]
        filt.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo,apad=whole_dur={ln['dauer']:.3f}[a{i}]")
    filt.append("".join(f"[a{i}]" for i in range(len(lines))) + f"concat=n={len(lines)}:v=0:a=1,apad=whole_dur={total:.3f}[voice]")
    mix, k = ["[voice]"], len(lines)
    if pointe_sfx:
        inputs += ["-i", write_sfx(pointe_sfx, os.path.join(workdir, "sfx.wav"))]
        filt.append(f"[{k}:a]aresample=48000,aformat=channel_layouts=stereo,volume=0.9,"
                    f"adelay={int(speech_end * 1000)}|{int(speech_end * 1000)}[fx]")
        mix.append("[fx]")
        k += 1
    music = sorted(glob.glob(os.path.join(music_dir, "*.mp3")))
    if music:
        inputs += ["-stream_loop", "-1", "-i", random.choice(music)]
        filt.append(f"[{k}:a]aresample=48000,aformat=channel_layouts=stereo,volume={music_volume},"
                    f"atrim=0:{total:.3f},afade=t=out:st={max(total - 1.2, 0):.3f}:d=1.2[mu]")
        mix.append("[mu]")
    filt.append(f"{''.join(mix)}amix=inputs={len(mix)}:duration=first:normalize=0[aout]")
    audio = os.path.join(workdir, "audio.m4a")
    _run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filt), "-map", "[aout]",
          "-t", f"{total:.3f}", "-c:a", "aac", "-b:a", "192k", audio])

    write_subtitles(lines, starts, speech_end, figs, title, os.path.join(workdir, "subs.ass"))

    # Video Bild für Bild an ffmpeg übergeben
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
         "-r", str(FPS), "-i", "-", "-i", "audio.m4a", "-vf", "ass=subs.ass", "-map", "0:v", "-map", "1:a",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-profile:v", "high", "-pix_fmt", "yuv420p",
         "-c:a", "copy", "-shortest", "-movflags", "+faststart", os.path.abspath(out_path)],
        stdin=subprocess.PIPE, cwd=workdir)
    n_frames = int(total * FPS)
    si = 0
    for fno in range(n_frames):
        tt = fno / FPS
        while si < len(shots) - 1 and tt >= shots[si][1]:
            si += 1
        stage = backdrop.copy()
        for fid in ids:
            expr, mouth, geste, bob = state(fid, tt)
            blink = any(b <= tt < b + 0.13 for b in blinks[fid])
            breathe = 3 * math.sin(2 * math.pi * tt / 3.2 + (0 if fid == ids[0] else 1.7))
            key = (look_key(figs[fid]), figs[fid]["name"], expr, mouth, blink, geste, facing[fid])
            spr = sprite(*key)
            x, y = pos[fid]
            y = int(y + bob + breathe)
            stage.paste(shadow(key), (x + 10, y + 14), shadow(key))
            stage.paste(spr, (x, y), spr)
        box = _camera(shots[si], tt, head)
        if box != (0, 0, W, H):
            stage = stage.resize((W, H), Image.BILINEAR, box=box)
        proc.stdin.write(stage.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg konnte das Video nicht schreiben.")
    return total
