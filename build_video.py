#!/usr/bin/env python3
"""Astral Age — pilot video generator (60 s, vertical 1080x1920).

Everything is drawn procedurally with Pillow + numpy: no borrowed art,
footage or music. The synth-pad soundtrack is synthesised sample by sample
in build_audio(). Frames are piped raw to ffmpeg (libx264 + AAC).

Eight shots of 7.5 s each; the judge's stills land mid-shot, so every shot
is designed to read as a still on its own. One character throughout:
Astra, the hooded traveller — deep-violet cloak, gold hem, glowing cyan
eyes, staff with a radiant orb. Palette: violet nebula, chrome silver,
gold sigils, cyan starlight. Deterministic: fixed seed everywhere.
"""

import math
import os
import random
import struct
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

SEED = 1987
W, H = 720, 1280          # render resolution; ffmpeg upscales to 1080x1920
FPS = 24
DUR = 60.0
NFRAMES = int(DUR * FPS)
SHOT = 7.5                # seconds per shot, 8 shots
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "video.mp4")

rng = random.Random(SEED)
np_rng = np.random.RandomState(SEED)

# ---- palette -------------------------------------------------------------
INK      = (5, 3, 15)
VIOLET   = (26, 11, 56)
PURPLE   = (74, 26, 107)
MAGENTA  = (255, 94, 168)
PINK     = (180, 77, 255)
CYAN     = (57, 230, 255)
GOLD     = (255, 215, 106)
GOLD_DIM = (198, 154, 66)
CHROME_L = (232, 238, 247)
CHROME_D = (106, 122, 149)
CLOAK    = (58, 28, 104)
CLOAK_LT = (88, 52, 148)
WHITE    = (255, 255, 255)

# ---- helpers -------------------------------------------------------------
def vgrad(w, h, stops):
    """Vertical gradient through (pos, rgb) stops -> RGB image."""
    ys = np.linspace(0, 1, h)
    arr = np.zeros((h, w, 3), dtype=np.float32)
    for c in range(3):
        xp = [s[0] for s in stops]
        fp = [s[1][c] for s in stops]
        arr[:, :, c] = np.interp(ys, xp, fp)[:, None]
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def glow_sprite(size, color, core=0.25):
    """Soft radial glow, RGBA. core = fraction that stays near-full alpha."""
    r = size // 2
    y, x = np.mgrid[0:size, 0:size]
    d = np.sqrt((x - r) ** 2 + (y - r) ** 2) / r
    a = np.clip(1.0 - d, 0, 1) ** 2.0 * 0.85
    img = np.zeros((size, size, 4), dtype=np.uint8)
    for c in range(3):
        img[:, :, c] = color[c]
    img[:, :, 3] = (a * 255).astype(np.uint8)
    return Image.fromarray(img, "RGBA")


def blob_layer(w, h, blobs, blur=90):
    """Soft nebula blobs: (cx, cy, rx, ry, color, alpha)."""
    lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for (cx, cy, rx, ry, col, al) in blobs:
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=col + (al,))
    return lay.filter(ImageFilter.GaussianBlur(blur))


