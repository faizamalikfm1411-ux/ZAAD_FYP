# ZAAD Urdu Content and Translation Tracker (`S3-FM-18`, `FR-MENU-20`)

**Owner:** Faiza Malik (`S3-FM-18`, Merged Plan §3: *"Faiza owns Urdu content and translation tracking for the 20 dishes"*)  
**Last updated:** 2026-12-08  
**Release rule (`FR-MENU-20`):** Every dish record must store `name.ur`, `description.ur`, and `ingredients_ur` (1-to-1 with `ingredients`), and **no dish may transition to `lifecycle_state: "live"` until a native Urdu reviewer and second team member verify both English and Urdu versions.**

> **Status summary (2026-12-08):** `8 / 20` dish slots have **draft** Urdu text across branches (`3` by Faiza in `backend/seed/dishes.draft.json`, `5` by Khansa on `origin/feat/aria-proactive:backend/data/dishes_k1_k5.json`); `12 / 20` dish slots have **no production dish record yet**; **`0 / 20` are native-speaker verified or live**.

---

## 1. Twenty-Dish Urdu Translation Matrix

Slot list follows the draft split in `docs/phase0/dish-list-draft.md` (names remain `DRAFT` until team confirmation at Phase 0 gate).

| # | Slot | Draft Dish (EN) | Category | Dish Owner | Source Branch / File | `name.ur` | `description.ur` | `ingredients_ur` (1:1) | Guardian UR Check | Native Urdu Verification | Ready for Live? |
|---:|---|---|---|---|---|---|---|---|---|---|---|
| 1 | F1 | Chicken Biryani | Pakistani Food | Faiza | `local draft `data/s2-fm-11-draft-dishes` (pending USDA verification)` | Draft (`چکن بریانی`) | Draft | Draft (`15/15`) | Tested (`dairy` match) | Pending reviewer | No (`draft`) |
| 2 | F2 | Chicken Karahi | Pakistani Food | Faiza | `local draft `data/s2-fm-11-draft-dishes` (pending USDA verification)` | Draft (`چکن کڑاہی`) | Draft | Draft (`11/11`) | Tested (`mustard` match) | Pending reviewer | No (`draft`) |
| 3 | F3 | Seekh Kebab | Pakistani Food | Faiza | `local draft `data/s2-fm-11-draft-dishes` (pending USDA verification)` | Draft (`سیخ کباب`) | Draft | Draft (`12/12`) | Tested (`SAFE`/trace) | Pending reviewer | No (`draft`) |
| 4 | F4 | Daal Chawal | Pakistani Food | Faiza | *Not created yet* | Missing | Missing | Missing | Pending | Pending | No |
| 5 | F5 | Nihari | Pakistani Food | Faiza | *Not created yet* | Missing | Missing | Missing | Pending | Pending | No |
| 6 | H1 | Chicken Burger | Fast Food | Hamna | *Not created yet* (`dishes.test.json` is test-only with `"ur": ""`) | Missing | Missing | Missing | Pending | Pending | No |
| 7 | H2 | Zinger Wrap | Fast Food | Hamna | *Not created yet* | Missing | Missing | Missing | Pending | Pending | No |
| 8 | H3 | French Fries | Fast Food | Hamna | *Not created yet* | Missing | Missing | Missing | Pending | Pending | No |
| 9 | H4 | Chicken Pizza Slice | Fast Food | Hamna | *Not created yet* | Missing | Missing | Missing | Pending | Pending | No |
| 10 | H5 | Club Sandwich | Fast Food | Hamna | *Not created yet* | Missing | Missing | Missing | Pending | Pending | No |
| 11 | S1 | Gulab Jamun | Desserts | Sara | *Not created yet* (`dishes.test.json` is test-only with `"ur": ""`) | Missing | Missing | Missing | Pending | Pending | No |
| 12 | S2 | Kheer | Desserts | Sara | *Not created yet* | Missing | Missing | Missing | Pending | Pending | No |
| 13 | S3 | Halwa Puri | Pakistani Food | Sara | *Not created yet* | Missing | Missing | Missing | Pending | Pending | No |
| 14 | S4 | Chicken Shawarma | Fast Food | Sara | *Not created yet* | Missing | Missing | Missing | Pending | Pending | No |
| 15 | S5 | Fruit Chaat | Desserts | Sara | *Not created yet* | Missing | Missing | Missing | Pending | Pending | No |
| 16 | K1 | Ras Malai | Desserts | Khansa | `origin/feat/aria-proactive:backend/data/dishes_k1_k5.json` | Draft (`رس ملائی`) | Draft | Check schema (`ingredients_ur` TBD vs `ingredients`) | Guardian-tested (`S3-KF-16`) | Pending reviewer | No (`draft`) |
| 17 | K2 | Chicken Tikka | Pakistani Food | Khansa | `origin/feat/aria-proactive:backend/data/dishes_k1_k5.json` | Draft (`چکن تکہ`) | Draft | Check schema (`ingredients_ur` TBD vs `ingredients`) | Guardian-tested (`S3-KF-16`) | Pending reviewer | No (`draft`) |
| 18 | K3 | Fish Fry | Pakistani Food | Khansa | `origin/feat/aria-proactive:backend/data/dishes_k1_k5.json` | Draft (`فش فرائی`) | Draft | Check schema (`ingredients_ur` TBD vs `ingredients`) | Guardian-tested (`S3-KF-16`) | Pending reviewer | No (`draft`) |
| 19 | K4 | Prawn Masala | Pakistani Food | Khansa | `origin/feat/aria-proactive:backend/data/dishes_k1_k5.json` | Draft (`جھینگا مصالحہ`) | Draft | Check schema (`ingredients_ur` TBD vs `ingredients`) | Guardian-tested (`S3-KF-16`) | Pending reviewer | No (`draft`) |
| 20 | K5 | Chocolate Brownie | Desserts | Khansa | `origin/feat/aria-proactive:backend/data/dishes_k1_k5.json` | Draft (`چاکلیٹ براؤنی`) | Draft | Check schema (`ingredients_ur` TBD vs `ingredients`) | Guardian-tested (`S3-KF-16`) | Pending reviewer | No (`draft`) |

