# ZAAD Canonical Backend Reference

**Branch / Baseline:** `integration/canonical-backend` (branched from `origin/main` at `032fc2b`, synced with `origin/main` at `75c06d2`)
**Canonical Safety Rules:** `shared/rules/safety-rules.json` **`v0.6.0`** (`84` shared test cases, updated from `v0.5.0`)

---

## 1. Canonical Package Layout & Import Conventions

`origin/main`'s package layout is canonical for the ZAAD backend. The legacy top-level `backend/api`, `backend/guardian`, and `backend/health` directories are retired and must **not** be re-introduced.

```text
backend/
  app/
    api/          # FastAPI routers for Guardian (/allergy/check), Intake (/intake/*), and Rules (/rules) + deps.py
    guardian/     # Deterministic Python Allergy Guardian engine (authoritative)
    health/       # Deterministic calorie & diet-flag engine
    llm/          # Provider-agnostic LLM abstraction layer (Gemini adapter + fake)
    api_schemas.py
    auth.py
    config.py
    db.py
    errors.py
    main.py
    routes_auth.py
    routes_menu.py
    routes_profile.py
    rule_ids.py
    schemas.py
    stores.py
  scripts/
    seed_dishes.py
  seed/
    dishes.test.json          # Default test-only dish seed fixture (draft, synthetic)
    dishes.staging-test.json  # Non-default S3-KF-13 staging dish test fixture (synthetic)
    demo_profile.test.json    # FR-MEM-07 demo profile fixture (from PR #70; non-dish)
  tests/
    ...
shared/
  rules/
    safety-rules.json         # Single authoritative rules file (v0.6.0)
    safety-rules.schema.json
    validate_rules.py
    test_rules.py
    test-cases/
      build_cases.py
      cases.json              # 84 shared Guardian cases (C01-C84)
```

### Import Conventions

All backend code and tests run with `backend/` as the Python root (for example via `cd backend && python -m pytest -q`):

- Use `from app import stores`
- Use `from app.api import allergy_router, deps, intake_router, rules_router`
- Use `from app.guardian import evaluate_dish, load_default_rules`
- Use `from app.health import IntakeError, confirm_consumed, evaluate_dish_budget, new_session, undo_consumed`
- Use `from app.llm import ...`
- Use `from scripts.seed_dishes import ...`
- Do **not** use `backend.` prefixes or retired top-level `from api`, `from guardian`, or `from health` imports.

---

## 2. Safety Rules `v0.6.0` (Changes from `v0.4.0` / `v0.5.0`)

Upgraded to **`v0.6.0`** (`84` cases, `61` names):

- **Team-approved `v0.6.0` additions (on top of `v0.5.0`):**
  - `gluten`: added `directNames: ["wheat"]` and Urdu `"wheat": "گندم"` (retaining `"آٹا"` and all existing terms), plus shared cases **`C81`–`C84`** (`گندم`, ZWNJ `گندم\u200cروٹی`, Urdu punctuation `چاول، گندم۔`, and English `wheat`).
  - Bilingual completeness policy (`backend/app/api/allergy.py`): a live dish with missing, null, or empty `ingredientsUr` returns **`UNAVAILABLE`** (`reasons` includes `"missing_ingredients"`) unless a confirmed allergen match produces **`DANGER`** (`DANGER > UNAVAILABLE > CAUTION > SAFE`).
- **Earlier `v0.5.0` changes from `v0.4.0` (`68` -> `80` cases, `57` -> `60` names, commit `0c28683`):**

- **New direct names & Urdu `namesUr` in `shared/rules/safety-rules.json`:**
  - `shellfish`: added `directNames: ["prawn", "crab"]` and Urdu `"prawn": "جھینگا"`, `"crab": "کیکڑا"`.
  - `soy`: added `directNames: ["soybean"]` and Urdu `"soybean": "سویا بین"`.