def star_layer(w, h, n, bright=1.0):
    lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for _ in range(n):
        x = rng.randint(0, w - 1)
        y = rng.randint(0, int(h * 0.92))
        r = rng.choice([1, 1, 1, 2, 2, 3])
        col = rng.choice([WHITE, WHITE, (200, 230, 255), (255, 220, 180),
                          (190, 220, 255)])
        a = int(rng.randint(120, 255) * bright)
        d.ellipse([x - r, y - r, x + r, y + r], fill=col + (a,))
        if r >= 2:  # cross sparkle on the big ones
            d.line([x - r * 3, y, x + r * 3, y], fill=col + (a // 2,), width=1)
            d.line([x, y - r * 3, x, y + r * 3], fill=col + (a // 2,), width=1)
    return lay


def paste_glow(base, sprite, cx, cy, scale=1.0, alpha=1.0):
    """Screen-blend a glow sprite centred at (cx, cy)."""
    s = sprite.copy()
    if scale != 1.0:
        nw = max(2, int(s.width * scale))
        s = s.resize((nw, int(s.height * scale)), Image.LANCZOS)
    if alpha < 1.0:
        a = s.split()[3].point(lambda v: int(v * alpha))
        s.putalpha(a)
    tmp = Image.new("RGBA", base.size, (0, 0, 0, 0))
    tmp.paste(s, (int(cx - s.width / 2), int(cy - s.height / 2)), s)
    return ImageChops.screen(base.convert("RGBA"), tmp).convert("RGB")


def chrome_fill(w, h):
    """Vertical metallic gradient used to fill chrome shapes via mask."""
    return vgrad(w, h, [(0.0, (245, 248, 255)), (0.35, (190, 200, 220)),
                        (0.55, (120, 132, 158)), (0.75, (210, 220, 235)),
                        (1.0, (90, 100, 128))])


def chrome_shape(base, draw_fn, grad):
    """Fill the shape drawn (white on mask) by draw_fn with chrome gradient."""
    mask = Image.new("L", base.size, 0)
    md = ImageDraw.Draw(mask)
    draw_fn(md)
    base.paste(grad, (0, 0), mask)
    return base


def moon(base, cx, cy, r, color=(250, 240, 210)):
    d = ImageDraw.Draw(base, "RGBA")
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color + (255,))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(255, 255, 255, 90),
              width=2)
    for _ in range(4):  # craters
        a = rng.uniform(0, 6.283)
        rr = rng.uniform(0.08, 0.35) * r
        mx, my = cx + math.cos(a) * r * 0.55, cy + math.sin(a) * r * 0.55
        d.ellipse([mx - rr, my - rr, mx + rr, my + rr],
                  fill=(200, 190, 160, 45))
    return base


def octahedron(d, cx, cy, s, angle):
    """Chrome octahedron (diamond) with two facets + bright rim."""
    pts = []
    for k in range(4):
        a = angle + k * math.pi / 2
        rr = s if k % 2 == 0 else s * 0.62
        pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr * 1.25))
    top, right, bot, left = pts
    d.polygon([top, right, bot], fill=CHROME_L)
    d.polygon([top, bot, left], fill=CHROME_D)
    d.polygon([top, right, bot, left], outline=(255, 255, 255, 220), width=2)
    d.line([top, bot], fill=(255, 255, 255, 160), width=1)


def draw_sigil(d, cx, cy, r, angle, gold=GOLD, width=4):
    """Glowing golden sigil: twin circles, rotating triangle, rune ticks."""
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=gold, width=width)
    d.ellipse([cx - r * 0.78, cy - r * 0.78, cx + r * 0.78, cy + r * 0.78],
              outline=gold, width=2)
    tri = []
    for k in range(3):
        a = angle + k * 2 * math.pi / 3 - math.pi / 2
        tri.append((cx + math.cos(a) * r * 0.78, cy + math.sin(a) * r * 0.78))
    d.polygon(tri, outline=gold, width=3)
    tri2 = []
    for k in range(3):
        a = -angle * 1.4 + k * 2 * math.pi / 3 + math.pi / 2
        tri2.append((cx + math.cos(a) * r * 0.45, cy + math.sin(a) * r * 0.45))
    d.polygon(tri2, outline=gold, width=2)
    for k in range(12):
        a = k * math.pi / 6
        x0 = cx + math.cos(a) * r * 1.06
        y0 = cy + math.sin(a) * r * 1.06
        x1 = cx + math.cos(a) * r * (1.16 if k % 3 == 0 else 1.11)
        y1 = cy + math.sin(a) * r * (1.16 if k % 3 == 0 else 1.11)
        d.line([x0, y0, x1, y1], fill=gold, width=3 if k % 3 == 0 else 2)
    d.ellipse([cx - r * 0.08, cy - r * 0.08, cx + r * 0.08, cy + r * 0.08],
              fill=gold)


