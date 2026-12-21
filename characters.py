"""Zeichnet die beiden Serienfiguren als Overlay-Bilder (immer gleiches Aussehen = Wiedererkennung)."""
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
FIG_W, FIG_H = 470, 700
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def _hex(c: str, alpha: int = 255) -> tuple:
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) + (alpha,)


def _darker(c: str, f: float = 0.75) -> tuple:
    r, g, b, a = _hex(c)
    return (int(r * f), int(g * f), int(b * f), a)


def draw_figure(look: dict, name: str, talking: bool, mouth_open: bool) -> Image.Image:
    img = Image.new("RGBA", (FIG_W, FIG_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx = FIG_W // 2
    lang = look.get("kopf") == "lang"

    # Körper / Shirt
    d.rounded_rectangle([cx - 190, 470, cx + 190, FIG_H + 80], radius=120,
                        fill=_hex(look["shirt"]), outline=_darker(look["shirt"]), width=8)
    d.rectangle([cx - 38, 440, cx + 38, 500], fill=_hex(look["haut"]))  # Hals

    # Kopf
    hw, hh = (150, 205) if lang else (175, 175)
    top = 260 - hh
    head = [cx - hw, top, cx + hw, top + 2 * hh]
    d.ellipse([cx - hw - 22, top + hh - 35, cx - hw + 22, top + hh + 35], fill=_hex(look["haut"]))  # Ohren
    d.ellipse([cx + hw - 22, top + hh - 35, cx + hw + 22, top + hh + 35], fill=_hex(look["haut"]))
    d.ellipse(head, fill=_hex(look["haut"]), outline=_darker(look["haut"], 0.8), width=6)

    # Haare / Mütze
    if look.get("muetze"):
        cap_bottom = top + hh // 2 + 10
        d.chord([cx - hw - 6, top - 20, cx + hw + 6, top + hh + 40], 180, 360, fill=_hex(look["muetze"]))
        d.ellipse([cx - hw + 10, cap_bottom - 16, cx + hw + 70, cap_bottom + 18],
                  fill=_darker(look["muetze"]))  # Schirm
        d.ellipse([cx - 16, top - 30, cx + 16, top + 2], fill=_darker(look["muetze"]))  # Knopf
    else:
        d.chord([cx - hw, top - 6, cx + hw, top + hh * 0.9], 190, 350, fill=_hex(look["haare"]))
        d.ellipse([cx - hw - 6, top + hh * 0.55, cx - hw + 40, top + hh * 1.05], fill=_hex(look["haare"]))
        d.ellipse([cx + hw - 40, top + hh * 0.55, cx + hw + 6, top + hh * 1.05], fill=_hex(look["haare"]))

    # Augen
    ey = top + hh * (0.95 if lang else 0.9)
    for ex in (cx - 60, cx + 60):
        d.ellipse([ex - 26, ey - 30, ex + 26, ey + 30], fill=(255, 255, 255, 255), outline=(40, 40, 40, 255), width=4)
        d.ellipse([ex - 12, ey - 8, ex + 12, ey + 18], fill=(30, 30, 30, 255))
    # Augenbrauen: Optimist hoch, Pessimist schräg
    if look.get("brille") or lang:
        d.line([cx - 92, ey - 42, cx - 32, ey - 52], fill=_darker(look["haare"], 0.6), width=10)
        d.line([cx + 32, ey - 52, cx + 92, ey - 42], fill=_darker(look["haare"], 0.6), width=10)
    else:
        d.arc([cx - 95, ey - 75, cx - 25, ey - 30], 200, 340, fill=_darker(look["haare"], 0.6), width=10)
        d.arc([cx + 25, ey - 75, cx + 95, ey - 30], 200, 340, fill=_darker(look["haare"], 0.6), width=10)
    if look.get("brille"):
        for ex in (cx - 60, cx + 60):
            d.rounded_rectangle([ex - 42, ey - 38, ex + 42, ey + 38], radius=14, outline=(30, 30, 30, 255), width=7)
        d.line([cx - 18, ey - 6, cx + 18, ey - 6], fill=(30, 30, 30, 255), width=7)

    # Nase
    ny = ey + 55
    d.ellipse([cx - 22, ny - 18, cx + 22, ny + 26], fill=_darker(look["haut"], 0.88))

    # Bart
    my = ny + (75 if lang else 62)
    if look.get("bart"):
        d.chord([cx - 95, my - 40, cx + 95, my + 40], 180, 360, fill=_hex(look["haare"]))

    # Mund
    if mouth_open:
        d.ellipse([cx - 48, my - 14, cx + 48, my + 52], fill=(110, 25, 30, 255), outline=(50, 10, 10, 255), width=5)
        d.ellipse([cx - 26, my + 22, cx + 26, my + 48], fill=(220, 90, 100, 255))
    elif look.get("bart") or lang:  # skeptisch
        d.line([cx - 45, my + 12, cx + 45, my + 4], fill=(70, 30, 30, 255), width=9)
    else:  # Grinsen
        d.arc([cx - 62, my - 40, cx + 62, my + 34], 20, 160, fill=(70, 30, 30, 255), width=10)

    # Namensschild
    font = ImageFont.truetype(FONT, 46)
    tw = d.textlength(name, font=font)
    d.rounded_rectangle([cx - tw / 2 - 26, 560, cx + tw / 2 + 26, 632], radius=36,
                        fill=(255, 255, 255, 240 if talking else 190))
    d.text((cx - tw / 2, 568), name, font=font, fill=(25, 25, 25, 255))

    if not talking:  # Zuhörer etwas abdunkeln
        dim = Image.new("RGBA", img.size, (0, 0, 0, 0))
        dim.paste((0, 0, 0, 70), mask=img.split()[3])
        img = Image.alpha_composite(img, dim)
    return img


def _frame(figs: list[dict], speaker: str | None, mouth_open: bool) -> Image.Image:
    frame = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    # weicher Schatten-Verlauf unten, damit die Figuren sich vom Hintergrund abheben
    shade = Image.new("RGBA", (W, 900), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    for y in range(900):
        sd.line([(0, y), (W, y)], fill=(0, 0, 0, int(170 * (y / 900) ** 1.4)))
    frame.alpha_composite(shade, (0, H - 900))

    positions = {figs[0]["id"]: 25, figs[1]["id"]: W - FIG_W - 25}
    for f in figs:
        talking = f["id"] == speaker
        fig = draw_figure(f["aussehen"], f["name"], talking, talking and mouth_open)
        if talking:  # Sprecher leicht vergrößert
            fig = fig.resize((int(FIG_W * 1.06), int(FIG_H * 1.06)), Image.LANCZOS)
        shadow = Image.new("RGBA", fig.size, (0, 0, 0, 0))
        shadow.paste((0, 0, 0, 110), mask=fig.split()[3])
        shadow = shadow.filter(ImageFilter.GaussianBlur(14))
        x = positions[f["id"]] - (fig.width - FIG_W) // 2
        y = H - fig.height - 40 - (14 if talking else 0)
        frame.alpha_composite(shadow, (x + 10, y + 14))
        frame.alpha_composite(fig, (x, y))
    return frame


def build_overlays(figs: list[dict], out_dir: str) -> dict:
    """Erzeugt je Figur einen Ordner mit 2 Bildern (Mund auf/zu) für die Sprech-Animation."""
    paths = {}
    for f in figs:
        d = os.path.join(out_dir, f"talk_{f['id']}")
        os.makedirs(d, exist_ok=True)
        _frame(figs, f["id"], True).save(os.path.join(d, "f_0.png"))
        _frame(figs, f["id"], False).save(os.path.join(d, "f_1.png"))
        paths[f["id"]] = os.path.join(d, "f_%d.png")
    return paths


WALLS = [("#F6D7A7", "#E9C48C"), ("#BFE3D0", "#A6D3BC"), ("#C9D8F2", "#B3C6E8"),
         ("#F4C6C6", "#E8AEAE"), ("#E3D5F2", "#D2BFE8"), ("#FFE9A8", "#F5D98A")]
FLOORS = ["#B07A4F", "#8E8E8E", "#C9A66B", "#7A9E7E", "#A0765A"]


def draw_backdrop(seed: str, out_path: str) -> None:
    """Zeichnet eine einfache Comic-Kulisse (Wand, Boden, Fenster/Bild), Farben je Folge verschieden."""
    rnd = random.Random(seed)
    wall, stripe = rnd.choice(WALLS)
    floor = rnd.choice(FLOORS)
    img = Image.new("RGB", (W, H), _hex(wall)[:3])
    d = ImageDraw.Draw(img)
    for x in range(0, W, 90):  # Tapetenstreifen
        d.rectangle([x, 0, x + 40, int(H * 0.68)], fill=_hex(stripe)[:3])
    fy = int(H * 0.68)
    d.rectangle([0, fy, W, H], fill=_hex(floor)[:3])
    for y in range(fy + 60, H, 110):  # Dielen
        d.line([(0, y), (W, y)], fill=_darker(floor, 0.85)[:3], width=6)
    d.rectangle([0, fy - 24, W, fy], fill=(250, 250, 250))  # Fußleiste

    # Fenster links oder rechts, Bild auf der anderen Seite
    left = rnd.random() < 0.5
    wx = 90 if left else W - 90 - 360
    d.rounded_rectangle([wx, 330, wx + 360, 820], radius=18, fill=(255, 255, 255))
    d.rectangle([wx + 22, 352, wx + 338, 798], fill=(158, 214, 245))
    d.ellipse([wx + 220, 390, wx + 300, 470], fill=(255, 226, 120))  # Sonne
    d.line([(wx + 180, 352), (wx + 180, 798)], fill=(255, 255, 255), width=14)
    d.line([(wx + 22, 575), (wx + 338, 575)], fill=(255, 255, 255), width=14)
    px = W - 90 - 300 if left else 90
    d.rectangle([px, 420, px + 300, 640], fill=(120, 80, 50))
    d.rectangle([px + 18, 438, px + 282, 622], fill=(250, 244, 230))
    d.polygon([(px + 40, 600), (px + 130, 480), (px + 200, 560), (px + 240, 520), (px + 262, 600)],
              fill=(120, 170, 120))
    # Lampe
    lx = W // 2 + rnd.randint(-120, 120)
    d.line([(lx, 0), (lx, 170)], fill=(60, 60, 60), width=6)
    d.pieslice([lx - 110, 120, lx + 110, 330], 180, 360, fill=(255, 255, 255))
    img.save(out_path)
