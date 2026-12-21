"""Setzt eine Sketch-Folge zusammen: Ort-Hintergrund, sprechende Figuren, Stimmen, Untertitel."""
import glob
import json
import os
import random
import subprocess

W, H, FPS = 1080, 1920, 30
PAD = 0.18          # kurze Pause nach jeder Zeile
INTRO = 0.0         # Titel liegt oben über der ganzen Folge, kein separates Intro nötig
MOUTH_FPS = 9       # Mund-Animation (Bildwechsel pro Sekunde)


def _run(cmd: list[str], cwd: str | None = None) -> None:
    res = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    if res.returncode != 0:
        raise RuntimeError(f"ffmpeg-Fehler:\n{' '.join(cmd)}\n{res.stderr[-3000:]}")


def duration(path: str) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", path],
        capture_output=True, text=True, check=True,
    ).stdout
    return float(json.loads(out)["format"]["duration"])


def render_background(clip: str | None, seconds: float, out_path: str, seed: str = "") -> None:
    if clip:
        src = ["-stream_loop", "-1", "-i", clip]
        vf = (f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},"
              f"gblur=sigma=3,eq=brightness=-0.08:saturation=0.9,setsar=1")
    else:  # eigene Comic-Kulisse
        from characters import draw_backdrop
        png = out_path + ".png"
        draw_backdrop(seed, png)
        src = ["-loop", "1", "-framerate", str(FPS), "-i", png]
        vf = f"fps={FPS},setsar=1"
    _run(["ffmpeg", "-y", *src, "-t", f"{seconds:.3f}", "-vf", vf, "-an",
          "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", out_path])


