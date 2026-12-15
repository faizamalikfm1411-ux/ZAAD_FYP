# ZAAD Urdu Content and Translation Tracker (`S3-FM-18`, `FR-MENU-20`)

**Owner:** Faiza Malik (`S3-FM-18`, Merged Plan §3: *"Faiza owns Urdu content and translation tracking for the 20 dishes"*)  
**Last updated:** 2026-12-15  
**Release rule (`FR-MENU-20`):** Every dish record must store `name.ur`, `description.ur`, and `ingredients_ur` (1-to-1 with `ingredients`), and **no dish may transition to `lifecycle_state: "live"` until a native Urdu reviewer and second team member verify both English and Urdu versions.**

> **Status summary (2026-12-15):** `8 / 20` real dish slots have **draft, not verified** Urdu text across branches (`3` by Faiza in `backend/seed/dishes.draft.json`, `5` by Khansa on `origin/feat/aria-proactive:backend/data/dishes_k1_k5.json`); `12 / 20` real dish slots have **no production dish record yet**; **`0 / 20` are native-speaker verified or live**. Synthetic test dishes in `backend/seed/dishes.test.json` and `backend/seed/dishes.staging-test.json` are **synthetic test data** (not real menu dishes), and any Urdu text in them is **draft, not verified**.

---

## 1. Twenty-Dish Urdu Translation Matrix (Real Menu Slots)

Slot list follows the draft split in `docs/phase0/dish-list-draft.md` (names remain `DRAFT` until team confirmation at Phase 0 gate).

| # | Slot | Draft Dish (EN) | Category | Dish Type | Dish Owner | Source Branch / File | `name.ur` | `description.ur` | `ingredients_ur` (1:1) | Guardian UR Check | Native Urdu Verification | Ready for Live? |
|---:|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | F1 | Chicken Biryani | Pakistani Food | Real dish (draft) | Faiza | local draft `data/s2-fm-11-draft-dishes` (pending USDA verification) | Draft (`چکن بریانی`) | draft, not verified | draft, not verified (`15/15`) | Tested (`dairy` match) | draft, not verified | No (`draft`) |
| 2 | F2 | Chicken Karahi | Pakistani Food | Real dish (draft) | Faiza | local draft `data/s2-fm-11-draft-dishes` (pending USDA verification) | Draft (`چکن کڑاہی`) | draft, not verified | draft, not verified (`11/11`) | Tested (`mustard` match) | draft, not verified | No (`draft`) |
| 3 | F3 | Seekh Kebab | Pakistani Food | Real dish (draft) | Faiza | local draft `data/s2-fm-11-draft-dishes` (pending USDA verification) | Draft (`سیخ کباب`) | draft, not verified | draft, not verified (`12/12`) | Tested (`SAFE`/trace) | draft, not verified | No (`draft`) |
| 4 | F4 | Daal Chawal | Pakistani Food | Real dish (not created) | Faiza | *Not created yet* | Missing | Missing | Missing | Pending | draft, not verified (missing) | No |
| 5 | F5 | Nihari | Pakistani Food | Real dish (not created) | Faiza | *Not created yet* | Missing | Missing | Missing | Pending | draft, not verified (missing) | No |
| 6 | H1 | Chicken Burger | Fast Food | Real dish (not created; `dishes.test.json` has synthetic test dish) | Hamna | *Not created yet* (`dishes.test.json` is synthetic test-only with `"ur": ""`) | Missing | Missing | Missing | Pending | draft, not verified (missing) | No |
| 7 | H2 | Zinger Wrap | Fast Food | Real dish (not created) | Hamna | *Not created yet* | Missing | Missing | Missing | Pending | draft, not verified (missing) | No |
| 8 | H3 | French Fries | Fast Food | Real dish (not created) | Hamna | *Not created yet* | Missing | Missing | Missing | Pending | draft, not verified (missing) | No |
| 9 | H4 | Chicken Pizza Slice | Fast Food | Real dish (not created) | Hamna | *Not created yet* | Missing | Missing | Missing | Pending | draft, not verified (missing) | No |
| 10 | H5 | Club Sandwich | Fast Food | Real dish (not created) | Hamna | *Not created yet* | Missing | Missing | Missing | Pending | draft, not verified (missing) | No |
| 11 | S1 | Gulab Jamun | Desserts | Real dish (not created; `dishes.test.json` has synthetic test dish) | Sara | *Not created yet* (`dishes.test.json` is synthetic test-only with `"ur": ""`) | Missing | Missing | Missing | Pending | draft, not verified (missing) | No |
| 12 | S2 | Kheer | Desserts | Real dish (not created) | Sara | *Not created yet* | Missing | Missing | Missing | Pending | draft, not verified (missing) | No |
| 13 | S3 | Halwa Puri | Pakistani Food | Real dish (not created) | Sara | *Not created yet* | Missing | Missing | Missing | Pending | draft, not verified (missing) | No |
| 14 | S4 | Chicken Shawarma | Fast Food | Real dish (not created) | Sara | *Not created yet* | Missing | Missing | Missing | Pending | draft, not verified (missing) | No |
| 15 | S5 | Fruit Chaat | Desserts | Real dish (not created) | Sara | *Not created yet* | Missing | Missing | Missing | Pending | draft, not verified (missing) | No |
| 16 | K1 | Ras Malai | Desserts | Real dish (draft) | Khansa | `origin/feat/aria-proactive:backend/data/dishes_k1_k5.json` | Draft (`رس ملائی`) | draft, not verified | draft, not verified (check schema `ingredients_ur` vs `ingredients`) | Guardian-tested (`S3-KF-16`) | draft, not verified | No (`draft`) |
| 17 | K2 | Chicken Tikka | Pakistani Food | Real dish (draft) | Khansa | `origin/feat/aria-proactive:backend/data/dishes_k1_k5.json` | Draft (`چکن تکہ`) | draft, not verified | draft, not verified (check schema `ingredients_ur` vs `ingredients`) | Guardian-tested (`S3-KF-16`) | draft, not verified | No (`draft`) |
| 18 | K3 | Fish Fry | Pakistani Food | Real dish (draft) | Khansa | `origin/feat/aria-proactive:backend/data/dishes_k1_k5.json` | Draft (`فش فرائی`) | draft, not verified | draft, not verified (check schema `ingredients_ur` vs `ingredients`) | Guardian-tested (`S3-KF-16`) | draft, not verified | No (`draft`) |
| 19 | K4 | Prawn Masala | Pakistani Food | Real dish (draft) | Khansa | `origin/feat/aria-proactive:backend/data/dishes_k1_k5.json` | Draft (`جھینگا مصالحہ`) | draft, not verified | draft, not verified (check schema `ingredients_ur` vs `ingredients`) | Guardian-tested (`S3-KF-16`) | draft, not verified | No (`draft`) |
| 20 | K5 | Chocolate Brownie | Desserts | Real dish (draft) | Khansa | `origin/feat/aria-proactive:backend/data/dishes_k1_k5.json` | Draft (`چاکلیٹ براؤنی`) | draft, not verified | draft, not verified (check schema `ingredients_ur` vs `ingredients`) | Guardian-tested (`S3-KF-16`) | draft, not verified | No (`draft`) |

