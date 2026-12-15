# API Contract vs Implementation & Agreed Decisions

**Source:** Team lead (Khansa Farooq) and backend owner (Faiza Malik) alignment decisions (`2026-12-15`), verified against `origin/integration/canonical-backend`, `origin/pr-79`, `origin/fix/s4-fm-24-events-idempotency-test` (PR #55), and `origin/codex/hamna-integration` (PR #85).

---

## 1. Agreed Decisions

1. **Proactive endpoint (`GET /aria/proactive` vs `GET /recommendations`):**
   - `GET /aria/proactive` (PR #79) is the canonical proactive endpoint.
   - `GET /recommendations` (PR #63) is superseded; marked **"deprecated, to be closed once #79 is integrated and verified"** in `docs/openapi.yaml` and retained in history.
2. **`POST /events` validation & idempotency:**
   - Reject timezone-naive `occurredAt` with `422` (`field: "occurredAt"`, `code: "timezone_aware"`).
   - Reject unknown or non-live `dishId` with `404` (`code: "dish_not_found"`, `detail: "dish_not_found"`).
   - `Idempotency-Key` header (`minLength: 8`, `maxLength: 100`); duplicate key for the same user returns `202 {"stored": false}`.
3. **Fallback explanations & allergen-name policy:**
   - `DANGER` and `UNAVAILABLE` get distinct deterministic fallback explanations (`UNAVAILABLE` states that required verification data is missing).
   - Allergen names in chat or fallback text are **not allowed** until supervisor approval (`backend/app/aria/fallback.py` gates `allergen_alert` / `allergen_name`). If allowed later, the allergen name must come only from the Guardian match result, never from LLM text.
4. **Provisional thresholds (until supervisor sign-off):**
   - `DIET_THRESHOLDS` in `backend/app/health/calorie.py` (`high_calorie_kcal: 700`, `high_fat_g: 35`, `low_protein_g: 15`, `high_sugar_g: 20`, `high_refined_carb_g: 75`, `high_sat_fat_g: 10`) — **provisional**.
   - `DISH_MAX_AGE_DAYS = 30` in `backend/app/api/deps.py` (assumption register #26) — **provisional**.
5. **Standardised `DietType` enum & frontend mapping:**
   - Canonical API contract uses backend `snake_case` (`backend/app/api_schemas.py`, `backend/app/health/calorie.py`).
   - Frontend (`frontend/src/lib/api.ts`, `frontend/src/lib/options.ts`, and PR #85 `frontend/src/lib/live.ts`) currently uses `kebab-case` and must map as follows:

| Frontend (`kebab-case`) | Canonical Backend (`snake_case`) |
|---|---|
| `weight-loss` | `weight_loss` |
| `muscle-gain` | `muscle_gain` |
| `maintenance` | `maintenance` |
| `diabetic` | `diabetic_friendly` |
| `heart-healthy` | `heart_healthy` |

---

## 2. Code vs Doc Disagreements (and Which Should Change)

| Area | Previous Doc / OpenAPI Said | Actual Code / Agreed Contract | Which Should Change |
|---|---|---|---|
| **API base path in `frontend/src/lib/api.ts`** | `frontend/src/lib/api.ts` on `main` calls `/api/v1/...` (`/api/v1/profile/me`, `/api/v1/menu`, etc.) | Canonical backend mounts all routes at `/` (`PR #85` `live.ts` already uses `/`) | **Frontend (`main:frontend/src/lib/api.ts`)** should align to root `/` paths |
| **`DietType` enum values** | Frontend uses `weight-loss`, `muscle-gain`, `diabetic`, `heart-healthy` | Backend uses `weight_loss`, `muscle_gain`, `diabetic_friendly`, `heart_healthy` | **Frontend** should adopt backend `snake_case` (or map at API boundary) |
| **`GET /rules` auth & 503** | Old OpenAPI listed `401` and `proposed`; `contract-drift.md` said `GET /rules` was not implemented | Implemented on `main` + `integration/canonical-backend` without auth (`security: []`), returning `503 rules_unavailable` on broken/missing rules | **Doc updated** (`openapi.yaml` updated; `GET /rules` stays unauthenticated + `503`) |
| **`POST /aria/message` timeout status** | Old OpenAPI listed `504 Timeout` | `backend/app/api/aria.py` + `service.py` always return `200` with deterministic fallback within `ARIA_BUDGET_S = 2.5s` (no `504`) | **Doc updated** (removed `504` from `openapi.yaml`; documented `200` fallback) |
| **`POST /events` `occurredAt` & `dishId`** | PR #49/`#55` accept timezone-naive `occurredAt` and unvalidated `dishId` (`202`) | Agreed Decision 2: reject naive `occurredAt` with `422 timezone_aware` and unknown/non-live `dishId` with `404 dish_not_found` | **Code + tests** in the consolidated Events port must implement Decision 2 |
| **Error envelope (`detail` + `code`)** | Old OpenAPI separated `Error` and `DetailError` (`401`/`404`/`409` "TBD") | `backend/app/errors.py` returns `{code, message, fieldErrors}` on `ApiError`/`RequestValidationError` and adds `detail` on `HTTPException` | **Doc updated** (`Error` schema includes optional `detail` and real examples) |
| **`Dish.ingredientsUr` & `Nutrition.fiberG`** | Old OpenAPI omitted `ingredientsUr` and `Nutrition.fiberG` | `backend/app/api_schemas.py` (`DishOut`, `NutritionOut`) requires both | **Doc updated** (`openapi.yaml` now requires both) |
| **Proactive endpoint** | Old OpenAPI only had `GET /recommendations?hunger=` (`PR #63`) | Agreed Decision 1: `GET /aria/proactive` (`PR #79`) is canonical; `GET /recommendations` deprecated | **Doc updated** + **`PR #63`** to be closed once `#79` is integrated & verified |

---

## 3. Known Issues

- **Circular import on PR #79 (`origin/pr-79`, `feat/aria-proactive-endpoint`) — Owner: Khansa Farooq:**
  Importing `app.aria.service` before `app.main` (or `app.api`) raises `AttributeError: partially initialized module 'app.aria.service' ... has no attribute 'MAX_CARDS'` at `backend/app/api/aria.py:68` (`def _proactive(..., limit=service.MAX_CARDS)`), because `service.py:18` imports `from app.api import deps`, which triggers `app/api/__init__.py` -> `app/api/aria.py` before `service.MAX_CARDS` is defined. *(Not fixed in this docs-only branch.)*
