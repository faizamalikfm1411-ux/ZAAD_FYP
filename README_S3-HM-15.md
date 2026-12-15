# Task S3-HM-15 · Figma: dish views, nutrition sheet, data-unavailable, confirm/undo, summary

**Assignee:** Sara Amin · **Reviewer:** Hamna Mushtaq · **Sprint:** 3 · **Depends on:** S2-HM-11
**Deliverable:** Frames for the dish and intake screens, English and Urdu. This covers report Figure 6.5 (a), (b) and (c), which were "proposed, not yet in Figma".

**Figma:** Zaad_Design_File → page **"S3-HM-15 · Dish views, nutrition, confirm/undo, summary"**. The page has two sections, **Light · English** and **Urdu · RTL**, with 7 screens each (14 frames).

## Screens

| # | Frame | Figure 6.5 | What it shows |
|---|---|---|---|
| 25 | Dish · data unavailable | (a) | Neutral "Allergen data unavailable" card (never shown as SAFE); 3D and "I ate this" locked; photo only; **Ask staff** / Find another dish |
| 26 | Dish · CAUTION · acknowledge | (a) | CAUTION banner + **I understand** button; 3D and "I ate this" stay disabled until it is tapped (NFR-UI-09) |
| 27 | Dish · nutrition sheet | (b) | Bottom sheet: full nutrition table, % of daily goal, ingredient chips with the risky one **highlighted** (shared-fryer traces), disclaimer |
| 28 | AR view · visible controls | (b) | Mode 1 / Mode 2 switch, "Allergen check: SAFE" pill, **visible touch buttons** (Nutrition, Ingredients, Ask ARIA; 44 px tall), gesture hint |
| 29 | I ate this · added + undo | (c) | Snackbar "Added Green Salad Bowl · 1,560 kcal left" with a 44 px **Undo**; the "I ate this" button shows Added ✓ |
| 30 | I ate this · over budget | (c) | OVER_BUDGET sheet: before/after numbers, "50 kcal over your goal" warning, Add anyway / Pick something lighter |
| 31 | Today · intake summary | (c) | Budget card (1,270 / 2,400 kcal), confirmed-today log, **Undo** on the latest entry; "viewing never changes intake; double tap counts once" |

## Rules followed

- **No absolute safety claims.** The status comes from the allergen check ("Allergen check: SAFE"), and every safety screen keeps the disclaimer. Missing or stale data shows *unavailable*, never SAFE (NFR-SAFE-01).
- **CAUTION needs acknowledgement** before AR or intake (NFR-UI-09).
- **PR #33 colour rule:** in the dish safety area, buttons are neutral dark and prices are not red. Red is kept for DANGER only.
- **Touch targets** (buttons, Undo, AR controls) are at least 44 px.
- **Text** is 12 px minimum.
- **Urdu:** Noto Sans Arabic, mirrored layout, back arrows pointing right.

## Evidence for the PR

Export the two sections (**Light · English**, **Urdu · RTL**) as PNG from Figma and attach them with this README and the Figma link.

## Implementation Status (Updated 13 Dec 2026)

Implemented on branch `feat/halfway-canonical-ar-integration` (built on `main` PR #83 Figma PWA):

| # | Frame | Implementation File(s) | Status & Verification |
|---|---|---|---|
| 25 | Dish · data unavailable | `frontend/src/features/dish-ar/DishDetailScreen.tsx`, `ArViewScreen.tsx` | **Implemented & verified:** `UNAVAILABLE` never renders as `SAFE`; locks AR view and `"I ate this"`, shows neutral advisory and **Find another dish**. Verified on `beef-nihari`. |
| 26 | Dish · CAUTION · acknowledge | `frontend/src/features/dish-ar/DishDetailScreen.tsx`, `ArViewScreen.tsx` | **Implemented & verified:** `CAUTION` banner requires tapping **I understand** before **View in AR** and **I ate this** enable (NFR-UI-09); direct AR URL visits also enforce acknowledgement. Verified on `chicken-biryani`. |
| 27 | Dish · nutrition sheet | `DishDetailScreen.tsx`, `ArViewScreen.tsx` (Ingredients sheet) | **Implemented & verified:** Per-serving nutrition grid, % of daily goal, budget bar, and ingredient chips with risky trace phrases highlighted (`is-risky`) plus allergen disclaimer. |
| 28 | AR view · visible controls | `ArViewScreen.tsx`, `MarkerArViewer.tsx`, `markerWatch.ts` | **Implemented & verified (desktop) / pending physical phone camera check:** Visible 44 px **Mode 1 (3D View) / Mode 2 (Marker AR)** segmented switch, `"Allergen check: SAFE/CAUTION"` pill, visible 44 px **Nutrition**, **Ingredients**, **Ask ARIA**, and **I ate this** controls, plus mode-specific gesture hints. Mode 2 anchors `.glb` upright on the flat table card via MindAR.js + A-Frame (`rotation="90 0 0"`, `zaad-table-dish` auto-fit, three-point lighting) and falls back cleanly to Mode 1 on denial/error/timeout. |
| 29 | I ate this · added + undo | `frontend/src/features/dish-ar/IntakeSheet.tsx`, `AppState.tsx` | **Implemented & verified:** Confirm sheet creates an idempotent entry (`crypto.randomUUID()`), calls `POST /intake/confirm` when live, and shows an **Undo** toast (`POST /intake/undo`). |
| 30 | I ate this · over budget | `IntakeSheet.tsx`, `DishDetailScreen.tsx` | **Implemented:** Shows before/after/left numbers, highlights over-goal calories, and preserves user choice. |
| 31 | Today · intake summary | `frontend/src/features/profile/ProfileScreen.tsx`, `AppState.tsx` | **Implemented:** Displays daily budget progress and confirmed entries; viewing dishes never mutates intake. |

