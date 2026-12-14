"""Task S3-HM-18 · Colour-blind check of the ARIA, voice and permission screens.
Same method as S1-HM-04: Machado et al. 2009 (full severity) + achromatopsia, WCAG contrast.
Reuses the simulation functions from tools/S1-HM-04 colourblind_test.py."""
import sys, importlib.util
spec = importlib.util.spec_from_file_location("cb", "/home/claude/hm04/colourblind_test.py")
src = open("/home/claude/hm04/colourblind_test.py").read().split("\ndef font(")[0]   # constants only
ns = {"__file__": "/home/claude/hm04/colourblind_test.py"}
exec(compile(open("/home/claude/hm04/colourblind_test.py").read().split("\ndef draw_icon(")[0], "cb", "exec"), ns)
hex2rgb, sim, contrast = ns["hex2rgb"], ns["simulate_rgb"], ns["contrast"]
VIS = ["Normal vision", "Protanopia", "Deuteranopia", "Tritanopia", "Achromatopsia"]

# (element, screens, foreground, background, minimum ratio)
PAIRS = [
 ("SAFE badge label", "18", "#166b2e", "#e8f5ec", 4.5),
 ("SAFE badge dot (non-text)", "18", "#1e8e3e", "#e8f5ec", 3.0),
 ("Body text on screen", "all", "#292929", "#ffffff", 4.5),
 ("Secondary text (kcal, reason, disclaimer)", "all", "#5c5c5c", "#ffffff", 4.5),
 ("ARIA bubble text", "16-19, 23", "#292929", "#f7f7f7", 4.5),
 ("ARIA bubble secondary text (timeout)", "19", "#5c5c5c", "#f7f7f7", 4.5),
 ("User bubble text", "17-19, 23", "#292929", "#ffb81c", 4.5),
 ("'ARIA is thinking…' note", "17", "#5c5c5c", "#ffffff", 4.5),
 ("Typing dots (non-text)", "17", "#767676", "#f7f7f7", 3.0),
 ("Primary button label (Done / Try again)", "20, 22, 23", "#292929", "#ffb81c", 4.5),
 ("Secondary button label (Cancel / Type instead / View dish)", "18-23", "#292929", "#ffffff", 4.5),
 ("Secondary button border (non-text) · new token border/control", "18-23", "#8a8a8a", "#ffffff", 3.0),
 ("Warning icon in 'not understood' (non-text)", "22", "#8a5100", "#fff4e0", 3.0),
 ("Lock icon in mic sheet (non-text)", "23", "#454545", "#f0f0f0", 3.0),
 ("Camera blocked title", "24", "#ffffff", "#292929", 4.5),
 ("Camera blocked body (80% opacity)", "24", "#cccccc", "#292929", 4.5),
 ("Context strip text", "all ARIA", "#292929", "#fff4d6", 4.5),
]

rows, fails = [], 0
for name, scr, fg, bg, need in PAIRS:
    vals = []
    for v in VIS:
        a, b = hex2rgb(fg), hex2rgb(bg)
        if v != "Normal vision": a, b = sim(a, v), sim(b, v)
        vals.append(contrast(a, b))
    ok = min(vals) >= need; fails += not ok
    rows.append((name, scr, need, vals, ok))

print("Task S3-HM-18 · Colour-blind check (Light, English + Urdu use the same colours)\n")
print(f"{'Element':58}{'need':>6}" + "".join(f"{v[:6]:>9}" for v in VIS) + "  result")
for name, scr, need, vals, ok in rows:
    print(f"{name[:57]:58}{need:6.1f}" + "".join(f"{x:9.2f}" for x in vals) + ("  PASS" if ok else "  FAIL"))
print(f"\n{len(rows)-fails}/{len(rows)} pass. Lowest ratio: {min(min(r[3]) for r in rows):.2f}")
# meaning never by colour alone
print("\nMeaning without colour:")
print(" - SAFE badge always shows the word 'SAFE' / 'محفوظ' next to the dot.")
print(" - Not understood: warning triangle icon + heading text.")
print(" - Mic / camera blocked: lock / camera icon + heading 'is blocked'.")
print(" - Timeout: clock icon + heading 'ARIA is taking too long'.")
sys.exit(1 if fails else 0)
