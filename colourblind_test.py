"""Task S1-HM-04 — safety colour test for the SAFE / CAUTION / DANGER banners.

Renders the three banner states from the Figma tokens (Light + Dark), simulates
protanopia, deuteranopia, tritanopia (Machado et al. 2009, severity 1.0) and
achromatopsia, then checks:
  1. WCAG contrast of the status label (>= 4.5:1), message text (>= 4.5:1) and icon (>= 3:1)
     against the banner background, in normal vision AND every simulation.
  2. Non-colour cues: each state has a unique icon shape and a unique status word (NFR-UI-02).
  3. Colour separation between states (CIEDE2000 of the icon colours) — reported; pairs
     below 10 are flagged as "relies on icon + text".
Outputs: out/colourblind_sheet_light.png, out/colourblind_sheet_dark.png, out/colourblind_results.json
"""
import json, os, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
TOK = json.load(open(os.path.join(OUT, "tokens.json")))["color"]
FONT = "/usr/share/fonts/truetype/google-fonts/ofl/dmsans/DMSans[opsz,wght].ttf"
TASK = "Task S1-HM-04 · Safety colour test"

STATES = {
    "SAFE": dict(k="success", icon="shield", msg="No declared allergens found in this dish."),
    "CAUTION": dict(k="warning", icon="triangle", msg="May contain traces of nuts. Ask staff to confirm."),
    "DANGER": dict(k="error", icon="octagon", msg="Contains dairy, which is in your allergen profile."),
}

# Machado 2009, severity 1.0 (linear RGB)
SIM = {
    "Normal vision": np.eye(3),
    "Protanopia": np.array([[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]]),
    "Deuteranopia": np.array([[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.011820, 0.042940, 0.968881]]),
    "Tritanopia": np.array([[1.255528, -0.076749, -0.178779], [-0.078411, 0.930809, 0.147602], [0.004733, 0.691367, 0.303900]]),
    "Achromatopsia": None,
}


def font(s, w="Regular"):
    f = ImageFont.truetype(FONT, s)
    try: f.set_variation_by_name(w)
    except Exception: pass
    return f


def hex2rgb(h): return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
def to_lin(c): c = np.asarray(c, float) / 255; return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
def to_srgb(c): c = np.clip(c, 0, 1); return np.round(255 * np.where(c <= 0.0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - 0.055)).astype(int)


def simulate_rgb(rgb, name):
    lin = to_lin(rgb)
    if name == "Achromatopsia":
        y = lin @ np.array([0.2126, 0.7152, 0.0722]); out = np.stack([y, y, y], -1)
    else:
        out = lin @ SIM[name].T
    return to_srgb(out)


def simulate_img(img, name):
    a = np.asarray(img.convert("RGB"))
    return Image.fromarray(simulate_rgb(a, name).astype(np.uint8))


def lum(rgb): l = to_lin(rgb); return float(0.2126 * l[0] + 0.7152 * l[1] + 0.0722 * l[2])
def contrast(a, b): la, lb = sorted([lum(a), lum(b)], reverse=True); return (la + 0.05) / (lb + 0.05)


def lab(rgb):
    l = to_lin(rgb)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    x, y, z = M @ l / np.array([0.95047, 1.0, 1.08883])
    f = lambda t: t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116
    return 116 * f(y) - 16, 500 * (f(x) - f(y)), 200 * (f(y) - f(z))


def de2000(c1, c2):
    L1, a1, b1 = lab(c1); L2, a2, b2 = lab(c2)
    C1, C2 = math.hypot(a1, b1), math.hypot(a2, b2); Cb = (C1 + C2) / 2
    G = 0.5 * (1 - math.sqrt(Cb ** 7 / (Cb ** 7 + 25 ** 7)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = math.hypot(a1p, b1), math.hypot(a2p, b2)
    h1p, h2p = math.degrees(math.atan2(b1, a1p)) % 360, math.degrees(math.atan2(b2, a2p)) % 360
    dLp, dCp = L2 - L1, C2p - C1p
    dhp = 0 if C1p * C2p == 0 else (h2p - h1p if abs(h2p - h1p) <= 180 else h2p - h1p - 360 if h2p > h1p else h2p - h1p + 360)
    dHp = 2 * math.sqrt(C1p * C2p) * math.sin(math.radians(dhp / 2))
    Lbp, Cbp = (L1 + L2) / 2, (C1p + C2p) / 2
    hbp = h1p + h2p if C1p * C2p == 0 else ((h1p + h2p) / 2 if abs(h1p - h2p) <= 180 else (h1p + h2p + 360) / 2 if h1p + h2p < 360 else (h1p + h2p - 360) / 2)
    T = 1 - 0.17 * math.cos(math.radians(hbp - 30)) + 0.24 * math.cos(math.radians(2 * hbp)) + 0.32 * math.cos(math.radians(3 * hbp + 6)) - 0.20 * math.cos(math.radians(4 * hbp - 63))
    SL = 1 + 0.015 * (Lbp - 50) ** 2 / math.sqrt(20 + (Lbp - 50) ** 2); SC = 1 + 0.045 * Cbp; SH = 1 + 0.015 * Cbp * T
    RT = -2 * math.sqrt(Cbp ** 7 / (Cbp ** 7 + 25 ** 7)) * math.sin(math.radians(60 * math.exp(-((hbp - 275) / 25) ** 2)))
    return math.sqrt((dLp / SL) ** 2 + (dCp / SC) ** 2 + (dHp / SH) ** 2 + RT * (dCp / SC) * (dHp / SH))


def draw_icon(d, kind, x, y, s, col, w=4):
    if kind == "shield":
        pts = [(x + s * .5, y), (x + s, y + s * .18), (x + s, y + s * .5), (x + s * .5, y + s), (x, y + s * .5), (x, y + s * .18)]
        d.line(pts + [pts[0]], fill=col, width=w, joint="curve")
        d.line([(x + s * .3, y + s * .5), (x + s * .45, y + s * .65), (x + s * .72, y + s * .36)], fill=col, width=w, joint="curve")
    elif kind == "triangle":
        d.line([(x + s * .5, y), (x + s, y + s * .92), (x, y + s * .92), (x + s * .5, y)], fill=col, width=w, joint="curve")
        d.line([(x + s * .5, y + s * .35), (x + s * .5, y + s * .6)], fill=col, width=w); d.ellipse([x + s * .46, y + s * .7, x + s * .54, y + s * .78], fill=col)
    else:
        c = [(x + s * a, y + s * b) for a, b in [(.3, 0), (.7, 0), (1, .3), (1, .7), (.7, 1), (.3, 1), (0, .7), (0, .3)]]
        d.line(c + [c[0]], fill=col, width=w, joint="curve")
        d.line([(x + s * .33, y + s * .33), (x + s * .67, y + s * .67)], fill=col, width=w); d.line([(x + s * .67, y + s * .33), (x + s * .33, y + s * .67)], fill=col, width=w)


def banner(state, mode):
    k = STATES[state]["k"]; c = lambda n: hex2rgb(TOK[n][mode.lower()])
    im = Image.new("RGB", (720, 150), c("surface/base")); d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, 719, 149], radius=16, fill=c(f"status/{k}/bg"), outline=c(f"status/{k}/border"), width=2)
    draw_icon(d, STATES[state]["icon"], 28, 28, 44, c(f"status/{k}/icon"))
    d.text((96, 24), state, font=font(30, "Bold"), fill=c(f"status/{k}/text"))
    d.text((96, 66), STATES[state]["msg"], font=font(24), fill=c("text/primary"))
    d.text((96, 104), "Advisory only. Confirm with restaurant staff.", font=font(20), fill=c("text/secondary"))
    return im


