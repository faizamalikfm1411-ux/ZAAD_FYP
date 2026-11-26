"""Task S1-HM-04 — build Tailwind + CSS tokens from the Figma variable export.

Input : tokens.figma.json  (exported from Figma: Zaad_Design_File variables)
Output: out/tokens.css, out/tailwind.config.ts, out/tokens.json
Run   : python3 build_tokens.py
"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
T = json.load(open(os.path.join(HERE, "tokens.figma.json")))
C = T["collections"]
HEADER = "Task S1-HM-04 · Design tokens and safety colour test · generated from Figma (Zaad_Design_File) — do not edit by hand"


def css_name(path):            # "status/success/bg" -> "status-success-bg"
    return path.replace("/", "-")


def hexa(v):                   # #rrggbbaa -> rgba() ; #rrggbb stays
    if isinstance(v, str) and len(v) == 9:
        r, g, b, a = (int(v[i:i + 2], 16) for i in (1, 3, 5, 7))
        return f"rgba({r}, {g}, {b}, {a / 255:.2f})"
    return v


# ---------- tokens.css ----------
L = [f"/* {HEADER} */", ":root {"]
for k, v in C["Primitives"]["vars"].items():
    L.append(f"  --zd-{css_name(k)}: {hexa(v['Value']['value'])};")
for k, v in C["Color"]["vars"].items():
    L.append(f"  --zd-{css_name(k)}: var(--zd-{css_name(v['Light']['alias'])});")
for col in ("Spacing", "Radius"):
    for k, v in C[col]["vars"].items():
        val = v["Value"]["value"]
        L.append(f"  --zd-{css_name(k)}: {val}px;")
typ = C["Typography"]["vars"]
L.append(f"  --zd-font-family: '{typ['font/family']['Mobile']['value']}', system-ui, sans-serif;")
L.append("  --zd-font-family-ur: 'Noto Sans Arabic', 'Noto Nastaliq Urdu', system-ui, sans-serif;")
for k, v in typ.items():
    if k.startswith("font/"):
        continue
    L.append(f"  --zd-{css_name(k)}: {v['Mobile']['value']}px;")
lay = C["Layout"]["vars"]
for k, v in lay.items():
    if k.startswith("breakpoint") or k == "grid/columns":
        continue
    L.append(f"  --zd-{css_name(k)}: {v['Mobile']['value']}px;")
for e in T["effectStyles"]:
    L.append(f"  --zd-shadow-{css_name(e['name'])}: {e['css']};")
L.append("}")
L.append("\n/* Dark theme: <html data-theme=\"dark\"> */")
L.append('[data-theme="dark"] {')
for k, v in C["Color"]["vars"].items():
    if v["Dark"]["alias"] != v["Light"]["alias"]:
        L.append(f"  --zd-{css_name(k)}: var(--zd-{css_name(v['Dark']['alias'])});")
L.append("}")
L.append("\n/* Urdu / RTL: <html lang=\"ur\" dir=\"rtl\"> */")
L.append(':root[lang="ur"] { --zd-font-family: var(--zd-font-family-ur); }')
for mode, bp in (("Tablet", 768), ("Desktop", 1280)):
    L.append(f"\n/* {mode} (min-width: {bp}px) */")
    L.append(f"@media (min-width: {bp}px) {{\n  :root {{")
    for k, v in lay.items():
        if k.startswith("breakpoint") or k == "grid/columns":
            continue
        if v[mode]["value"] != v["Mobile"]["value"]:
            L.append(f"    --zd-{css_name(k)}: {v[mode]['value']}px;")
    if mode == "Desktop":
        for k, v in typ.items():
            if not k.startswith("font/") and v["Desktop"]["value"] != v["Mobile"]["value"]:
                L.append(f"    --zd-{css_name(k)}: {v['Desktop']['value']}px;")
    L.append("  }\n}")
open(os.path.join(OUT, "tokens.css"), "w").write("\n".join(L) + "\n")

# ---------- tailwind.config.ts ----------
def nest(d, path, val):
    parts = path.split("/")
    for p in parts[:-1]:
        d = d.setdefault(p, {})
    d[parts[-1]] = val

colors = {}
for k in C["Color"]["vars"]:
    nest(colors, k, f"var(--zd-{css_name(k)})")
colors["primitive"] = {}
for k in C["Primitives"]["vars"]:
    nest(colors["primitive"], k, f"var(--zd-{css_name(k)})")

spacing = {k.split("/")[1].replace("-", "."): f"var(--zd-{css_name(k)})" for k in C["Spacing"]["vars"] if k.startswith("space/")}
radius = {k.split("/")[1]: f"var(--zd-{css_name(k)})" for k in C["Radius"]["vars"] if k.startswith("radius/")}
radius["DEFAULT"] = "var(--zd-radius-sm)"
fontSize = {}
for ts in T["textStyles"]:
    n = ts["name"]
    w = {"Regular": "400", "SemiBold": "600", "Bold": "700"}[ts["weight"]]
    fontSize[n] = [f"var(--zd-{n}-size)", {"lineHeight": f"var(--zd-{n}-line-height)", "fontWeight": w}]
shadow = {e["name"].replace("/", "-"): f"var(--zd-shadow-{css_name(e['name'])})" for e in T["effectStyles"]}
screens = {"tablet": "768px", "desktop": "1280px"}

cfg = {
    "darkMode": ["selector", '[data-theme="dark"]'],
    "content": ["./index.html", "./src/**/*.{ts,tsx}"],
    "theme": {
        "screens": screens,
        "extend": {
            "colors": colors,
            "spacing": spacing,
            "borderRadius": radius,
            "fontSize": fontSize,
            "fontFamily": {"sans": ["var(--zd-font-family)"], "urdu": ["var(--zd-font-family-ur)"]},
            "boxShadow": shadow,
            "minHeight": {"touch": "var(--zd-size-touch-target)"},
            "minWidth": {"touch": "var(--zd-size-touch-target)"},
        },
    },
}
ts = f"""// {HEADER}
// Usage: import './tokens.css' once in main.tsx. Toggle dark mode with <html data-theme="dark">.
import type {{ Config }} from 'tailwindcss'

const config: Config = {json.dumps(cfg, indent=2, ensure_ascii=False)}

export default config
"""
open(os.path.join(OUT, "tailwind.config.ts"), "w").write(ts)

# ---------- flat tokens.json (for docs / other tools) ----------
flat = {"_task": HEADER, "color": {k: {"light": v["Light"]["value"], "dark": v["Dark"]["value"]} for k, v in C["Color"]["vars"].items()},
        "primitive": {k: v["Value"]["value"] for k, v in C["Primitives"]["vars"].items()}}
json.dump(flat, open(os.path.join(OUT, "tokens.json"), "w"), indent=2)

print(f"tokens.css: {len(L)} lines · colors: {len(C['Color']['vars'])} semantic + {len(C['Primitives']['vars'])} primitive · "
      f"spacing: {len(spacing)} · radius: {len(radius)} · text styles: {len(fontSize)} · shadows: {len(shadow)}")
