# Task S1-HM-04 · Design tokens and safety colour test

**Deliverable:** Tokens in Figma + Tailwind; 3 states pass colour-blind simulator
**Reviewer:** Sara Amin · **Depends on:** none · **Estimate:** 3 h
**Status:** Ready for review once the PR link is added (§5)

---

## 1. What's in this folder

| File | Purpose |
|---|---|
| `tailwind.config.ts` | Tailwind theme generated from the Figma variables (colours, spacing, radius, type, shadows, breakpoints) |
| `tokens.css` | CSS variables: Light (`:root`), Dark (`[data-theme="dark"]`), Urdu font (`[lang="ur"]`), Tablet/Desktop breakpoints |
| `tokens.json` | Flat token list (Light + Dark values), for docs and other tools |
| `tokens.figma.json` | Raw export of the Figma variables (source of truth) |
| `build_tokens.py` | Regenerates `tailwind.config.ts`, `tokens.css` and `tokens.json` from the Figma export |
| `colourblind_test.py` | The safety colour test |
| `colourblind_test_output.txt` | **Test output (evidence)** |
| `colourblind_results.json` | Test results, machine-readable |
| `colourblind_sheet_light.png`, `colourblind_sheet_dark.png` | **Screenshots (evidence)**: the 3 banners under 5 vision types |
| `figma_tokens_page.png` | **Screenshot (evidence)**: Figma page "S1-HM-04 · Design tokens" |

## 2. Tokens in Figma

The tokens live in the Figma file **Zaad_Design_File** as variables:

| Collection | Modes | Count |
|---|---|---|
| Primitives | — | 64 colour ramps |
| Color (semantic) | Light, Dark | 71 |
| Spacing | — | 20 |
| Radius | — | 11 (radius + border widths) |
| Typography | Mobile, Desktop | 34 |
| Layout | Mobile, Tablet, Desktop | 18 |

The file also has 15 text styles and 5 effect styles (shadows and focus ring). Evidence page: **"S1-HM-04 · Design tokens"**, the first page in the file.

## 3. Tokens in Tailwind

```ts
// main.tsx
import './styles/tokens.css'
```
```tsx
<div className="bg-status-success-bg border border-status-success-border text-status-success-text rounded-md p-3">
```
- Dark mode: `<html data-theme="dark">`. Every colour switches via CSS variables; no `dark:` prefixes are needed.
- Urdu: `<html lang="ur" dir="rtl">` switches the font to Noto Sans Arabic.
- Breakpoints: `tablet:` (768 px) and `desktop:` (1280 px). Spacing and type scale up automatically.
- **Never edit the generated files by hand.** Change the variable in Figma, re-export it, then run `python3 build_tokens.py`.

## 4. Safety colour test (SAFE / CAUTION / DANGER)

**Method:** each banner is rendered from the tokens in Light and Dark and simulated with:
- protanopia, deuteranopia and tritanopia (Machado et al. 2009, full severity);
- achromatopsia (no colour at all).

**Pass criteria (per state, per theme, per vision type):**
- status word ≥ 4.5:1;
- message text ≥ 4.5:1;
- icon ≥ 3:1 (WCAG 1.4.11);
- each state has a unique icon shape and a unique word (NFR-UI-02).

**First run: FAIL.** The test found three real problems:
- CAUTION label 3.89:1 and CAUTION icon 1.97:1 (Light);
- DANGER label 4.17:1 under deuteranopia (Light);
- DANGER icon 2.59:1 (Dark).

**Fixes applied in Figma, then re-exported:**
- New primitives `amber/800 #8a5100` and `crimson/800 #a91f1f`.
- `status/warning/text` (Light) now uses `amber/800`; `status/error/text` (Light) now uses `crimson/800`.
- New tokens `status/*/icon`, matching the text colour. The Allergen Banner icons now use them.

**Second run: PASS.** 30/30 contrast checks pass in both themes. The lowest value is 4.72:1 (DANGER, Dark, protanopia).

**Note on colour separation:** under deuteranopia and achromatopsia, some pairs of states look similar in colour (ΔE2000 < 10). This is expected for red/green/amber, and it is exactly why each state also carries its own icon (shield, triangle, octagon) and word. The test confirms that all three stay readable and distinct without colour.

## 5. Before "Submitted for Review"

- [ ] Commit this folder to the repo. Suggested paths: `src/styles/tokens.css`, `tailwind.config.ts`, `tools/tokens/*`, `docs/S1-HM-04/*`.
- [ ] Open a PR and paste its link here: `PR: ______`
- [ ] Optional: run `npx tailwindcss -i src/styles/tokens.css` in the app repo to confirm the config compiles (it wasn't compiled here, because there was no network for npm).