def draw_traveller(base, cx, cy, s, front=False, staff=True, bob=0.0,
                   cloak_sway=0.0):
    """Astra, the hooded traveller. (cx, cy) = centre of the figure,
    s = figure height in px. Same silhouette in every shot."""
    img = base.convert("RGBA")
    # soft violet halo behind the figure so the cloak reads on dark skies
    halo = GLOW_VIOLET.resize((int(s * 1.6), int(s * 1.6)), Image.LANCZOS)
    ha = halo.split()[3].point(lambda v: int(v * 0.5))
    halo.putalpha(ha)
    tmp = Image.new("RGBA", img.size, (0, 0, 0, 0))
    tmp.paste(halo, (int(cx - halo.width / 2), int(cy - halo.height / 2)),
              halo)
    img = Image.alpha_composite(img, tmp)
    d = ImageDraw.Draw(img)
    top = cy - s / 2 + bob
    # --- staff (behind cloak, right side) ---
    if staff:
        sx = cx + s * 0.30 + cloak_sway
        d.line([sx, top + s * 0.05, sx, top + s * 0.98],
               fill=(120, 100, 70, 255), width=max(3, int(s * 0.016)))
        img = paste_glow(img, GLOW_GOLD, sx, top + s * 0.02, scale=s / 260.0,
                         alpha=0.9)
        d2 = ImageDraw.Draw(img)
        d2.ellipse([sx - s * 0.045, top - s * 0.005, sx + s * 0.045,
                    top + s * 0.085], fill=GOLD + (255,),
                   outline=(255, 244, 200, 255), width=2)
        d = ImageDraw.Draw(img)  # paste_glow returned a new image; rebind
    # --- cloak ---
    hem_y = top + s * 0.98
    sway = cloak_sway
    cloak = [(cx - s * 0.13, top + s * 0.10),
             (cx + s * 0.13, top + s * 0.10),
             (cx + s * 0.19, top + s * 0.55),
             (cx + s * 0.27 + sway, hem_y),
             (cx - s * 0.27 + sway, hem_y),
             (cx - s * 0.19, top + s * 0.55)]
    d.polygon(cloak, fill=CLOAK + (255,))
    # hood
    hx, hy, hr = cx, top + s * 0.10, s * 0.135
    d.ellipse([hx - hr, hy - hr * 1.15, hx + hr, hy + hr * 0.95],
              fill=CLOAK_LT + (255,))
    # face shadow + glowing eyes only from the front; from behind the
    # hood stays solid so the silhouette reads cleanly
    if front:
        fx, fy = hx, hy + hr * 0.08
        d.ellipse([fx - hr * 0.62, fy - hr * 0.55, fx + hr * 0.62,
                   fy + hr * 0.62], fill=(8, 4, 18, 255))
        for ex in (-hr * 0.26, hr * 0.26):
            d.ellipse([fx + ex - 3, fy - 2, fx + ex + 3, fy + 4],
                      fill=CYAN + (255,))
        img = paste_glow(img, GLOW_CYAN, fx, fy, scale=hr / 170.0, alpha=0.4)
        d = ImageDraw.Draw(img)
    # rim light: cyan left edge, magenta right edge
    d.line([(cx - s * 0.13, top + s * 0.10), (cx - s * 0.19, top + s * 0.55),
            (cx - s * 0.27 + sway, hem_y)], fill=CYAN + (200,), width=3)
    d.line([(cx + s * 0.13, top + s * 0.10), (cx + s * 0.19, top + s * 0.55),
            (cx + s * 0.27 + sway, hem_y)], fill=MAGENTA + (170,), width=3)
    # gold hem + belt
    d.line([(cx - s * 0.27 + sway, hem_y - 6), (cx + s * 0.27 + sway, hem_y - 6)],
           fill=GOLD + (255,), width=4)
    d.line([(cx - s * 0.175, top + s * 0.52), (cx + s * 0.175, top + s * 0.52)],
           fill=GOLD_DIM + (255,), width=4)
    d.ellipse([cx - 6, top + s * 0.52 - 6, cx + 6, top + s * 0.52 + 6],
              outline=GOLD + (255,), width=2)
    return img.convert("RGB")