def _ass_time(t: float) -> str:
    h, rem = divmod(max(t, 0), 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def _ass_color(hex_color: str) -> str:
    c = hex_color.lstrip("#")
    return f"&H00{c[4:6]}{c[2:4]}{c[0:2]}".upper()


def _clean(t: str) -> str:
    return t.replace("\\", "").replace("{", "(").replace("}", ")")


def write_subtitles(lines: list[dict], starts: list[float], total: float, figs: dict,
                    title: str, path: str) -> None:
    styles = [
        "Style: Titel,DejaVu Sans,54,&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,-1,0,0,0,100,100,1,0,3,14,0,8,60,60,130,1",
    ]
    for fid, f in figs.items():
        col = _ass_color(f.get("untertitel_farbe", "#FFFFFF"))
        styles.append(f"Style: Fig{fid},DejaVu Sans,74,{col},{col},&H00000000,&H64000000,"
                      f"-1,0,0,0,100,100,0,0,1,7,2,5,70,70,0,1")
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
{chr(10).join(styles)}

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = [f"Dialogue: 1,{_ass_time(0)},{_ass_time(total)},Titel,,0,0,0,,{_clean(title)}"]
    for line, offset in zip(lines, starts):
        words, style = line["words"], f"Fig{line['figur']}"
        if not words:  # Fallback ohne Zeitstempel: ganze Zeile zeigen
            events.append(f"Dialogue: 0,{_ass_time(offset)},{_ass_time(offset + line['dauer'])},"
                          f"{style},,0,0,0,,{{\\pos({W // 2},780)}}{_clean(line['text'])}")
            continue
        for i in range(0, len(words), 3):
            group = words[i:i + 3]
            start = offset + group[0]["start"]
            end = offset + group[-1]["end"] + 0.05
            if i + 3 < len(words):
                end = max(end, offset + words[i + 3]["start"])
            else:
                end = offset + line["dauer"]
            text = _clean(" ".join(w["text"] for w in group))
            events.append(f"Dialogue: 0,{_ass_time(start)},{_ass_time(end)},{style},,0,0,0,,"
                          f"{{\\pos({W // 2},780)\\fad(50,0)\\t(0,80,\\fscx106\\fscy106)"
                          f"\\t(80,160,\\fscx100\\fscy100)}}{text}")
    with open(path, "w", encoding="utf-8") as f:
        f.write(header + "\n".join(events) + "\n")


def assemble(workdir: str, lines: list[dict], background_clip: str | None, overlays: dict,
             figs: dict, title: str, music_dir: str, music_volume: float, out_path: str) -> float:
    """lines: [{"figur": "A", "text": ..., "audio": mp3, "words": [...]}]. Gibt die Länge zurück."""
    starts, t = [], 0.0
    for ln in lines:
        ln["dauer"] = duration(ln["audio"]) + PAD
        starts.append(t)
        t += ln["dauer"]
    total = t

    # 1) Hintergrund (Ort) über die ganze Folge
    bg = os.path.join(workdir, "bg.mp4")
    render_background(background_clip, total, bg, seed=title)

    # 2) Pro Zeile: Hintergrund + Figuren. Der Mund bewegt sich nur, solange Wörter gesprochen werden.
    from tts import speech_intervals
    parts = []
    for i, (ln, start) in enumerate(zip(lines, starts)):
        p = os.path.join(workdir, f"line_{i}.mp4")
        talk = overlays[ln["figur"]]                       # .../talk_X/f_%d.png (Mund auf/zu)
        idle = talk.replace("f_%d.png", "f_1.png")          # Sprecher hervorgehoben, Mund zu
        iv = speech_intervals(ln["words"]) or [(0.0, max(ln["dauer"] - PAD, 0.1))]
        enable = "+".join(f"between(t,{a:.3f},{b:.3f})" for a, b in iv)
        _run(["ffmpeg", "-y", "-ss", f"{start:.3f}", "-t", f"{ln['dauer']:.3f}", "-i", bg,
              "-loop", "1", "-framerate", str(FPS), "-i", idle,
              "-framerate", str(MOUTH_FPS), "-loop", "1", "-i", talk,
              "-filter_complex",
              f"[1:v]format=rgba[i];[2:v]fps={FPS},format=rgba[t];"
              f"[0:v][i]overlay=0:0:shortest=1[b];[b][t]overlay=0:0:shortest=1:enable='{enable}',format=yuv420p",
              "-t", f"{ln['dauer']:.3f}", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
              "-r", str(FPS), p])
        parts.append(p)
    listfile = os.path.join(workdir, "parts.txt")
    with open(listfile, "w") as f:
        f.writelines(f"file '{os.path.basename(p)}'\n" for p in parts)
    video = os.path.join(workdir, "video.mp4")
    _run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", listfile, "-c", "copy", video])

    # 3) Stimmen hintereinander, optional leise Musik darunter
    inputs, filters = [], []
    for i, ln in enumerate(lines):
        inputs += ["-i", ln["audio"]]
        filters.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo,"
                       f"apad=whole_dur={ln['dauer']:.3f}[a{i}]")
    filters.append("".join(f"[a{i}]" for i in range(len(lines))) +
                   f"concat=n={len(lines)}:v=0:a=1[voice]")
    music = sorted(glob.glob(os.path.join(music_dir, "*.mp3")))
    if music:
        m = len(lines)
        inputs += ["-stream_loop", "-1", "-i", random.choice(music)]
        filters.append(f"[{m}:a]aresample=48000,aformat=channel_layouts=stereo,volume={music_volume},"
                       f"atrim=0:{total:.3f},afade=t=out:st={max(total - 1.5, 0):.3f}:d=1.5[music]")
        filters.append("[voice][music]amix=inputs=2:duration=first:normalize=0[aout]")
    else:
        filters.append("[voice]anull[aout]")
    voice = os.path.join(workdir, "voice.m4a")
    _run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filters), "-map", "[aout]",
          "-t", f"{total:.3f}", "-c:a", "aac", "-b:a", "192k", voice])

    # 4) Untertitel + Titel einbrennen, finales Reel nach Instagram-Spezifikation
    write_subtitles(lines, starts, total, figs, title, os.path.join(workdir, "subs.ass"))
    _run(["ffmpeg", "-y", "-i", "video.mp4", "-i", "voice.m4a", "-vf", "ass=subs.ass",
          "-map", "0:v", "-map", "1:a", "-shortest",
          "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-profile:v", "high",
          "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
          "-movflags", "+faststart", os.path.abspath(out_path)], cwd=workdir)
    return total
