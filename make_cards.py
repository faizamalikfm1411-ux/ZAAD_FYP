"""Task S1-SA-01 · AR marker card design v1 — 2 card variants + plain QR baseline.

Each card is both:
  - a QR code that opens the ZAAD menu (single-QR entry), and
  - the image target for Mode 2 marker AR (MindAR) — so the artwork around the
    QR is dense, high-contrast and asymmetric (good tracking features), while the
    QR keeps a clean 4-module white quiet zone (reliable scanning).

Usage:  python3 make_cards.py [URL] [TABLE]
Output: ./out/S1-SA-01_card_*.png + .pdf  (A6 portrait, 105 x 148 mm @ 300 dpi)
"""
import sys, os, math, random
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont

URL = sys.argv[1] if len(sys.argv) > 1 else "https://zaad.app/m?t=01"
TABLE = sys.argv[2] if len(sys.argv) > 2 else "01"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
os.makedirs(OUT, exist_ok=True)

DPI, W, H = 300, 1240, 1748
YELLOW, YELLOW_D, RED, INK, WHITE, CREAM = (255, 184, 28), (230, 162, 0), (215, 20, 26), (41, 41, 41), (255, 255, 255), (255, 244, 214)
FONT = "/usr/share/fonts/truetype/google-fonts/ofl/dmsans/DMSans[opsz,wght].ttf"
TASK = "Task S1-SA-01 · AR marker card v1"


def font(size, weight="Regular"):
    f = ImageFont.truetype(FONT, size)
    try: f.set_variation_by_name(weight)
    except Exception: pass
    return f


