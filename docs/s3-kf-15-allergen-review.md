# S3-KF-15 — Allergen Data Review of All 20 Dishes (Second-Check Record)

**Owner:** Khansa Farooq (`KF`)
**Reviewer:** Faiza Malik (`FM`)
**ClickUp Task:** `S3-KF-15` (`z8rzdgdnfv`) — *ClickUp Status: `sprint planning` (blocked on teammates' 15 dish sheets & restaurant verification)*
**Audit Tool:** [backend/scripts/audit_dishes.py](../backend/scripts/audit_dishes.py)
**Test Suite:** [backend/tests/test_dish_audit.py](../backend/tests/test_dish_audit.py)
**Rules Version Used:** `shared/rules/safety-rules.json` (`v0.5.0`, 10 allergens, 60 canonical names)

---

## 1. Specification Basis & Limitations

### Authoritative Repository Specifications Used
1. **`shared/rules/safety-rules.json` (`v0.5.0`) & `shared/rules/safety-rules.schema.json`:** Machine-readable encoding of the 10 canonical allergen categories, hidden/direct names, Urdu names (`FR-ALG-11`), 4 trace flags (`FR-ALG-05`), and 4-state verdict precedence (`DANGER > UNAVAILABLE > CAUTION > SAFE`).
2. **`backend/app/schemas.py` (`Dish`):** Required dish fields (`id`, `name.{en,ur}`, `description.{en,ur}`, `ingredients`, `allergen_ids`, `trace_flags`, `nutrition.{calories_kcal,protein_g,carbs_g,fat_g,sugar_g}`, `category`, asset URLs, `updated_at`).
3. **`backend/app/api/deps.py` (`DISH_MAX_AGE_DAYS = 30`):** Freshness window (`verified` vs `stale` vs `unverified`).

### Explicit Source Limitation
- The raw **SRS v1.2 Appendix C** PDF is **not committed in this Git repository**. This review therefore audits against the authoritative machine-readable encoding in `shared/rules/safety-rules.json` (`v0.5.0`) and `backend/app/schemas.py`, rather than inventing unrecorded Appendix C fields.
- [docs/phase0/dish-list-draft.md](phase0/dish-list-draft.md) is still marked **`DRAFT`**; its 20 dish names and suggested allergen examples are treated as planning assumptions, **not** verified kitchen recipes.

---

## 2. Verification Status Summary (All 20 Dishes)

| Status Category | Count | Dishes |
| :--- | :-: | :--- |
| **Verified against source evidence** | **0** | *(None — no restaurant recipe sheets or USDA-sourced nutrition sheets have been provided yet)* |
| **Guardian-tested only / Pending restaurant confirmation** | **5** | `#16`–`#20` (`K1`–`K5`, KF draft in `backend/data/dishes_k1_k5.json`) |
| **Missing production data / Blocked by another owner** | **15** | `#1`–`#5` (FM), `#6`–`#10` (HM), `#11`–`#15` (SA) *(only unverified test/mock placeholders exist for `#1, #3, #6, #11, #12`)* |

---

## 3. Dish-by-Dish Second-Check Record (All 20 Dishes)

| # | Dish (Draft Plan) | Owner | Evidence Found in Repo | Verification Status | Discrepancies & Audit Findings (Guardian `v0.5.0`) | Severity |
| :-: | :--- | :---: | :--- | :--- | :--- | :---: |
| 1 | **Chicken Biryani** | FM | `s2-fm-09:backend/seed/dishes.test.json` + `integration/slice-3dec:frontend/src/mocks/data.ts` | Missing production data / Blocked by another owner | Test seed explicitly labelled unverified; empty `name.ur`, `description.ur`, `ingredients_ur`; omits `ghee`. Frontend mock lacks `ingredients` (`UNAVAILABLE`), declares `allergens: []` (misses `dairy`), uses non-canonical category `"Pakistani"`. | **HIGH** |
| 2 | **Chicken Karahi** | FM | None | Missing production data / Blocked by another owner | No dish record anywhere in repo (missing EN/UR, ingredients, allergens, trace flags, nutrition). | **HIGH** |
| 3 | **Seekh Kebab** | FM | `integration/slice-3dec:frontend/src/mocks/data.ts` only | Missing production data / Blocked by another owner | Frontend mock only; lacks `ingredients` (Guardian -> `UNAVAILABLE`), `trace_flags`, `updated_at`, full nutrition; uses non-canonical category `"Pakistani"`. | **HIGH** |
| 4 | **Daal Chawal** | FM | None | Missing production data / Blocked by another owner | No dish record anywhere in repo. | **HIGH** |
| 5 | **Nihari** | FM | None | Missing production data / Blocked by another owner | No dish record anywhere in repo (draft expects `gluten`, `dairy`). | **HIGH** |
| 6 | **Chicken Burger** | HM | `s2-fm-09:backend/seed/dishes.test.json` + `integration/slice-3dec:frontend/src/mocks/data.ts` | Missing production data / Blocked by another owner | **Seed ingredient/tag mismatch:** `allergen_ids` declares `["eggs", "gluten"]`, but `ingredients: ["bun", "chicken patty", "mayonnaise", "lettuce"]` only matches `["eggs"]` (`"bun"` does not match `gluten` in `safety-rules.json`); omits `sesame` noted in draft; empty Urdu text. Frontend mock lacks `ingredients` and omits `eggs`/`sesame`. | **CRITICAL** |
| 7 | **Zinger Wrap** | HM | None | Missing production data / Blocked by another owner | No dish record anywhere in repo (draft expects `gluten`, `eggs`). | **HIGH** |
| 8 | **French Fries** | HM | None | Missing production data / Blocked by another owner | No dish record anywhere in repo (draft expects `shared_fryer` trace). | **HIGH** |
| 9 | **Chicken Pizza Slice** | HM | None | Missing production data / Blocked by another owner | No dish record anywhere in repo (draft expects `gluten`, `dairy`). | **HIGH** |
| 10 | **Club Sandwich** | HM | None | Missing production data / Blocked by another owner | No dish record anywhere in repo (draft expects `eggs`, `gluten`, `mustard`). | **HIGH** |
| 11 | **Gulab Jamun** | SA | `s2-fm-09:backend/seed/dishes.test.json` only | Missing production data / Blocked by another owner | Test seed only; empty Urdu text, unverified nutrition, omits `ghee` (matches `dairy` via `milk powder` and `gluten` via `flour`). | **HIGH** |
| 12 | **Kheer** | SA | `integration/slice-3dec:frontend/src/mocks/data.ts` only | Missing production data / Blocked by another owner | Frontend mock (`Rice Kheer`) only; lacks `ingredients` (`UNAVAILABLE`), `trace_flags`, `updated_at`; omits `nuts` topping noted in draft. | **HIGH** |
| 13 | **Halwa Puri** | SA | None | Missing production data / Blocked by another owner | No dish record anywhere in repo (draft expects `semolina`/`gluten`, `ghee`/`dairy`). | **HIGH** |
| 14 | **Chicken Shawarma** | SA | None | Missing production data / Blocked by another owner | No dish record anywhere in repo (draft expects `sesame`/`tahini`, `gluten`). | **HIGH** |
| 15 | **Fruit Chaat** | SA | None | Missing production data / Blocked by another owner | No dish record anywhere in repo (planned safe baseline / stale-data test). | **HIGH** |
| 16 | **Ras Malai (`K1`)** | KF | `backend/data/dishes_k1_k5.json` (`S3-KF-16`) | Guardian-tested only / Pending restaurant confirmation | Structurally valid (`Dish` schema, EN/UR, canonical `dairy`/`nuts`, `shared_kitchen`). **Pending:** serving size, sourced nutrition, restaurant recipe, trace-flag confirmation. | **MEDIUM** |
| 17 | **Chicken Tikka (`K2`)** | KF | `backend/data/dishes_k1_k5.json` (`S3-KF-16`) | Guardian-tested only / Pending restaurant confirmation | Structurally valid (`Dish` schema, EN/UR, canonical `dairy`, `shared_kitchen`). **Pending:** serving size, sourced nutrition, restaurant recipe, trace-flag confirmation. | **MEDIUM** |
| 18 | **Fish Fry (`K3`)** | KF | `backend/data/dishes_k1_k5.json` (`S3-KF-16`) | Guardian-tested only / Pending restaurant confirmation | Structurally valid (`Dish` schema, EN/UR, canonical `fish`/`gluten`/`mustard`, `shared_fryer`). **Pending:** serving size, sourced nutrition, restaurant recipe, trace-flag confirmation. | **MEDIUM** |
| 19 | **Prawn Masala (`K4`)** | KF | `backend/data/dishes_k1_k5.json` (`S3-KF-16`) | Guardian-tested only / Pending restaurant confirmation | Structurally valid (`Dish` schema, EN/UR, canonical `shellfish`, `shared_utensils`). Uses `shrimp` (`prawn` now also supported in `v0.5.0`). **Pending:** serving size, sourced nutrition, restaurant recipe, trace-flag confirmation. | **MEDIUM** |
| 20 | **Chocolate Brownie (`K5`)** | KF | `backend/data/dishes_k1_k5.json` (`S3-KF-16`) | Guardian-tested only / Pending restaurant confirmation | Structurally valid (`Dish` schema, EN/UR, canonical `dairy`/`eggs`/`gluten`/`nuts`/`soy`, `may_contain_traces`). **Pending:** serving size, sourced nutrition, restaurant recipe, trace-flag confirmation. | **MEDIUM** |
| *Extra* | *`dish-peanut-dessert`* | HM | `integration/slice-3dec:frontend/src/mocks/data.ts` | Missing production data / Blocked by another owner | Extra mock dish outside 20-dish list; uses invalid allergen ID `'peanuts'` (must be `'nuts'`, otherwise Guardian returns `UNAVAILABLE`). | **HIGH** |

### Menu-Wide Coverage Gap
- **`sulfites` (10th canonical allergen):** No existing dish dataset includes a confirmed sulfite ingredient (e.g., dried fruit / sauce with `sulphur dioxide` or `sodium metabisulfite`). The team should confirm whether one of the 20 dishes covers `sulfites` for `S4-KF-24` regression testing.

---

## 4. Actionable Owner Handoffs *(Do Not Edit Teammate Files or ClickUp Tasks)*

### For Faiza Malik (`FM`) — Dishes `#1`–`#5` (`S2-FM-11`, `S3-FM-13`) & Seed Script
1. Provide production dish records (matching `backend/app/schemas.py` `Dish`) for `#1 Chicken Biryani`, `#2 Chicken Karahi`, `#3 Seekh Kebab`, `#4 Daal Chawal`, and `#5 Nihari` with EN/UR names & descriptions, complete ingredients, canonical `allergen_ids` & `trace_flags`, serving sizes, and sourced nutrition.
2. In `backend/seed/dishes.test.json` (`s2-fm-09`): replace `"bun"` in `test-chicken-burger` with explicit flour/bread ingredient wording (e.g., `"wheat flour bun"` / `"bread bun"`) so `gluten` matches by ingredient as well as tag, and add Urdu text before using any seed data in demos.
3. Confirm final dish ID slug convention (`docs/schema.md` Open Question #5) and run `python backend/scripts/audit_dishes.py <seed.json>` on the combined seed file.

### For Hamna Mushtaq (`HM`) — Dishes `#6`–`#10` & Frontend Mocks *(ClickUp note: `S3-SA-16` is assigned to Hamna despite its `SA` prefix)*
1. Provide production dish records for `#6 Chicken Burger`, `#7 Zinger Wrap`, `#8 French Fries`, `#9 Chicken Pizza Slice`, and `#10 Club Sandwich` with EN/UR metadata, full ingredients, canonical `allergen_ids` & `trace_flags`, serving sizes, and sourced nutrition.
2. In `frontend/src/mocks/data.ts` (`integration/slice-3dec`): replace non-canonical `'peanuts'` with `'nuts'` on `dish-peanut-dessert`, replace `'Pakistani'` with `'Pakistani Food'`, add `ingredients`, `trace_flags`, and `updated_at`, and add `'dairy'` to `dish-biryani` if representing yogurt/ghee biryani.

### For Sara Amin (`SA`) — Dishes `#11`–`#15` *(ClickUp note: `S3-HM-20` and `S3-HM-22` are assigned to Sara despite their `HM` prefixes)*
1. Provide production dish records for `#11 Gulab Jamun`, `#12 Kheer`, `#13 Halwa Puri`, `#14 Chicken Shawarma`, and `#15 Fruit Chaat` with EN/UR metadata, full ingredients (including `semolina`/`ghee` for Halwa Puri, `tahini`/`sesame` for Shawarma, `nuts` for Kheer if applicable), canonical `allergen_ids` & `trace_flags`, serving sizes, and sourced nutrition.
2. Confirm `#15 Fruit Chaat` as a zero-allergen, trace-free `SAFE` baseline dish (and confirm whether any dried-fruit ingredient contains `sulfites`).