### 1a. Synthetic Test Dish Fixtures (Not Real Menu Dishes)

| Dish ID(s) | Dish Type | Source File | Urdu Status | Native Urdu Verification | Ready for Production Menu? |
|---|---|---|---|---|---|
| `test-chicken-biryani`, `test-chicken-burger`, `test-gulab-jamun` | Synthetic test dishes | `backend/seed/dishes.test.json` | Empty (`"ur": ""`, `"ingredients_ur": []`) | draft, not verified | No (test fixture only) |
| `test-slice-rice-bowl`, `test-slice-yogurt-curry`, `test-slice-sesame-wrap`, `test-slice-crispy-fries`, `test-slice-stale-salad` | Synthetic staging test dishes | `backend/seed/dishes.staging-test.json` | Draft Urdu strings for staging tests | draft, not verified | No (synthetic staging fixture only) |

---

## 2. Shared Non-Dish Urdu Safety & UI Copy Tracker

| Artifact | Location / Branch | Current State | Native Urdu Sign-Off |
|---|---|---|---|
| Shared allergen rules (`nameUr`, `namesUr`) | `shared/rules/safety-rules.json` (`v0.4.0`: `57` names / `10` allergens on `main` and PR #54; `v0.5.0` on `origin/feat/aria-proactive`) | draft, not verified (schema-checked for Arabic script) | **draft, not verified** (`assumptions-register.md` #1, #47) |
| Safety banner copy & disclaimer (`FR-ALG-09`) | `origin/docs/s2-kf-11-safety-copy:docs/safety-copy.md` | draft, not verified | **draft, not verified** (pending native review + UI wiring) |
| Urdu voice test phrases (`P01`–`P12`) | `origin/docs/s2-registers-and-urdu-voice:docs/urdu-voice/phrases.md` | draft, not verified (`12` phrases) | **draft, not verified** (`assumptions-register.md` #43) |
| Frontend UI dictionary | `origin/s2-hm-14-safety-banners:frontend/src/data/ur.json` | draft, not verified (partial prototype strings) | **draft, not verified** (missing Auth, Calorie, ARIA, `UNAVAILABLE`, disclaimer keys) |
| ARIA & recommendation templates | `origin/feat/aria-proactive:backend/app/aria/templates.py`, `recommend/ranking.py` | draft, not verified | **draft, not verified** |
| Dish-level rule fallback messages | `feat/s4-fm-30-rule-fallback-engine:backend/app/fallback/engine.py` | draft, not verified | **draft, not verified** |

---

## 3. Native Reviewer Sign-Off Procedure

Before promoting any dish to `live` (checked automatically by `backend/scripts/check_menu_gate.py` in `S3-FM-19`):
1. Confirm `name.ur`, `description.ur`, and every item in `ingredients_ur` use natural Pakistani Urdu and match English ingredients 1-to-1.
2. Confirm allergen terms in `ingredients_ur` trigger the identical `DANGER`/`SAFE` Guardian verdict as English `ingredients` (`FR-ALG-11`).
3. Record reviewer name, date, and sign-off status in Section 1 above.