- **Engine Urdu normalization patch (`backend/app/guardian/engine.py`):**
  - Normalizes Urdu zero-width non-joiner (`\u200c`) to a space so compound ingredients such as `مونگ‌پھلی` match `مونگ پھلی` (`C74`).
  - Uses `_UR_WORD` (letters and marks only, excluding Urdu punctuation `، ؛ ؟ ۔`) for Urdu word boundaries so comma-separated Urdu ingredients such as `آٹا، مکھن` match `آٹا` (`C75`).
- **Verdict change from `v0.4.0`:**
  - **`C46`** (`["soybean oil"]`, profile `["soy"]`): changed from **`SAFE`** (`matches: []`) to **`DANGER`** (`matches: [["soy", "soybean"]]`), closing assumption register #21.
  - Added 12 new cases **`C69`–`C80`** (`prawns`, `crab meat`, `roasted soybeans`, Urdu `سویا بین کا تیل`, Urdu `کیکڑا`, Urdu ZWNJ `مونگ‌پھلی`, Urdu comma `آٹا، مکھن`, Roman-Urdu `atta`/`til`, and empty-profile `UNAVAILABLE` fail-closed regressions).
- **`unavailableReasons` in `v0.5.0`:**
  `["no_profile", "missing_ingredients", "unverified_data", "stale_data", "unknown_allergen_id", "invalid_dish_data"]`
  *(Note: `"unknown_trace_flag"` is **not** defined in `v0.5.0`.)*

---

## 3. HTTP Error Contract

Error handlers are registered in `backend/app/errors.py` via `register_error_handlers(app)`:

- **`ApiError` & `RequestValidationError` (422):** return the shared error envelope:
  ```json
  { "code": "validation_error", "message": "Some fields are invalid", "fieldErrors": [...] }
  ```
- **`StarletteHTTPException` (`http_exception_handler`):** returns `"detail"` alongside the shared error envelope so both FastAPI clients/tests expecting `detail` (e.g. `test_wiring.py` asserting `detail == "profile_incomplete"`) and clients reading `code`/`message`/`fieldErrors` stay compatible:
  ```json
  { "code": "profile_incomplete", "message": "profile_incomplete", "fieldErrors": [], "detail": "profile_incomplete" }
  ```

---

## 4. Fail-Closed Safety Guarantees

- **Draft dishes (`Dish.lifecycle_state` defaults to `"draft"`):**
  - Excluded from `GET /menu` and return `404 dish_not_found` on `GET /dishes/{dish_id}`.
  - Through `app.api.deps.data_status()`, any dish with `lifecycleState != "live"` is marked `"unverified"`, causing `POST /allergy/check` to return **`UNAVAILABLE`** with `reasons: ["unverified_data"]` and `requiresStaffConfirmation: true` (never `SAFE`), unless a confirmed allergen match triggers **`DANGER`** (`DANGER > UNAVAILABLE`).
- **Unknown `trace_flags`:**
  - Known flat `trace_flags` (in `rules["traceFlags"]`) expand conservatively across the customer's declared allergens (`CAUTION` when user has allergens; `SAFE` when `allergens` is `[]`).
  - Any unknown `trace_flags` value fails closed to **`UNAVAILABLE`** with **`reasons: ["invalid_dish_data"]`** and `requiresStaffConfirmation: true`, **even when the customer's `allergens` list is `[]`**, unless a confirmed allergen match triggers **`DANGER`** (`DANGER > UNAVAILABLE`).
  - `backend/tests/test_seed.py` verifies that every `trace_flags` value in every `backend/seed/dishes*.json` file exists in `shared/rules/safety-rules.json` (dish seed fixtures must follow the `dishes*.json` naming convention so non-dish fixtures like `demo_profile.test.json` are excluded).