def qr_matrix(url):
    p = cv2.QRCodeEncoder_Params(); p.correction_level = cv2.QRCodeEncoder_CORRECT_LEVEL_H
    m = cv2.QRCodeEncoder_create(p).encode(url) < 128
    ys, xs = np.where(m)
    return m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def qr_image(url, size_px, quiet=4):
    m = qr_matrix(url); n = m.shape[0] + 2 * quiet; mod = max(1, size_px // n)
    arr = np.full((n * mod, n * mod), 255, np.uint8)
    for y, x in zip(*np.where(m)):
        arr[(y + quiet) * mod:(y + quiet + 1) * mod, (x + quiet) * mod:(x + quiet + 1) * mod] = 0
    return Image.fromarray(arr).convert("RGB"), mod


def ctext(d, y, text, f, fill, w=W):
    d.text(((w - d.textlength(text, font=f)) / 2, y), text, font=f, fill=fill)


def logo(d, x, y, s, bg, fg):
    d.rounded_rectangle([x, y, x + s, y + s], radius=s * 0.24, fill=bg)
    d.line([x + s * .28, y + s * .72, x + s * .62, y + s * .38], fill=fg, width=max(3, s // 14))
    d.ellipse([x + s * .3, y + s * .26, x + s * .76, y + s * .72], outline=fg, width=max(3, s // 14))


# ---------- food doodles (original artwork, drawn procedurally) ----------
def doodle(d, kind, cx, cy, s, rot, col, w):
    def P(px, py):  # rotate a point around (cx, cy)
        c, si = math.cos(rot), math.sin(rot)
        return (cx + px * c - py * si, cy + px * si + py * c)
    if kind == "burger":
        d.chord([*P(-s, -s * .2), *P(s, s * .9)] if False else [cx - s, cy - s * .9, cx + s, cy + s * .3], 180, 360, outline=col, width=w)
        for k in (.15, .35):
            d.line([P(-s, s * k), P(s, s * k)], fill=col, width=w)
        d.rounded_rectangle([cx - s, cy + s * .5, cx + s, cy + s * .8], radius=s * .15, outline=col, width=w)
        for k in (-.5, 0, .5):
            px, py = P(k * s, -s * .55); d.ellipse([px - 4, py - 4, px + 4, py + 4], fill=col)
    elif kind == "chilli":
        pts = [P(-s, -s * .2), P(-s * .3, s * .3), P(s * .6, s * .2), P(s, -s * .3)]
        d.line(pts, fill=col, width=w * 2, joint="curve"); d.line([P(-s, -s * .2), P(-s * 1.2, -s * .6)], fill=col, width=w)
    elif kind == "leaf":
        d.polygon([P(-s, 0), P(0, -s * .55), P(s, 0), P(0, s * .55)], outline=col, width=w); d.line([P(-s, 0), P(s, 0)], fill=col, width=w)
    elif kind == "fork":
        d.line([P(0, -s), P(0, s)], fill=col, width=w)
        for k in (-.3, 0, .3): d.line([P(k * s, -s), P(k * s, -s * .4)], fill=col, width=w)
        d.line([P(-s * .3, -s * .4), P(s * .3, -s * .4)], fill=col, width=w)
    elif kind == "bowl":
        d.chord([cx - s, cy - s * .7, cx + s, cy + s * .9], 0, 180, outline=col, width=w)
        for k in (-.4, 0, .4): d.arc([cx + k * s - s * .2, cy - s * .9, cx + k * s + s * .2, cy - s * .2], 200, 340, fill=col, width=w)
    elif kind == "star":
        pts = [P(s * (1 if i % 2 == 0 else .45) * math.cos(i * math.pi / 5 - math.pi / 2), s * (1 if i % 2 == 0 else .45) * math.sin(i * math.pi / 5 - math.pi / 2)) for i in range(10)]
        d.polygon(pts, fill=col)
    elif kind == "dot":
        d.ellipse([cx - s * .35, cy - s * .35, cx + s * .35, cy + s * .35], fill=col)
    elif kind == "ring":
        d.ellipse([cx - s * .6, cy - s * .6, cx + s * .6, cy + s * .6], outline=col, width=w)
    elif kind == "tri":
        d.polygon([P(0, -s * .7), P(s * .7, s * .5), P(-s * .7, s * .5)], fill=col)


def scatter(d, box, keepout, seed, palette, n, size=(26, 64)):
    """Random, non-repeating doodles inside `box`, avoiding the `keepout` rectangles."""
    rnd = random.Random(seed); x0, y0, x1, y1 = box; placed = []
    kinds = ["burger", "chilli", "leaf", "fork", "bowl", "star", "dot", "ring", "tri", "chilli", "leaf", "dot"]
    tries = 0
    while len(placed) < n and tries < n * 60:
        tries += 1
        s = rnd.uniform(*size); cx, cy = rnd.uniform(x0 + s, x1 - s), rnd.uniform(y0 + s, y1 - s)
        if any(kx0 - s < cx < kx1 + s and ky0 - s < cy < ky1 + s for kx0, ky0, kx1, ky1 in keepout): continue
        if any(math.hypot(cx - px, cy - py) < (s + ps) * 0.9 for px, py, ps in placed): continue
        placed.append((cx, cy, s))
        doodle(d, rnd.choice(kinds), cx, cy, s, rnd.uniform(0, math.tau), rnd.choice(palette), max(4, int(s / 8)))


# ---------- Variant A — Brand (yellow, doodle field) ----------
def card_a():
    im = Image.new("RGB", (W, H), YELLOW); d = ImageDraw.Draw(im)
    q, mod = qr_image(URL, 640); pad = 32; qx, qy = (W - q.width) // 2, 470
    panel = (qx - pad, qy - pad, qx + q.width + pad, qy + q.height + pad)
    header = (60, 60, W - 60, 420); footer = (60, panel[3] + 30, W - 60, panel[3] + 380)
    scatter(d, (20, 20, W - 20, H - 20), [header, panel, footer], seed=11, palette=[INK, RED, WHITE, YELLOW_D], n=140)
    # header card
    d.rounded_rectangle(header, radius=40, fill=CREAM)
    logo(d, 100, 100, 92, INK, YELLOW); d.text((212, 106), "ZAAD", font=font(76, "Bold"), fill=INK)
    tb = f"TABLE {TABLE}"; ft = font(34, "Bold"); tw = d.textlength(tb, font=ft)
    d.rounded_rectangle([W - 100 - tw - 44, 116, W - 100, 182], radius=33, fill=INK); d.text((W - 100 - tw - 22, 128), tb, font=ft, fill=YELLOW)
    ctext(d, 236, "See your food in AR", font(80, "Bold"), INK)
    ctext(d, 334, "Scan to open the ZAAD menu", font(42), INK)
    # QR panel (white quiet zone kept clean)
    d.rounded_rectangle(panel, radius=44, fill=WHITE); im.paste(q, (qx, qy))
    # steps card
    d.rounded_rectangle(footer, radius=40, fill=CREAM)
    f, fn = font(38), font(32, "Bold")
    for i, t in enumerate(["Scan with your phone camera", "Pick a dish from the menu", "Point at this card to see it in AR"]):
        y = footer[1] + 36 + i * 78
        d.ellipse([110, y, 162, y + 52], fill=INK); tw = d.textlength(str(i + 1), font=fn); d.text((136 - tw / 2, y + 7), str(i + 1), font=fn, fill=YELLOW)
        d.text((186, y + 4), t, font=f, fill=INK)
    ctext(d, footer[3] - 62, "Keep this card flat on the table", font(30, "Bold"), INK)
    return im, mod


# ---------- Variant B — Framed (white, mosaic border) ----------
def card_b():
    im = Image.new("RGB", (W, H), WHITE); d = ImageDraw.Draw(im)
    rnd = random.Random(23); band = 150
    # irregular triangle mosaic in the border band (asymmetric, non-repeating)
    cell = 75
    for gy in range(0, H, cell):
        for gx in range(0, W, cell):
            if band <= gx < W - band and band <= gy < H - band: continue
            cols = [INK, YELLOW, RED, YELLOW_D, WHITE, CREAM]
            a, b = rnd.choice(cols), rnd.choice(cols)
            jx, jy = rnd.randint(-18, 18), rnd.randint(-18, 18)
            cx, cy = gx + cell / 2 + jx, gy + cell / 2 + jy
            d.polygon([(gx, gy), (gx + cell, gy), (cx, cy)], fill=a); d.polygon([(gx, gy + cell), (gx + cell, gy + cell), (cx, cy)], fill=b)
            d.polygon([(gx, gy), (gx, gy + cell), (cx, cy)], fill=rnd.choice(cols)); d.polygon([(gx + cell, gy), (gx + cell, gy + cell), (cx, cy)], fill=rnd.choice(cols))
    # asymmetric corner badge (breaks rotational symmetry for tracking)
    d.ellipse([W - band - 60, band - 70, W - band + 90, band + 80], fill=RED); doodle(d, "star", W - band + 15, band + 5, 44, 0.3, WHITE, 6)
    d.rounded_rectangle([band, band, W - band, H - band], radius=36, fill=WHITE, outline=INK, width=8)
    logo(d, (W - 250) // 2, band + 50, 80, YELLOW, INK); d.text(((W - 250) // 2 + 100, band + 54), "ZAAD", font=font(64, "Bold"), fill=INK)
    ctext(d, band + 150, "Smart AR menu", font(42, "Bold"), RED)
    q, mod = qr_image(URL, 760); qx, qy = (W - q.width) // 2, band + 225; im.paste(q, (qx, qy))
    y = qy + q.height + 30
    ctext(d, y, "Point your camera here", font(58, "Bold"), INK)
    ctext(d, y + 80, "Allergen check · Calories · ARIA", font(34), (92, 92, 92))
    tb = f"Table {TABLE}"; ft = font(38, "Bold"); tw = d.textlength(tb, font=ft)
    d.rounded_rectangle([(W - tw) / 2 - 30, H - band - 120, (W + tw) / 2 + 30, H - band - 44], radius=38, fill=YELLOW)
    ctext(d, H - band - 110, tb, ft, INK)
    return im, mod


def baseline():
    q, mod = qr_image(URL, 1000); im = Image.new("RGB", (W, H), WHITE)
    im.paste(q, ((W - q.width) // 2, (H - q.height) // 2)); return im, mod


CARDS = [("A_brand", card_a), ("B_framed", card_b), ("baseline_plain", baseline)]

if __name__ == "__main__":
    n = qr_matrix(URL).shape[0]
    print(f"{TASK}\nURL={URL}  QR={n}x{n} modules  ECC=H")
    for name, fn in CARDS:
        im, mod = fn()
        im.save(os.path.join(OUT, f"S1-SA-01_card_{name}.png"), dpi=(DPI, DPI))
        im.save(os.path.join(OUT, f"S1-SA-01_card_{name}.pdf"), resolution=DPI)
        print(f"  {name}: module {mod / DPI * 25.4:.2f} mm · QR printed ≈ {n * mod / DPI * 25.4:.1f} mm")
