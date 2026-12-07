# Dish Data Sheet — K1 to K5 (S3-KF-16)

**Owner:** Khansa Farooq (`KF`)
**Reviewer:** Faiza Malik (`FM`)
**Machine-Readable Dataset:** [backend/data/dishes_k1_k5.json](../backend/data/dishes_k1_k5.json)
**Validation Suite:** [backend/tests/test_dishes_k1_k5.py](../backend/tests/test_dishes_k1_k5.py)
**Schema:** `backend/app/schemas.py` (`Dish`)
**Allergen Rules:** `shared/rules/safety-rules.json` (v0.5.0, SRS Appendix C)

> **Handoff Order (per S3-KF-16):**
> - **Priority 1 (Faiza — 7 Dec):** `K4` (`k4-prawn-masala`) and `K5` (`k5-chocolate-brownie`)
> - **Priority 2 (Hamna — 9 Dec):** `K1` (`k1-ras-malai`), `K2` (`k2-chicken-tikka`), and `K3` (`k3-fish-fry`)

> [!WARNING]
> **Nutrition & Serving-Size Status: UNVERIFIED DRAFT ESTIMATES (Pending Source Verification)**
> Serving sizes are **not yet confirmed** and nutrition numbers below are **unverified placeholder estimates** (checked only for internal Atwater macro arithmetic and schema types, **not** against a verified nutritional database or restaurant recipe sheet). Before final demo/evaluation sign-off, each dish requires:
> 1. Confirmed restaurant portion weight / serving size (g or pieces).
> 2. Source-backed nutrition values (USDA FoodData Central FDC IDs, Pakistan Food Composition Table, or restaurant nutrition sheet) reviewed by Faiza Malik.

---

## 1. Summary Table

| Slot | Dish ID | English Name | Urdu Name | Category | Serving Size | Allergen IDs | Trace Flags | Draft kcal* | Draft P / C / F / Sugar (g)* | Nutrition Status | Handoff |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | ---: | :--- | :--- | :--- |
| **K4** | `k4-prawn-masala` | Prawn Masala | جھینگا مصالحہ | Pakistani Food | Pending confirmation | `shellfish` | `shared_utensils` | 340 | 28 / 12 / 20 / 5 | Unverified estimate | Faiza (7 Dec) |
| **K5** | `k5-chocolate-brownie` | Chocolate Brownie | چاکلیٹ براؤنی | Desserts | Pending confirmation | `dairy`, `eggs`, `gluten`, `nuts`, `soy` | `may_contain_traces` | 460 | 7 / 54 / 25 / 34 | Unverified estimate | Faiza (7 Dec) |
| **K1** | `k1-ras-malai` | Ras Malai | رس ملائی | Desserts | Pending confirmation | `dairy`, `nuts` | `shared_kitchen` | 310 | 9 / 38 / 13 / 29 | Unverified estimate | Hamna (9 Dec) |
| **K2** | `k2-chicken-tikka` | Chicken Tikka | چکن تکہ | Pakistani Food | Pending confirmation | `dairy` | `shared_kitchen` | 360 | 36 / 6 / 21 / 2 | Unverified estimate | Hamna (9 Dec) |
| **K3** | `k3-fish-fry` | Fish Fry | فش فرائی | Pakistani Food | Pending confirmation | `fish`, `gluten`, `mustard` | `shared_fryer` | 420 | 31 / 22 / 23 / 1 | Unverified estimate | Hamna (9 Dec) |

\* *Unverified draft estimates; not sourced from USDA FoodData Central or a restaurant nutrition sheet yet.*

---

## 2. Full Dish Records (Consistent with `backend/data/dishes_k1_k5.json`)

### Priority 1 — For Faiza (7 Dec)

#### K4 — `k4-prawn-masala` (`Prawn Masala` / `جھینگا مصالحہ`)
- **Category:** `Pakistani Food` | **Serving Size:** Pending restaurant/recipe confirmation
- **Description (EN):** Spiced Pakistani coastal shrimp curry simmered with tomatoes, onions, ginger, and garlic.
- **Description (UR):** ٹماٹر، پیاز، ادرک اور لہسن کے مصالحے میں پکا ہوا لذیذ جھینگا سالن۔
- **Full Ingredients:** `shrimp`, `tomato`, `onion`, `ginger`, `garlic`, `cooking oil`, `red chili powder`, `turmeric`, `cumin`, `coriander`, `lemon juice`, `salt`
- **Allergen IDs:** `shellfish` | **Trace Flags:** `shared_utensils`
- **Rule Note (`S3-KF-14`):** Standalone `prawn` has been added to `shared/rules/safety-rules.json` (`v0.5.0`, `shellfish.directNames`) under `S3-KF-14`. The ingredient list keeps `shrimp` so Guardian ingredient scanning triggers `shellfish` in both `v0.5.0` and earlier `v0.4.0` rules mirrors prior to frontend sync.