- **Malformed / unreadable MongoDB records:**
  - `stores.list_dishes()` logs and skips unreadable dish documents instead of crashing `/menu`.
  - `StoreDishes.get()` catches Pydantic `ValidationError` and returns a `malformed: True` record -> `UNAVAILABLE` (`reasons: ["unverified_data"]`) instead of HTTP 500.
  - `StoreProfiles.get()` catches Pydantic `ValidationError` and returns `None` -> `UNAVAILABLE` (`no_profile`) on `/allergy/check` and `409 profile_incomplete` on `/intake/*`.
- **Missing or invalid rules file:**
  - `app.api.deps.get_rules()` and `PUT /profile` catch `(OSError, ValueError)` and return **HTTP `503`** (`code: "rules_unavailable"`, `detail: "rules_unavailable"`). A broken or missing rules file never falls back to an empty rule set or `SAFE`.

---

## 5. Module Owners

| Area | Modules / Paths | Owner |
|---|---|---|
| **Allergy Guardian & Shared Rules** | `backend/app/guardian/*`, `shared/rules/*` | Khansa Farooq (Team Lead) |
| **Calorie / Intake Engine & Guardian/Intake Routes** | `backend/app/health/*`, `backend/app/api/{allergy,intake}.py` | Khansa Farooq (Team Lead) |
| **LLM Layer, ARIA & Taste Memory** | `backend/app/llm/*`, `origin/pr/aria-chat`, `origin/pr/taste-memory` | Khansa Farooq (Team Lead) |
| **Auth, Profile, Menu Routes, Stores, Errors, Seeder & CORS** | `backend/app/{api_schemas,auth,config,db,errors,main,routes_auth,routes_menu,routes_profile,rule_ids,schemas,stores}.py`, `backend/app/api/deps.py` (store wiring/adapters), `backend/scripts/seed_dishes.py`, `backend/seed/*.json` | Faiza Malik |
| **Frontend PWA, Design & 3D/AR Assets** | `frontend/*`, `zaad-assets` | Hamna / Sara |

---

## 6. How to Run Tests (Offline / `mongomock` Only)

All automated backend tests use **`mongomock`** and do **not** connect to MongoDB Atlas. Passing tests here do not prove real MongoDB Atlas behaviour.

From the repository root (with `backend/.venv` active or explicit Python path):

```powershell
# 1. Validate shared safety rules JSON against schema and invariants
python shared/rules/validate_rules.py

# 2. Run shared rules loader and schema tests (41 tests)
python -m pytest shared/rules -q

# 3. Run backend tests (450 tests; set a test-only JWT_SECRET)
cd backend
$env:JWT_SECRET = "ci-test-secret-at-least-32-characters-long"
python -m pytest -q

# 4. Dry-run dish seeders (writes nothing to MongoDB)
python -m scripts.seed_dishes --dry-run
python -m scripts.seed_dishes --file seed/dishes.staging-test.json --dry-run
```

---

## 7. Environment Variables

| Variable | Default | Purpose / Deployment Notes |
|---|---|---|
| `MONGODB_URI` | `""` | MongoDB Atlas connection string (set in `.env` / Render secrets only; never commit) |
| `MONGODB_DB` | `"zaad"` | MongoDB database name |
| `JWT_SECRET` | `""` | HS256 signing key (required at runtime; use a >=32-byte random secret in Render) |
| `CORS_ORIGINS` | `"http://localhost:5173"` | Comma-separated explicit allowed origins (**no wildcard `*`**; any `*` entry is stripped). **Must be set to the real deployed frontend origin URL on Render.** |
| `LLM_PROVIDER` | `"none"` | LLM provider (`none` or `gemini`) |
| `LLM_MODEL` | `""` | Gemini model ID (when `LLM_PROVIDER=gemini`) |
| `GEMINI_API_KEY` | `""` | Gemini API key (Render secret / local `.env` only; never commit) |
| `MODEL_STORAGE_URL` | `""` | Base URL for 3D `.glb` assets |
| `MEMORY_STORE` *(planned)* | `"mongo"` | From `origin/pr/taste-memory` (not yet merged to `main`): `"mongo"` (Render default) or `"chroma"` |
| `CHROMA_PATH` *(planned)* | `""` | From `origin/pr/taste-memory` (not yet merged to `main`): ChromaDB directory when `MEMORY_STORE=chroma` |

