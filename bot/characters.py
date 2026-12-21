"""Zeichnet die Serienfiguren (mit Mimik, Gesten, Blinzeln) und die Comic-Kulisse."""
import random
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
FIG_W, FIG_H = 560, 780
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

MIMIK = ("neutral", "freude", "genervt", "entsetzt", "skeptisch", "traurig")
GESTEN = ("unten", "hoch", "zeigen", "verschraenkt", "schulterzucken", "facepalm")

INK = (35, 30, 30, 255)
WHITE = (255, 255, 255, 255)


def _hex(c: str, alpha: int = 255) -> tuple:
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) + (alpha,)


def _darker(c, f: float = 0.75) -> tuple:
    r, g, b, a = _hex(c) if isinstance(c, str) else c
    return (int(r * f), int(g * f), int(b * f), a)


def _arm(d: ImageDraw.ImageDraw, shoulder, elbow, hand, shirt: str, skin: str, hand_r: int = 30) -> None:
    sleeve, edge = _hex(shirt), _darker(shirt, 0.7)
    for a, b in ((shoulder, elbow), (elbow, hand)):
        d.line([a, b], fill=edge, width=54)
    for p in (shoulder, elbow):
        d.ellipse([p[0] - 27, p[1] - 27, p[0] + 27, p[1] + 27], fill=edge)
    for a, b in ((shoulder, elbow), (elbow, hand)):
        d.line([a, b], fill=sleeve, width=44)
    for p in (shoulder, elbow):
        d.ellipse([p[0] - 22, p[1] - 22, p[0] + 22, p[1] + 22], fill=sleeve)
    d.ellipse([hand[0] - hand_r, hand[1] - hand_r, hand[0] + hand_r, hand[1] + hand_r],
              fill=_hex(skin), outline=_darker(skin, 0.75), width=5)


def _arm_points(pose: str, cx: int, d: int, head_y: float):
    """Gibt [(Schulter, Ellbogen, Hand), …] für links/rechts zurück. d = Blickrichtung (+1 rechts)."""
    L, R = (cx - 165, 545), (cx + 165, 545)
    down_l = (L, (cx - 205, 650), (cx - 210, 760))
    down_r = (R, (cx + 205, 650), (cx + 210, 760))
    if pose == "hoch":
        return [(L, (cx - 240, 430), (cx - 255, 300)), (R, (cx + 240, 430), (cx + 255, 300))]
    if pose == "zeigen":
        s = R if d > 0 else L
        point = (s, (cx + d * 225, 505), (cx + d * 245, 420))
        return [down_l if d > 0 else down_r, point]
    if pose == "verschraenkt":
        return [(L, (cx - 190, 660), (cx + 95, 610)), (R, (cx + 190, 660), (cx - 95, 635))]
    if pose == "schulterzucken":
        return [(L, (cx - 220, 620), (cx - 260, 515)), (R, (cx + 220, 620), (cx + 260, 515))]
    if pose == "facepalm":
        return [down_l, (R, (cx + 130, 690), (cx + 20, head_y))]
    return [down_l, down_r]