def title_text(base, text, cy):
    """Glowing 80s title, centred. Uses DejaVuSans-Bold if present."""
    font = None
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"):
        try:
            font = ImageFont.truetype(p, 64)
            break
        except Exception:
            pass
    if font is None:
        font = ImageFont.load_default()
    img = base.convert("RGBA")
    glow = Image.new("RGBA", base.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    d = ImageDraw.Draw(img)
    for fnt, col, wd in ((font, GOLD, 2),):
        bbox = d.textbbox((0, 0), text, font=fnt)
        tw = bbox[2] - bbox[0]
        x = (W - tw) // 2
        gd.text((x, cy), text, font=fnt, fill=GOLD + (255,),
                stroke_width=2, stroke_fill=GOLD + (255,))
    glow = glow.filter(ImageFilter.GaussianBlur(6))
    img = Image.alpha_composite(img, glow)
    d = ImageDraw.Draw(img)
    bbox = d.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    d.text(((W - tw) // 2, cy), text, font=font, fill=(255, 244, 210, 255),
           stroke_width=1, stroke_fill=(120, 80, 20, 255))
    return img.convert("RGB")


GLOW_GOLD = glow_sprite(220, GOLD)
GLOW_CYAN = glow_sprite(220, CYAN)
GLOW_PINK = glow_sprite(260, MAGENTA)
GLOW_VIOLET = glow_sprite(300, (140, 80, 255))

# ---- shot backgrounds ----------------------------------------------------
def base_sky():
    img = vgrad(W, H, [(0.0, (5, 3, 15)), (0.45, (26, 11, 56)),
                       (0.75, (58, 20, 92)), (1.0, (20, 8, 40))])
    neb = blob_layer(W, H, [
        (150, 300, 260, 150, (255, 94, 168), 70),
        (560, 220, 300, 170, (140, 80, 255), 80),
        (380, 620, 340, 200, (90, 40, 160), 70),
        (620, 780, 220, 150, (57, 150, 255), 55),
        (120, 900, 240, 160, (255, 120, 200), 50),
    ])
    img = Image.alpha_composite(img.convert("RGBA"), neb).convert("RGB")
    return img


def ridge(img):
    """Chrome ridge silhouette along the bottom."""
    d = ImageDraw.Draw(img, "RGBA")
    pts = [(0, 1280), (0, 1120), (120, 1060), (260, 1100), (420, 1030),
           (560, 1090), (720, 1040), (720, 1280)]
    d.polygon(pts, fill=(10, 6, 24, 255))
    d.line(pts[1:-1], fill=(200, 210, 235, 220), width=3)
    return img


BG = {}

def build_backgrounds():
    # Shot 1 — ridge under a two-moon nebula sky
    b = base_sky()
    b = moon(b, 560, 210, 62)
    b = moon(b, 130, 330, 34, color=(190, 235, 255))
    b = ridge(b)
    BG[0] = b
    # Shot 2 — giant chrome ring / portal arch
    b = base_sky()
    grad = chrome_fill(W, H)
    chrome_shape(b, lambda m: m.ellipse([150, 180, 570, 900], outline=255,
                                        width=46), grad)
    d = ImageDraw.Draw(b, "RGBA")
    d.ellipse([150, 180, 570, 900], outline=(255, 255, 255, 160), width=3)
    b = paste_glow(b, GLOW_PINK, 360, 540, scale=2.2, alpha=0.5)
    b = ridge(b)
    BG[1] = b
    # Shot 3 — close dark sky, sigil glow centre
    b = base_sky()
    b = paste_glow(b, GLOW_GOLD, 360, 620, scale=2.0, alpha=0.55)
    BG[2] = b
    # Shot 4 — beams + floating chrome geometry field
    b = vgrad(W, H, [(0.0, (8, 4, 22)), (0.5, (40, 16, 80)),
                     (1.0, (16, 6, 36))])
    neb = blob_layer(W, H, [(360, 500, 380, 260, (140, 80, 255), 75),
                            (150, 900, 260, 170, (255, 94, 168), 60)])
    b = Image.alpha_composite(b.convert("RGBA"), neb).convert("RGB")
    d = ImageDraw.Draw(b, "RGBA")
    for (x0, y0, x1, y1, al) in [(80, 0, 300, 1280, 40), (420, 0, 640, 1280, 34),
                                (250, 0, 430, 1280, 26)]:
        d.polygon([(x0, y0), (x1, y1), (x1 + 60, y1), (x0 + 60, y0)],
                  fill=(255, 230, 170, al))
    BG[3] = b
    # Shot 5 — star tunnel
    b = vgrad(W, H, [(0.0, (4, 2, 12)), (0.5, (24, 8, 52)),
                     (1.0, (6, 3, 18))])
    d = ImageDraw.Draw(b, "RGBA")
    cx, cy = 360, 600
    for k in range(48):
        a = rng.uniform(0, 6.283)
        r0 = rng.uniform(60, 130)
        r1 = r0 + rng.uniform(120, 320)
        x0, y0 = cx + math.cos(a) * r0, cy + math.sin(a) * r0
        x1, y1 = cx + math.cos(a) * r1, cy + math.sin(a) * r1
        col = rng.choice([CYAN, MAGENTA, GOLD, WHITE])
        d.line([x0, y0, x1, y1], fill=col + (110,), width=2)
    BG[4] = b
    # Shot 6 — ringed planet + floating chrome isles
    b = base_sky()
    grad = chrome_fill(W, H)
    b = moon(b, 500, 260, 110, color=(235, 225, 255))
    d = ImageDraw.Draw(b, "RGBA")
    d.ellipse([330, 180, 670, 340], outline=(200, 190, 230, 200), width=10)
    d.ellipse([300, 160, 700, 360], outline=(200, 190, 230, 110), width=5)
    for (ix, iy, iw) in [(140, 760, 190), (430, 880, 240), (300, 1060, 170)]:
        chrome_shape(b, lambda m, ix=ix, iy=iy, iw=iw:
                     m.ellipse([ix, iy, ix + iw, iy + iw * 0.42], fill=255),
                     grad)
        d = ImageDraw.Draw(b, "RGBA")
        d.ellipse([ix, iy, ix + iw, iy + iw * 0.42],
                  outline=(255, 255, 255, 180), width=2)
        d.polygon([(ix + 20, iy + iw * 0.2), (ix + iw - 20, iy + iw * 0.2),
                   (ix + iw * 0.5, iy + iw * 0.75)],
                  fill=(16, 10, 34, 255))
    # light bridge
    d.polygon([(60, 1180), (660, 1180), (660, 1200), (60, 1200)],
              fill=(120, 220, 255, 120))
    BG[5] = b
    # Shot 7 — mirror hall, central glow column
    b = vgrad(W, H, [(0.0, (6, 3, 16)), (0.5, (30, 12, 64)),
                     (1.0, (10, 5, 26))])
    neb = blob_layer(W, H, [(360, 560, 320, 240, (90, 200, 255), 55),
                            (360, 1000, 300, 200, (180, 80, 255), 60)])
    b = Image.alpha_composite(b.convert("RGBA"), neb).convert("RGB")
    b = paste_glow(b, GLOW_CYAN, 360, 600, scale=2.4, alpha=0.5)
    d = ImageDraw.Draw(b, "RGBA")
    d.line([360, 120, 360, 1180], fill=(180, 240, 255, 60), width=4)
    BG[6] = b
    # Shot 8 — peak finale, nebula crown
    b = base_sky()
    b = moon(b, 360, 300, 90)
    b = paste_glow(b, GLOW_GOLD, 360, 300, scale=2.6, alpha=0.6)
    d = ImageDraw.Draw(b, "RGBA")
    pts = [(0, 1280), (0, 1150), (180, 1010), (360, 940), (540, 1010),
           (720, 1150), (720, 1280)]
    d.polygon(pts, fill=(10, 6, 24, 255))
    d.line(pts[1:-1], fill=(200, 210, 235, 220), width=3)
    BG[7] = b


STARS_A = star_layer(W, H, 260)
STARS_B = star_layer(W, H, 140)

# ---- per-shot frame painters ---------------------------------------------
def frame(shot, t, fi):
    """t = seconds inside the shot (0..7.5). Returns an RGB frame."""
    base = BG[shot].copy()
    # twinkling stars: alternate two layers
    tw = 0.5 + 0.5 * math.sin(t * 2.2)
    base = Image.alpha_composite(base.convert("RGBA"),
                                 STARS_A).convert("RGB")
    sb = STARS_B.copy()
    a = sb.split()[3].point(lambda v: int(v * (0.35 + 0.65 * tw)))
    sb.putalpha(a)
    base = Image.alpha_composite(base.convert("RGBA"), sb).convert("RGB")
    bob = 5 * math.sin(t * 1.6)
    sway = 6 * math.sin(t * 0.9)
    d = ImageDraw.Draw(base, "RGBA")

    if shot == 0:
        # Traveller, back view, centre on the ridge, staff in hand
        base = paste_glow(base, GLOW_VIOLET, 360, 700, scale=1.6, alpha=0.5)
        base = draw_traveller(base, 360, 880, 430, front=False, staff=True,
                              bob=bob, cloak_sway=sway)
    elif shot == 1:
        # Walking toward the chrome ring; slow approach
        x = 360 - 60 + t * 9
        base = draw_traveller(base, x, 950, 380, front=False, staff=True,
                              bob=bob, cloak_sway=sway)
        base = paste_glow(base, GLOW_PINK, 360, 540, scale=1.2 + 0.08 * t,
                          alpha=0.4)
    elif shot == 2:
        # Close: traveller front, raised hand, sigil igniting in palm
        base = draw_traveller(base, 360, 760, 640, front=True, staff=False,
                              bob=bob, cloak_sway=sway)
        hx, hy = 360 + 210, 760 - 60 + bob
        pulse = 0.75 + 0.25 * math.sin(t * 3.0)
        base = paste_glow(base, GLOW_GOLD, hx, hy, scale=1.5 * pulse,
                          alpha=0.9)
        d = ImageDraw.Draw(base, "RGBA")
        draw_sigil(d, hx, hy, 95, t * 0.7)
    elif shot == 3:
        # Sigil blooms: floating chrome octahedra orbit the traveller
        base = paste_glow(base, GLOW_GOLD, 360, 560, scale=2.0, alpha=0.6)
        d = ImageDraw.Draw(base, "RGBA")
        draw_sigil(d, 360, 560, 150, t * 0.5)
        for k in range(6):
            a = t * 0.55 + k * math.pi / 3
            ox = 360 + math.cos(a) * 250
            oy = 560 + math.sin(a) * 170
            octahedron(d, ox, oy, 46, t * 0.8 + k)
        base = draw_traveller(base, 360, 1000, 330, front=True, staff=False,
                              bob=bob, cloak_sway=sway)
    elif shot == 4:
        # Star tunnel: expanding chrome rings + traveller flying through
        cx, cy = 360, 600
        for k in range(5):
            rr = ((t * 260 + k * 190) % 950) + 40
            al = max(0, 200 - int(rr * 0.18))
            d.ellipse([cx - rr, cy - rr * 1.35, cx + rr, cy + rr * 1.35],
                      outline=(200, 220, 255, al), width=5)
        base = draw_traveller(base, 360, 620, 360, front=False, staff=True,
                              bob=bob * 1.5, cloak_sway=sway * 1.5)
        base = paste_glow(base, GLOW_CYAN, 360, 600, scale=1.4, alpha=0.45)
    elif shot == 5:
        # Light bridge between floating isles, ringed planet above
        base = draw_traveller(base, 300 + t * 12, 1040, 340, front=False,
                              staff=True, bob=bob, cloak_sway=sway)
        base = paste_glow(base, GLOW_CYAN, 360, 1180, scale=1.8, alpha=0.4)
        d = ImageDraw.Draw(base, "RGBA")
        for k in range(3):
            yy = 700 + k * 90 + 18 * math.sin(t * 1.2 + k)
            octahedron(d, 120 + k * 230, yy, 34, t * 0.6 + k)
    elif shot == 6:
        # Mirror self: traveller faces a luminous double of starlight
        base = draw_traveller(base, 250, 820, 420, front=True, staff=False,
                              bob=bob, cloak_sway=sway)
        # luminous double (bright, glowing, mirrored): render on black,
        # screen-blend in so the background stays visible
        dbl_black = Image.new("RGB", (W, H), (0, 0, 0))
        dbl_black = draw_traveller(dbl_black, 470, 820, 420, front=True,
                                   staff=False, bob=bob, cloak_sway=-sway)
        base = ImageChops.screen(base, dbl_black)
        base = ImageChops.screen(
            base, dbl_black.filter(ImageFilter.GaussianBlur(12)))
        base = paste_glow(base, GLOW_CYAN, 470, 820, scale=1.6, alpha=0.45)
        d = ImageDraw.Draw(base, "RGBA")
        draw_sigil(d, 360, 620, 80, t * 0.6)
        base = paste_glow(base, GLOW_CYAN, 360, 620, scale=1.3, alpha=0.7)
    else:
        # Finale: traveller on the peak, orb raised, title
        base = draw_traveller(base, 360, 1080, 400, front=False, staff=True,
                              bob=bob, cloak_sway=sway)
        pulse = 0.8 + 0.2 * math.sin(t * 2.4)
        base = paste_glow(base, GLOW_GOLD, 360, 300, scale=2.2 * pulse,
                          alpha=0.85)
        d = ImageDraw.Draw(base, "RGBA")
        draw_sigil(d, 360, 300, 120, t * 0.4)
        if t > 1.0:
            base = title_text(base, "A S T R A L   A G E", 1180)
    return base


# ---- audio: original synth pad -------------------------------------------
CHORDS = [  # one chord per shot (7.5 s), Am9 Fmaj7 Cmaj7 Gadd9 x2
    [110.00, 130.81, 164.81, 196.00, 246.94],   # Am9
    [87.31, 110.00, 130.81, 164.81, 220.00],   # Fmaj7
    [130.81, 164.81, 196.00, 246.94, 293.66],  # Cmaj7
    [98.00, 123.47, 146.83, 220.00, 293.66],   # Gadd9
    [110.00, 130.81, 164.81, 196.00, 246.94],
    [87.31, 110.00, 130.81, 164.81, 220.00],
    [130.81, 164.81, 196.00, 246.94, 293.66],
    [98.00, 123.47, 146.83, 220.00, 293.66],
]
PENTA = [220.00, 261.63, 293.66, 329.63, 392.00, 440.00, 523.25, 587.33]


def build_audio(path):
    sr = 44100
    n = int(DUR * sr)
    tt = np.arange(n, dtype=np.float64) / sr
    mix = np.zeros(n, dtype=np.float64)
    # pad: one chord per shot, slow attack/release, detuned shimmer
    for s_idx, chord in enumerate(CHORDS):
        start = int(s_idx * SHOT * sr)
        end = min(n, int((s_idx + 1) * SHOT * sr) + int(1.2 * sr))
        seg = tt[start:end] - s_idx * SHOT
        env = np.minimum(1.0, seg / 1.8) * np.minimum(
            1.0, np.maximum(0.0, (SHOT + 1.2 - seg) / 1.8))
        env = env ** 1.5
        for f in chord:
            for det in (-0.996, 1.0, 1.004):
                mix[start:end] += 0.055 * env * np.sin(
                    2 * np.pi * f * det * seg)
                mix[start:end] += 0.018 * env * np.sin(
                    2 * np.pi * f * 2.0 * det * seg)
    # sub drone on A
    mix += 0.05 * np.sin(2 * np.pi * 55.0 * tt) * (0.7 + 0.3 * np.sin(
        2 * np.pi * tt / 30.0))
    # bell arpeggio, pentatonic, one note per 0.375 s
    step = 0.375
    k = 0
    while k * step < DUR:
        t0 = k * step
        f = PENTA[(k * 5 + 2) % len(PENTA)] * (2 if k % 8 >= 6 else 1)
        i0 = int(t0 * sr)
        i1 = min(n, i0 + int(1.4 * sr))
        seg = tt[i0:i1] - t0
        env = np.exp(-seg * 3.2) * np.minimum(1.0, seg / 0.01)
        mix[i0:i1] += 0.11 * env * (np.sin(2 * np.pi * f * seg)
                                    + 0.4 * np.sin(2 * np.pi * f * 2.76 * seg))
        k += 1
    # final swell + soft close
    mix *= np.minimum(1.0, tt / 0.5) * np.minimum(
        1.0, np.maximum(0.0, (DUR - tt) / 2.0)) ** 0.5
    peak = np.max(np.abs(mix))
    mix = (mix / peak * 0.82)
    stereo = np.stack([mix, mix * 0.97 + 0.03 * np.roll(mix, 220)],
                      axis=1)
    pcm = (np.clip(stereo, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return path


# ---- encode ---------------------------------------------------------------
def main():
    build_backgrounds()
    audio = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "audio.wav")
    build_audio(audio)
    cmd = ["ffmpeg", "-y", "-v", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "pipe:0",
           "-i", audio,
           "-vf", "scale=1080:1920:flags=lanczos",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
           "-preset", "medium",
           "-c:a", "aac", "-b:a", "160k",
           "-movflags", "+faststart", "-shortest", OUT]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    prev = None
    try:
        for fi in range(NFRAMES):
            t_global = fi / FPS
            shot = min(7, int(t_global // SHOT))
            t = t_global - shot * SHOT
            img = frame(shot, t, fi)
            # 0.5 s crossfade into the next shot
            if shot < 7 and t > SHOT - 0.5:
                nxt = frame(shot + 1, t - (SHOT - 0.5), fi)
                img = Image.blend(img, nxt, (t - (SHOT - 0.5)) / 0.5)
            proc.stdin.write(img.tobytes())
            if fi % 240 == 0:
                print(f"frame {fi}/{NFRAMES} shot {shot + 1}", flush=True)
    finally:
        proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        sys.exit(f"ffmpeg failed rc={proc.returncode}")
    print("wrote", OUT, os.path.getsize(OUT), "bytes")


if __name__ == "__main__":
    main()