> **Expected merge conflict with `origin/pr/taste-memory`:** Both `integration/canonical-backend` and `origin/pr/taste-memory` append settings at the end of `backend/app/config.py` and `.env.example`. Resolve by keeping `cors_origins` / `CORS_ORIGINS` together with `memory_store` / `MEMORY_STORE` and `chroma_path` / `CHROMA_PATH`.

---

## 8. Not Yet Integrated

The following components are **not** included in `integration/canonical-backend` and remain to be integrated in later PRs:

- **ARIA chat & agent loop** (`origin/pr/aria-chat`)
- **Taste memory & fingerprint storage** (`origin/pr/taste-memory`)
- **Events & fallback-log API** (`origin/feat/s4-fm-22-events-api`, `fix/s4-fm-24-events-idempotency-test`)
- **Recommendations API** (`feat/s4-fm-29-recommendations-clean`, needs canonical layout port)
- **Rule-based dish fallback engine** (`feat/s4-fm-30-rule-fallback-engine`, needs ARIA alignment)
- **Frontend PWA feature branches** (`feature/s3-kf-13-staging-ui`, `s2-hm-*`, `s2-sa-*`)
- **TypeScript Guardian & Calorie engines** (`feat/s2-fm-10-ts-dual-runner`, `feat/s2-kf-12-calorie-ts`)
- **Production 20-dish catalog & 3D assets** (verified USDA FoodData Central nutrition, native Urdu verification, `.glb`/poster/thumbnail uploads in `zaad-assets`)
- **Real MongoDB Atlas verification, Render staging deploy, and live browser CORS verification**

---

## 9. TypeScript Parity To-Do List (for `feat/s2-fm-10-ts-dual-runner` & `feat/s2-kf-12-calorie-ts`)

Neither TypeScript engine v0.5.0 parity mirror is complete on `main` yet (tracked under `S2-HM-10`). Before merging them to `main`:

1. **Adapt or replace frontend rules consumer for `v0.6.0`:** `frontend/src/safety/allergen-engine/index.ts` expects `{ allergens, hiddenNames, traceWords }`, which differs in structure from `shared/rules/safety-rules.json` (`v0.6.0`). Adapt or replace the frontend rules consumer rather than blindly copying `safety-rules.json` over `frontend/src/data/rules.json` (currently an ad-hoc 11-allergen subset without `rulesVersion`).
2. **Match Python `0c28683` Urdu normalization in `frontend/src/safety/allergen-engine/index.ts`:**
   - Replace ZWNJ (`\u200c`) with a space in `norm()` (`text.replace(/\u200c/g, ' ').trim().toLowerCase().replace(/\s+/g, ' ')`) so **`C74`** passes.
   - Replace `\\u0600-\\u06FF` with `UR_WORD = '\\u0610-\\u061A\\u0620-\\u065F\\u066E-\\u06D3\\u06D5-\\u06FF'` in `buildTermIndex()` so Urdu punctuation (`، ؛ ؟ ۔`) acts as a word boundary and **`C75`** passes.
3. **Fail closed on unknown flat `traceFlags` with reason `"invalid_dish_data"`:**
   - Wherever frontend code converts API `dish.traceFlags: string[]` into `DishInput.traces`, mirror Python `backend/app/api/allergy.py`: for any flag not in `rules.traceFlags`, emit `{ allergenId: '', flag }` so `evaluateDish` returns `UNAVAILABLE` with `reasons: ['invalid_dish_data']` even when `profile.allergens` is `[]`; expand valid flags across known `profile.allergens`.