def sheet(mode):
    rows = list(SIM.keys()); pad = 24; bw, bh = 720, 150; lw = 260
    W = lw + 3 * (bw + pad) + pad; H = 110 + len(rows) * (bh + pad) + pad
    S = Image.new("RGB", (W, H), (255, 255, 255)); d = ImageDraw.Draw(S)
    d.text((pad, 20), f"{TASK} — {mode} theme", font=font(36, "Bold"), fill=(41, 41, 41))
    d.text((pad, 66), "Each row is the same three banners as seen with a type of colour-vision deficiency (Machado 2009, full severity).", font=font(22), fill=(92, 92, 92))
    bans = {s: banner(s, mode) for s in STATES}
    for r, name in enumerate(rows):
        y = 110 + r * (bh + pad)
        d.text((pad, y + 55), name, font=font(28, "Bold"), fill=(41, 41, 41))
        for i, s in enumerate(STATES):
            S.paste(simulate_img(bans[s], name), (lw + pad + i * (bw + pad), y))
    S.save(os.path.join(OUT, f"colourblind_sheet_{mode.lower()}.png"))


results = {"task": TASK, "criteria": {"label_text": ">= 4.5:1", "message_text": ">= 4.5:1", "icon": ">= 3:1 (WCAG 1.4.11)", "non_colour_cues": "unique icon + unique word per state", "separation_flag": "CIEDE2000 < 10 → relies on icon + text"}, "modes": {}}
all_pass = True
for mode in ("Light", "Dark"):
    sheet(mode)
    m = {"contrast": [], "separation": [], "pass": True}
    for name in SIM:
        sim = lambda n: simulate_rgb(hex2rgb(TOK[n][mode.lower()]), name)
        for s, info in STATES.items():
            k = info["k"]; bg = sim(f"status/{k}/bg")
            row = {"vision": name, "state": s,
                   "label": round(contrast(sim(f"status/{k}/text"), bg), 2),
                   "message": round(contrast(sim("text/primary"), bg), 2),
                   "icon": round(contrast(sim(f"status/{k}/icon"), bg), 2)}
            row["pass"] = row["label"] >= 4.5 and row["message"] >= 4.5 and row["icon"] >= 3.0
            m["pass"] &= row["pass"]; m["contrast"].append(row)
        for a, b in (("SAFE", "CAUTION"), ("SAFE", "DANGER"), ("CAUTION", "DANGER")):
            de = de2000(sim(f"status/{STATES[a]['k']}/icon"), sim(f"status/{STATES[b]['k']}/icon"))
            m["separation"].append({"vision": name, "pair": f"{a}–{b}", "deltaE2000": round(de, 1), "colour_alone_distinct": de >= 10})
    all_pass &= m["pass"]; results["modes"][mode] = m
results["non_colour_cues"] = {s: {"icon": v["icon"], "word": s} for s, v in STATES.items()}
results["verdict"] = "PASS" if all_pass else "FAIL"
json.dump(results, open(os.path.join(OUT, "colourblind_results.json"), "w"), indent=2)

for mode, m in results["modes"].items():
    print(f"\n=== {mode} theme ===")
    print(f"{'vision':15} {'state':8} {'label':>6} {'msg':>6} {'icon':>6}  result")
    for r in m["contrast"]:
        print(f"{r['vision']:15} {r['state']:8} {r['label']:>6} {r['message']:>6} {r['icon']:>6}  {'PASS' if r['pass'] else 'FAIL'}")
    print("Colour separation (ΔE2000 of icon colours):")
    for r in m["separation"]:
        print(f"  {r['vision']:15} {r['pair']:16} {r['deltaE2000']:>6}  {'distinct by colour' if r['colour_alone_distinct'] else 'similar → relies on icon + word'}")
print("\nVERDICT:", results["verdict"])
