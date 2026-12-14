"""Task S2-SA-04 · Marker card v2 (from v1 variant B, the S1-SA-01 recommendation).

v2 changes vs v1-B, aimed at the weak spot in the S1-SA-01 test (tilted views had the fewest matches):
  1. Feature islands inside the white panel (left/right of the logo, beside the text block):
     small asymmetric high-contrast doodles, so features cover the whole card, not just the border.
  2. Finer mosaic on the inner edge of the border band (more corners close to the QR = more matches
     when the far edge of the card is foreshortened by tilt).
  3. Second asymmetric badge, bottom-left, so the card can't be confused when rotated 180°.
  4. The QR keeps its 4-module white quiet zone (scan reliability unchanged).

Outputs (out/):
  S2-SA-04_card_v2.png             A6 105x148 mm @300 dpi (artwork)
  S2-SA-04_card_v2_print.pdf       A6 + 3 mm bleed + crop marks (send to printer)
  S2-SA-04_card_v2_A4_x4.pdf       4 cards on one A4 sheet (home/office printing, cut on marks)
  S2-SA-04_target.png              1000 px target image to compile into targets.mind
Usage: python3 make_card_v2.py [URL] [TABLE]
"""
import sys, os, random, math
from PIL import Image, ImageDraw
import cards_v1 as v1

URL = sys.argv[1] if len(sys.argv) > 1 else v1.URL
TABLE = sys.argv[2] if len(sys.argv) > 2 else v1.TABLE
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
W, H, DPI = v1.W, v1.H, v1.DPI
INK, YELLOW, YELLOW_D, RED, WHITE, CREAM = v1.INK, v1.YELLOW, v1.YELLOW_D, v1.RED, v1.WHITE, v1.CREAM