---

## 2. Shared Non-Dish Urdu Safety & UI Copy Tracker

| Artifact | Location / Branch | Current State | Native Urdu Sign-Off |
|---|---|---|---|
| Shared allergen rules (`nameUr`, `namesUr`) | `shared/rules/safety-rules.json` (`v0.4.0`: `57` names / `10` allergens on `main` and PR #54; `v0.5.0` on `origin/feat/aria-proactive`) | Draft (schema-checked for Arabic script) | **OPEN** (`assumptions-register.md` #1, #47) |
| Safety banner copy & disclaimer (`FR-ALG-09`) | `origin/docs/s2-kf-11-safety-copy:docs/safety-copy.md` | Draft | **OPEN** (pending native review + UI wiring) |
| Urdu voice test phrases (`P01`–`P12`) | `origin/docs/s2-registers-and-urdu-voice:docs/urdu-voice/phrases.md` | Draft (`12` phrases) | **OPEN** (`assumptions-register.md` #43) |
| Frontend UI dictionary | `origin/s2-hm-14-safety-banners:frontend/src/data/ur.json` | Partial prototype strings | **OPEN** (missing Auth, Calorie, ARIA, `UNAVAILABLE`, disclaimer keys) |
| ARIA & recommendation templates | `origin/feat/aria-proactive:backend/app/aria/templates.py`, `recommend/ranking.py` | Draft | **OPEN** |
| Dish-level rule fallback messages | `feat/s4-fm-30-rule-fallback-engine:backend/app/fallback/engine.py` | Draft | **OPEN** |

---

## 3. Native Reviewer Sign-Off Procedure

Before promoting any dish to `live` (checked automatically by `backend/scripts/check_menu_gate.py` in `S3-FM-19`):
1. Confirm `name.ur`, `description.ur`, and every item in `ingredients_ur` use natural Pakistani Urdu and match English ingredients 1-to-1.
2. Confirm allergen terms in `ingredients_ur` trigger the identical `DANGER`/`SAFE` Guardian verdict as English `ingredients` (`FR-ALG-11`).
3. Record reviewer name, date, and sign-off status in Section 1 above.