@lru_cache(maxsize=512)
def sprite(look_items: tuple, name: str, expr: str, mouth: bool, blink: bool, pose: str, d: int) -> Image.Image:
    """Eine Figur in einem bestimmten Zustand (wird zwischengespeichert)."""
    look = dict(look_items)
    img = Image.new("RGBA", (FIG_W, FIG_H), (0, 0, 0, 0))
    g = ImageDraw.Draw(img)
    cx = FIG_W // 2
    lang = look.get("kopf") == "lang"
    skin, hair, shirt = look["haut"], look["haare"], look["shirt"]
    hw, hh = (150, 205) if lang else (175, 175)
    top = 300 - hh
    ey = top + hh * (0.95 if lang else 0.9)
    arms = _arm_points(pose, cx, d, ey + 10)

    # Körper
    g.rounded_rectangle([cx - 190, 500, cx + 190, FIG_H + 90], radius=120,
                        fill=_hex(shirt), outline=_darker(shirt), width=8)
    g.rectangle([cx - 38, 470, cx + 38, 530], fill=_hex(skin))
    font = ImageFont.truetype(FONT, 40)
    tw = g.textlength(name, font=font)
    g.rounded_rectangle([cx - tw / 2 - 22, 690, cx + tw / 2 + 22, 750], radius=30, fill=(255, 255, 255, 225))
    g.text((cx - tw / 2, 696), name, font=font, fill=(25, 25, 25, 255))
    for a in arms[:2] if pose != "facepalm" else arms[:1]:
        _arm(g, *a, shirt, skin)

    # Kopf, Ohren
    g.ellipse([cx - hw - 22, top + hh - 35, cx - hw + 22, top + hh + 35], fill=_hex(skin))
    g.ellipse([cx + hw - 22, top + hh - 35, cx + hw + 22, top + hh + 35], fill=_hex(skin))
    g.ellipse([cx - hw, top, cx + hw, top + 2 * hh], fill=_hex(skin), outline=_darker(skin, 0.8), width=6)

    # Haare / Mütze
    if look.get("muetze"):
        cap_bottom = top + hh // 2 + 10
        g.chord([cx - hw - 6, top - 20, cx + hw + 6, top + hh + 40], 180, 360, fill=_hex(look["muetze"]))
        if d > 0:
            g.ellipse([cx - hw + 10, cap_bottom - 16, cx + hw + 70, cap_bottom + 18], fill=_darker(look["muetze"]))
        else:
            g.ellipse([cx - hw - 70, cap_bottom - 16, cx + hw - 10, cap_bottom + 18], fill=_darker(look["muetze"]))
        g.ellipse([cx - 16, top - 30, cx + 16, top + 2], fill=_darker(look["muetze"]))
    else:
        g.chord([cx - hw, top - 6, cx + hw, top + hh * 0.9], 190, 350, fill=_hex(hair))
        g.ellipse([cx - hw - 6, top + hh * 0.55, cx - hw + 40, top + hh * 1.05], fill=_hex(hair))
        g.ellipse([cx + hw - 40, top + hh * 0.55, cx + hw + 6, top + hh * 1.05], fill=_hex(hair))

    # Augen
    brow = _darker(hair, 0.55)
    look_dx = 9 * d
    for i, ex in enumerate((cx - 60, cx + 60)):
        if blink:
            g.line([ex - 26, ey + 4, ex + 26, ey + 4], fill=INK, width=7)
            continue
        if expr == "freude":
            g.arc([ex - 26, ey - 14, ex + 26, ey + 30], 200, 340, fill=INK, width=9)
            continue
        rx, ry = (34, 40) if expr == "entsetzt" else (26, 30)
        g.ellipse([ex - rx, ey - ry, ex + rx, ey + ry], fill=WHITE, outline=INK, width=4)
        pr = 8 if expr == "entsetzt" else 12
        py = ey - 16 if expr == "genervt" else ey + 4
        px = ex + (0 if expr == "genervt" else look_dx)
        g.ellipse([px - pr, py - pr, px + pr, py + pr], fill=(25, 25, 25, 255))
        if expr in ("genervt", "skeptisch"):  # Lid halb zu
            lid_y = ey - 4 if expr == "genervt" else ey - 12
            if expr == "skeptisch" and i == 0:
                continue
            g.chord([ex - rx - 2, ey - ry - 2, ex + rx + 2, ey + ry + 2], 180, 360, fill=_hex(skin))
            g.rectangle([ex - rx - 2, ey - ry - 2, ex + rx + 2, lid_y], fill=_hex(skin))
            g.line([ex - rx, lid_y, ex + rx, lid_y], fill=INK, width=6)

    # Augenbrauen je Mimik
    by = ey - 48
    if expr == "entsetzt":
        g.arc([cx - 100, by - 50, cx - 20, by + 10], 200, 340, fill=brow, width=11)
        g.arc([cx + 20, by - 50, cx + 100, by + 10], 200, 340, fill=brow, width=11)
    elif expr == "genervt":
        g.line([cx - 95, by + 2, cx - 30, by + 6], fill=brow, width=11)
        g.line([cx + 30, by + 6, cx + 95, by + 2], fill=brow, width=11)
    elif expr == "skeptisch":
        g.arc([cx - 100, by - 45, cx - 22, by + 10], 200, 340, fill=brow, width=11)
        g.line([cx + 28, by + 14, cx + 96, by + 2], fill=brow, width=11)
    elif expr == "traurig":
        g.line([cx - 95, by + 10, cx - 32, by - 8], fill=brow, width=11)
        g.line([cx + 32, by - 8, cx + 95, by + 10], fill=brow, width=11)
    elif expr == "freude" or not (look.get("brille") or lang):
        g.arc([cx - 98, by - 30, cx - 26, by + 14], 200, 340, fill=brow, width=10)
        g.arc([cx + 26, by - 30, cx + 98, by + 14], 200, 340, fill=brow, width=10)
    else:  # neutral, mürrisch
        g.line([cx - 92, by + 4, cx - 32, by - 6], fill=brow, width=10)
        g.line([cx + 32, by - 6, cx + 92, by + 4], fill=brow, width=10)

    if look.get("brille"):
        for ex in (cx - 60, cx + 60):
            g.rounded_rectangle([ex - 44, ey - 40, ex + 44, ey + 40], radius=14, outline=INK, width=7)
        g.line([cx - 16, ey - 6, cx + 16, ey - 6], fill=INK, width=7)

    # Nase, Bart
    ny = ey + 55
    g.ellipse([cx - 22 + look_dx // 2, ny - 18, cx + 22 + look_dx // 2, ny + 26], fill=_darker(skin, 0.88))
    my = ny + (75 if lang else 62)
    if look.get("bart"):
        g.chord([cx - 95, my - 40, cx + 95, my + 40], 180, 360, fill=_hex(hair))

    # Mund
    lip = (70, 30, 30, 255)
    if mouth:
        if expr == "entsetzt":
            g.ellipse([cx - 34, my - 10, cx + 34, my + 62], fill=(100, 20, 25, 255), outline=(50, 10, 10, 255), width=5)
        elif expr == "freude":
            g.chord([cx - 62, my - 22, cx + 62, my + 62], 0, 180, fill=(100, 20, 25, 255), outline=(50, 10, 10, 255), width=5)
            g.chord([cx - 50, my - 10, cx + 50, my + 10], 0, 180, fill=WHITE)
        else:
            g.ellipse([cx - 46, my - 12, cx + 46, my + 48], fill=(105, 22, 28, 255), outline=(50, 10, 10, 255), width=5)
            g.ellipse([cx - 24, my + 20, cx + 24, my + 44], fill=(220, 90, 100, 255))
    else:
        if expr == "freude":
            g.chord([cx - 58, my - 20, cx + 58, my + 44], 0, 180, fill=(100, 20, 25, 255))
            g.chord([cx - 48, my - 10, cx + 48, my + 8], 0, 180, fill=WHITE)
        elif expr == "entsetzt":
            g.ellipse([cx - 20, my, cx + 20, my + 34], fill=(100, 20, 25, 255))
        elif expr == "traurig":
            g.arc([cx - 50, my + 4, cx + 50, my + 60], 200, 340, fill=lip, width=9)
        elif expr == "skeptisch":
            g.line([cx - 45, my + 18, cx + 45, my + 2], fill=lip, width=9)
        elif expr == "genervt" or look.get("bart") or lang:
            g.line([cx - 45, my + 12, cx + 45, my + 10], fill=lip, width=9)
        else:
            g.arc([cx - 62, my - 40, cx + 62, my + 34], 20, 160, fill=lip, width=10)

    if pose == "facepalm":
        _arm(g, *arms[1], shirt, skin, hand_r=58)
    return img


@lru_cache(maxsize=512)
def shadow(key: tuple) -> Image.Image:
    spr = sprite(*key)
    sh = Image.new("RGBA", spr.size, (0, 0, 0, 0))
    sh.paste((0, 0, 0, 100), mask=spr.split()[3])
    return sh.filter(ImageFilter.GaussianBlur(14))


def look_key(fig: dict) -> tuple:
    return tuple(sorted(fig["aussehen"].items()))


# ---------------- Kulisse ----------------
WALLS = [("#F6D7A7", "#E9C48C"), ("#BFE3D0", "#A6D3BC"), ("#C9D8F2", "#B3C6E8"),
         ("#F4C6C6", "#E8AEAE"), ("#E3D5F2", "#D2BFE8"), ("#FFE9A8", "#F5D98A")]
FLOORS = ["#B07A4F", "#8E8E8E", "#C9A66B", "#7A9E7E", "#A0765A"]


def draw_backdrop(seed: str) -> Image.Image:
    """Einfache Comic-Kulisse (Wand, Boden, Fenster, Bild, Lampe), Farben je Folge verschieden."""
    rnd = random.Random(seed)
    wall, stripe = rnd.choice(WALLS)
    floor = rnd.choice(FLOORS)
    img = Image.new("RGB", (W, H), _hex(wall)[:3])
    d = ImageDraw.Draw(img)
    for x in range(0, W, 90):
        d.rectangle([x, 0, x + 40, int(H * 0.68)], fill=_hex(stripe)[:3])
    fy = int(H * 0.68)
    d.rectangle([0, fy, W, H], fill=_hex(floor)[:3])
    for y in range(fy + 60, H, 110):
        d.line([(0, y), (W, y)], fill=_darker(floor, 0.85)[:3], width=6)
    d.rectangle([0, fy - 24, W, fy], fill=(250, 250, 250))
    left = rnd.random() < 0.5
    wx = 90 if left else W - 90 - 360
    d.rounded_rectangle([wx, 330, wx + 360, 820], radius=18, fill=(255, 255, 255))
    d.rectangle([wx + 22, 352, wx + 338, 798], fill=(158, 214, 245))
    d.ellipse([wx + 220, 390, wx + 300, 470], fill=(255, 226, 120))
    d.line([(wx + 180, 352), (wx + 180, 798)], fill=(255, 255, 255), width=14)
    d.line([(wx + 22, 575), (wx + 338, 575)], fill=(255, 255, 255), width=14)
    px = W - 90 - 300 if left else 90
    d.rectangle([px, 420, px + 300, 640], fill=(120, 80, 50))
    d.rectangle([px + 18, 438, px + 282, 622], fill=(250, 244, 230))
    d.polygon([(px + 40, 600), (px + 130, 480), (px + 200, 560), (px + 240, 520), (px + 262, 600)],
              fill=(120, 170, 120))
    lx = W // 2 + rnd.randint(-120, 120)
    d.line([(lx, 0), (lx, 170)], fill=(60, 60, 60), width=6)
    d.pieslice([lx - 110, 120, lx + 110, 330], 180, 360, fill=(255, 255, 255))
    return img