def card_v2():
    im = Image.new("RGB", (W, H), WHITE); d = ImageDraw.Draw(im)
    rnd = random.Random(23); band = 150
    cols = [INK, YELLOW, RED, YELLOW_D, WHITE, CREAM]
    for gy in range(0, H, 75):
        for gx in range(0, W, 75):
            if band <= gx < W - band and band <= gy < H - band: continue
            inner = (gx in (75, W - band) or gy in (75, H - band - 1)) or (75 <= gx < band) or (W - band <= gx < W - 75) or (75 <= gy < band) or (H - band <= gy < H - 75)
            cell = (37 if inner else 75) if os.environ.get("FINE", "0") == "1" else 75  # (2) finer cells on the inner ring
            for sy in range(gy, gy + 75, cell):
                for sx in range(gx, gx + 75, cell):
                    jx, jy = rnd.randint(-cell // 4, cell // 4), rnd.randint(-cell // 4, cell // 4)
                    cx, cy = sx + cell / 2 + jx, sy + cell / 2 + jy
                    for tri in ([(sx, sy), (sx + cell, sy)], [(sx, sy + cell), (sx + cell, sy + cell)],
                                [(sx, sy), (sx, sy + cell)], [(sx + cell, sy), (sx + cell, sy + cell)]):
                        d.polygon(tri + [(cx, cy)], fill=rnd.choice(cols))
    # (3) two asymmetric badges: top-right red star, bottom-left ink ring
    d.ellipse([W - band - 60, band - 70, W - band + 90, band + 80], fill=RED); v1.doodle(d, "star", W - band + 15, band + 5, 44, 0.3, WHITE, 6)
    d.ellipse([band - 80, H - band - 70, band + 60, H - band + 70], fill=INK); v1.doodle(d, "leaf", band - 10, H - band, 40, 0.7, YELLOW, 6)
    d.rounded_rectangle([band, band, W - band, H - band], radius=36, fill=WHITE, outline=INK, width=8)
    q, mod = v1.qr_image(URL, 760); qx, qy = (W - q.width) // 2, band + 225
    # (1) feature islands in the white panel, kept out of the QR quiet zone and text
    keep = [(qx - 10, qy - 10, qx + q.width + 10, qy + q.height + 10),
            ((W - 330) // 2, band + 30, (W + 330) // 2, band + 205),
            (band + 40, qy + q.height + 15, W - band - 40, qy + q.height + 150),
            ((W - 320) // 2, H - band - 135, (W + 320) // 2, H - band - 30)]
    v1.scatter(d, (band + 24, band + 24, W - band - 24, H - band - 24), keep, seed=41,
               palette=[INK, RED, YELLOW_D], n=70, size=(18, 32))
    v1.logo(d, (W - 250) // 2, band + 50, 80, YELLOW, INK); d.text(((W - 250) // 2 + 100, band + 54), "ZAAD", font=v1.font(64, "Bold"), fill=INK)
    v1.ctext(d, band + 150, "Smart AR menu", v1.font(42, "Bold"), RED)
    im.paste(q, (qx, qy))
    y = qy + q.height + 30
    v1.ctext(d, y, "Point your camera here", v1.font(58, "Bold"), INK)
    v1.ctext(d, y + 80, "Allergen check · Calories · ARIA", v1.font(34), (92, 92, 92))
    tb = f"Table {TABLE}"; ft = v1.font(38, "Bold"); tw = d.textlength(tb, font=ft)
    d.rounded_rectangle([(W - tw) / 2 - 30, H - band - 120, (W + tw) / 2 + 30, H - band - 44], radius=38, fill=YELLOW)
    v1.ctext(d, H - band - 110, tb, ft, INK)
    return im, mod


def mm(x): return round(x / 25.4 * DPI)


def print_pdf(card):
    """A6 + 3 mm bleed (artwork edge pixels extended) + crop marks on a slightly larger page."""
    b, m = mm(3), mm(10)
    bleed = card.resize((W + 2 * b, H + 2 * b))  # scale-to-bleed keeps the edge mosaic continuous
    bleed.paste(card, (b, b))
    page = Image.new("RGB", (W + 2 * m, H + 2 * m), "white"); page.paste(bleed, (m - b, m - b))
    d = ImageDraw.Draw(page); L = mm(6)
    for x in (m, m + W):
        for y in (m, m + H):
            sx = -1 if x == m else 1; sy = -1 if y == m else 1
            d.line([(x, y + sy * b), (x, y + sy * (b + L))], fill="black", width=3)
            d.line([(x + sx * b, y), (x + sx * (b + L), y)], fill="black", width=3)
    d.text((m, mm(2)), "Task S2-SA-04 · ZAAD marker card v2 · A6 105x148 mm · 3 mm bleed · print at 100% (no 'fit to page')", fill="black", font=v1.font(28))
    page.save(os.path.join(OUT, "S2-SA-04_card_v2_print.pdf"), resolution=DPI)


def a4_sheet(card):
    A4W, A4H = mm(210), mm(297); page = Image.new("RGB", (A4W, A4H), "white"); d = ImageDraw.Draw(page)
    for i, (cx, cy) in enumerate([(0, 0), (1, 0), (0, 1), (1, 1)]):
        page.paste(card, (cx * W, cy * H))
    for x in (0, W, 2 * W): d.line([(x, 0), (x, A4H)], fill=(170, 170, 170), width=2)
    for y in (0, H, 2 * H): d.line([(0, y), (A4W, y)], fill=(170, 170, 170), width=2)
    page.save(os.path.join(OUT, "S2-SA-04_card_v2_A4_x4.pdf"), resolution=DPI)


if __name__ == "__main__":
    im, mod = card_v2()
    im.save(os.path.join(OUT, "S2-SA-04_card_v2.png"), dpi=(DPI, DPI))
    im.resize((1000, round(1000 * H / W))).save(os.path.join(OUT, "S2-SA-04_target.png"))
    print_pdf(im); a4_sheet(im)
    n = v1.qr_matrix(URL).shape[0]
    print(f"Task S2-SA-04 · card v2  URL={URL}  table={TABLE}  QR {n}x{n} ECC=H  module {mod / DPI * 25.4:.2f} mm")