#### K5 — `k5-chocolate-brownie` (`Chocolate Brownie` / `چاکلیٹ براؤنی`)
- **Category:** `Desserts` | **Serving Size:** Pending restaurant/recipe confirmation
- **Description (EN):** Rich baked dark chocolate brownie topped with chopped walnuts.
- **Description (UR):** اخروٹ کے ساتھ بیک کی گئی نرم اور بھرپور ڈارک چاکلیٹ براؤنی۔
- **Full Ingredients:** `dark chocolate`, `soy lecithin`, `butter`, `sugar`, `egg`, `flour`, `cocoa powder`, `walnut`, `vanilla extract`, `salt`
- **Allergen IDs:** `dairy`, `eggs`, `gluten`, `nuts`, `soy` | **Trace Flags:** `may_contain_traces`
- **Guardian Match Note:** `butter` (`dairy`), `egg` (`eggs`), `flour` (`gluten`), `walnut` (`nuts`), and `soy lecithin` (`soy`).

### Priority 2 — For Hamna (9 Dec)

#### K1 — `k1-ras-malai` (`Ras Malai` / `رس ملائی`)
- **Category:** `Desserts` | **Serving Size:** Pending restaurant/recipe confirmation
- **Description (EN):** Soft cottage-cheese dumplings soaked in chilled saffron cardamom milk garnished with pistachios and almonds.
- **Description (UR):** زعفران اور الائچی والے ٹھنڈے دودھ میں بھیگی ہوئی نرم پنیر کی ٹکیاں، پستہ اور بادام کے ساتھ۔
- **Full Ingredients:** `milk`, `paneer`, `cream`, `sugar`, `pistachio`, `almond`, `cardamom`, `saffron`
- **Allergen IDs:** `dairy`, `nuts` | **Trace Flags:** `shared_kitchen`
- **Guardian Match Note:** `milk`, `paneer`, `cream` (`dairy`); `pistachio`, `almond` (`nuts`).

#### K2 — `k2-chicken-tikka` (`Chicken Tikka` / `چکن تکہ`)
- **Category:** `Pakistani Food` | **Serving Size:** Pending restaurant/recipe confirmation
- **Description (EN):** Charcoal-grilled chicken quarter marinated in spiced yogurt, lemon juice, ginger, and garlic.
- **Description (UR):** دہی، لیموں، ادرک، لہسن اور مصالحوں میں میرینیٹ کر کے کوئلوں پر بھنا ہوا چکن تکہ۔
- **Full Ingredients:** `chicken`, `yogurt`, `ghee`, `lemon juice`, `ginger`, `garlic`, `red chili powder`, `cumin`, `coriander`, `garam masala`, `salt`
- **Allergen IDs:** `dairy` | **Trace Flags:** `shared_kitchen`
- **Guardian Match Note:** `yogurt` and `ghee` (hidden `dairy`).

#### K3 — `k3-fish-fry` (`Fish Fry` / `فش فرائی`)
- **Category:** `Pakistani Food` | **Serving Size:** Pending restaurant/recipe confirmation
- **Description (EN):** Crispy Lahori-style fried fish fillet coated in spiced flour batter and cooked with mustard oil.
- **Description (UR):** مصالحے دار آٹے اور میدے کی کوٹنگ میں سرسوں کے تیل میں تلی ہوئی کرسپی لاہوری مچھلی۔
- **Full Ingredients:** `rohu fish`, `flour`, `maida`, `mustard oil`, `carom seeds`, `ginger`, `garlic`, `red chili flakes`, `lemon juice`, `salt`
- **Allergen IDs:** `fish`, `gluten`, `mustard` | **Trace Flags:** `shared_fryer`
- **Guardian Match Note:** `rohu fish` (`fish`), `flour` + `maida` (hidden `gluten`), `mustard oil` (hidden `mustard`).

---

## 3. Verified vs. Pending Confirmation / Assumptions

### Verified (Programmatically Checked in `backend/tests/test_dishes_k1_k5.py`)
- All 5 records validate against `backend/app/schemas.py` (`Dish`) and load into MongoDB (`stores.upsert_dish` / `StoreDishes`).
- All `allergen_ids` and `trace_flags` exist in `shared/rules/safety-rules.json` (v0.5.0).
- Exact bidirectional Guardian agreement: across all 10 canonical allergens, the set of allergens matched from `ingredients` alone equals `allergen_ids` (no missing ingredient triggers and no undeclared allergens in the listed ingredients).
- All 5 dishes have non-empty English and Urdu names and descriptions, and all ingredients in this sheet match `backend/data/dishes_k1_k5.json`.

### Assumptions & Pending Confirmations (Not Yet Verified)
1. **Serving sizes & nutritional accuracy:** Values in `nutrition` are unverified draft estimates with no confirmed portion weight or USDA/restaurant citation.
2. **Actual restaurant recipes:** Ingredient lists are based on standard Pakistani recipes (`docs/phase0/dish-list-draft.md`, still marked `DRAFT`) and must be verified against the partner restaurant's actual kitchen recipes during `S3-KF-15`.
3. **Trace-flag policy:** Every dish currently carries a flat `trace_flag`, which causes `app/api/allergy.py` to return `CAUTION` for any user with any declared allergen (0 `SAFE` among K1–K5 for allergic users). Confirm with Faiza/restaurant whether all 5 dishes actually have kitchen cross-contact flags.
4. **Dish ID format:** Slug IDs (`k1-ras-malai`..`k5-chocolate-brownie`) are proposed; confirm final ID convention with Faiza (`docs/schema.md` Open Question #5).
5. **3D/AR asset URLs & freshness:** `thumbnail_url`, `poster_url`, and `glb_url` are `""` placeholders pending modelling handoff; `updated_at` must be refreshed within the 30-day `DISH_MAX_AGE_DAYS` window when seeded.