4. **Return `UNAVAILABLE` (`reasons: ['unverified_data']`) for non-matching draft/stale dishes:**
   - Add a frontend `dataStatus(dish, now)` helper mirroring `backend/app/api/deps.py:data_status()` (returning `'unverified'` for malformed dishes, `lifecycleState !== 'live'`, missing/invalid `updatedAt`, or future `updatedAt > now + 1 day`; `'stale'` when older than 30 days; else `'verified'`), keeping `DANGER > UNAVAILABLE` precedence when an allergen matches.
   - Retire legacy `frontend/src/safety/dishSafety.ts` (which now maps `DATA_UNAVAILABLE` to `UNAVAILABLE` for missing/empty inputs, but still lacks `lifecycleState`/staleness checks and `v0.5.0` Urdu/rules parity).
5. **Run Vitest dual-runner:** Verify `npx vitest run` passes all **84** shared cases (`C01`–`C84`, including `C46` = `DANGER`, `C74`, `C75`, `C81`–`C84`) plus unit tests for unknown `traceFlags` with `allergens: []`, `lifecycleState: 'draft'`, and missing/empty `ingredientsUr` (`UNAVAILABLE` unless matched -> `DANGER`). (`calorie-engine/index.ts` needs no `v0.6.0` rules change.)

### Resolved Bilingual & Vocabulary Decisions
- **Bilingual ingredient-risk sync (`backend/app/api/allergy.py`):** When `ingredients` and `ingredientsUr` have equal non-zero length, `_ingredient_risks()` marks both parallel entries `DANGER` with the union of matched `allergenIds` so an English ingredient is never shown as `SAFE` when its Urdu counterpart triggered `DANGER`.
- **Empty `ingredients_ur` lifecycle policy (approved):** `backend/app/schemas.py` (`Dish`) and `backend/seed/dishes.test.json` still allow `ingredients_ur: []` on `draft` fixtures, while `POST /allergy/check` (`backend/app/api/allergy.py`) enforces that missing/empty `ingredientsUr` on a live dish returns **`UNAVAILABLE`** (`"missing_ingredients"`) unless a confirmed allergen match produces **`DANGER`**.
- **Malformed database dish records (`backend/app/api/deps.py`):** When `stores.get_dish()` raises `ValidationError` on a malformed MongoDB dish document, `StoreDishes.get()` reads the raw document via `stores.get_dish_raw()` with `"malformed": True` (so `data_status()` always returns `"unverified"`) while preserving usable `ingredients`, `ingredientsUr`, `allergens`, `traceFlags`, and `traces` so confirmed allergen matches still produce **`DANGER`** (`DANGER > UNAVAILABLE`) and records without a match fail closed to **`UNAVAILABLE`**.
- **Shared Guardian vocabulary (`گندم` + `wheat`):** `shared/rules/safety-rules.json` (`v0.6.0`) includes `"wheat"` in `gluten.directNames` and `"wheat": "گندم"` in `gluten.namesUr`, retaining `"آٹا"` and all existing terms.

---

## 10. Open Decision for Team Lead — Cleaner Trace-Flag Fail-Closed Design

Currently, `backend/app/api/allergy.py` forces `UNAVAILABLE` (`reasons: ["invalid_dish_data"]`) on an unknown flat `traceFlags` entry when `profile.allergens == []` by appending a sentinel `{"allergenId": "", "flag": flag}` to `engine_dish["traces"]`.

**Proposed cleaner design (awaiting team lead approval; do not implement unilaterally):**
1. Accept optional `traceFlags: list[str]` directly inside both Python `evaluate_dish` and TypeScript `evaluateDish`, validating every flag against `rules["traceFlags"]` unconditionally (regardless of whether `profile.allergens` is empty) and expanding known flags across known `profile.allergens` in one shared algorithm.
2. Optionally, in a future `rulesVersion: "0.6.0"`, add `"unknown_trace_flag"` to `unavailableReasons` in `safety-rules.json` and `safety-rules.schema.json` if the UI needs to distinguish unknown trace flags from other `"invalid_dish_data"` conditions.
