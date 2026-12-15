# API Contract vs Implementation & Agreed Decisions

**Source:** Recorded team lead (Khansa Farooq) and backend owner (Faiza Malik) alignment decisions (`2026-12-15`) from `docs/contract-update` at `65e647d`. Main baseline: `75c06d2`; canonical backend PR #66: `9e9b57b` (open, unmerged). Earlier implementation comparison references: PR #79 (`42cb178`), PR #55 and PR #85. Events port evidence: `events/canonical-port` at `992cb76` (unmerged); approved Guardian corrections: `fix/canonical-guardian-urdu` at `4447fc1` (unmerged). This draft records the agreed contract and pending integration or implementation; it is not a claim of live staging verification or final four-owner approval.

---

## 1. Agreed Decisions & Implementation Status

| Item / Decision | Status (`x-implementation-status`) | Owner | Notes |
|---|---|---|---|
| **Health (`/health`, `/health/db`)** | `implemented-on-main` | Faiza Malik | Present on main at `75c06d2` |
| **Auth, Profile, Menu (`/auth/*`, `/profile`, `/menu`, `/dishes/{dish_id}`)** | `unmerged-PR (PR #66)` | Faiza Malik | Implemented on canonical backend at `9e9b57b`; not mounted on current main |
| **Rules, Guardian, Intake (`/rules`, `/allergy/check`, `/intake/*`)** | `present-on-main (canonical changes pending PR #66)` | Khansa Farooq, Faiza Malik | Main mounts these routes; PR #66 supplies canonical validation and persistence integration |
| **Approved bilingual Guardian policy and rules vocabulary** | `implemented-on-branch-pending-integration` (`fix/canonical-guardian-urdu` at `4447fc1`) | Faiza Malik, Khansa Farooq | Main rules v0.4.0; PR #66 v0.5.0; pending fix v0.6.0 (`wheat` / `گندم`, 84 shared cases). Both ingredient languages required for SAFE; confirmed matches retain DANGER despite incomplete/malformed records. Frontend parity and integrated verification remain pending. |
| **Proactive endpoint `GET /aria/proactive` (Decision 1; PR #79)** | `unmerged-PR (PR #79)` | Khansa Farooq | Supersedes `GET /recommendations` (`PR #63`, `unmerged-PR`, deprecated to be closed once #79 is integrated and verified) |
| **ARIA chat `POST /aria/message`** | `unmerged-PR (PR #64 / PR #78 / PR #79)` | Khansa Farooq | LLM-stage failure uses the deterministic `200` fallback; 2.5s LLM budget is not an end-to-end guarantee. Authentication, validation and rules errors retain their documented status codes |
| **Fallback telemetry `POST /logs/fallback`** | `implemented-on-branch-pending-integration` (`events/canonical-port` at `992cb76`) | Faiza Malik | Returns `204`; timezone-awareness is specified by the draft contract but not enforced by `FallbackLogIn` (`datetime`). Confirm the intended requirement before freeze. |
| **`POST /events` validation (`422 timezone_aware` on naive `occurredAt`, `404 dish_not_found`, `Idempotency-Key` `202 {"stored": false}`) (Decision 2)** | `implemented-on-branch-pending-integration` (`events/canonical-port` at `992cb76`) | Faiza Malik (`S4-FM-22`) | `EventIn` uses `AwareDatetime`; `record_event()` rejects unknown, unreadable and non-live dishes; the canonical port has offline regression coverage. PR #49/#55 are historical implementations. |
| **Distinct `DANGER` vs `UNAVAILABLE` fallback text in ARIA chat (Decision 3)** | `decided-not-implemented` in PR #79; implemented in PR #57 & PR #87 | Khansa Farooq (`#79`/`#87`), Faiza Malik (`#57`) | PR #79 `templates.BLOCKED` gives one generic refusal for both; PR #57 (`fallback/engine.py`) and PR #87 (`fallback.py` / `fallback-messages.json`) distinguish them |
| **No allergen names in chat or fallback text (Decision 3)** | `unmerged-PR` (enforced in PR #79, #57, #87) | Khansa Farooq, Faiza Malik | Pending supervisor approval for any change; if allowed later, allergen name must come only from Guardian match result, never LLM text |
| **Provisional thresholds (`DIET_THRESHOLDS`, `DISH_MAX_AGE_DAYS = 30`) (Decision 4)** | `provisional` (sign-off pending) | Khansa Farooq + supervisors | Marked provisional until supervisor sign-off |
| **Standardised `DietType` enum (`snake_case`) (Decision 5)** | `unmerged-PR (PR #66)` (backend); frontend pending | Faiza Malik, Hamna Mushtaq | Frontend uses `kebab-case` and must map/align (table below) |

### Frontend `kebab-case` -> Canonical Backend `snake_case` `DietType` Mapping

| Frontend (`frontend/src/lib/api.ts`, `options.ts`, PR #85) | Canonical Backend (`backend/app/api_schemas.py`, `health/calorie.py`) |
|---|---|
| `weight-loss` | `weight_loss` |
| `muscle-gain` | `muscle_gain` |
| `maintenance` | `maintenance` |
| `diabetic` | `diabetic_friendly` |
| `heart-healthy` | `heart_healthy` |

---

## 2. Code vs Doc Disagreements (and Which Should Change)

| Area | Doc / Contract Says | Code Says | Which Should Change |
|---|---|---|---|
| **API base path in `main:frontend/src/lib/api.ts`** | Root `/` (e.g., `/profile`, `/menu`) | `main:frontend/src/lib/api.ts` calls `/api/v1/...` (`PR #85` `live.ts` already uses `/`) | **Frontend (`main:frontend/src/lib/api.ts`)** |
| **`DietType` enum values** | `snake_case` (`weight_loss`, `diabetic_friendly`, etc.) | Frontend uses `kebab-case` (`weight-loss`, `diabetic`) | **Frontend** |
| **`ProfileOut.dietType` & `ProfileOut.language`** | Enum-constrained (`DietType`, `Language`) in `openapi.yaml` | `backend/app/api_schemas.py` types both as plain `str` | **Optional code change** (owner: Faiza Malik); keep doc enum-constrained |
| **`POST /events` `occurredAt` & `dishId`** | `422 timezone_aware` and `404 dish_not_found` | Older PR #49/#55 accept naive timestamps and unvalidated `dishId`; canonical Events port implements the agreed validation | **Integrate and verify** `events/canonical-port` after PR #66 (owner: Faiza Malik, `S4-FM-22`) |
| **`POST /logs/fallback` `occurredAt`** | Draft specifies timezone-aware timestamp | Canonical port `FallbackLogIn` uses plain `datetime` rather than `AwareDatetime` | **Open alignment decision** (owner: Faiza Malik); resolve before contract freeze |
| **`BLOCKED` chat wording in PR #79** | Distinct `DANGER` vs `UNAVAILABLE` explanations | `PR #79` `templates.BLOCKED` returns one generic message for both | **Code + tests** in PR #79 (owner: Khansa Farooq) |

---

## 3. Code Follow-Ups (Optional — Proposed Owners)

1. **Add `response_model` to routes lacking one** (`/allergy/check`, `/intake/*`, `/rules`, `/aria/message`, `/aria/proactive`) so `app.openapi()` emits complete response schemas instead of `{}` — *Proposed owner: Khansa Farooq / Faiza Malik*.
2. **Declare `401` / `404` / `409` / `503` responses in FastAPI route decorators (`responses={...}`)** so `app.openapi()` reflects runtime error envelopes from `errors.py` and `HTTPException` — *Proposed owner: Faiza Malik / Khansa Farooq*.
3. **Make `_now_ms()` in `backend/app/routes_profile.py` use `deps.get_now()`** instead of wall-clock `datetime.now(timezone.utc)` so profile `updatedAt` respects test clock overrides — *Proposed owner: Faiza Malik*.
4. **Tighten `ProfileOut.dietType` and `ProfileOut.language` from `str` to `DietType` and `Language`** in `backend/app/api_schemas.py` — *Proposed owner: Faiza Malik*.

---

## 4. Known Issues

- **Circular import on PR #79 (`origin/pr-79`, `feat/aria-proactive-endpoint`) — Owner: Khansa Farooq:**
  Importing `app.aria.service` before `app.main` (or `app.api`) raises `AttributeError: partially initialized module 'app.aria.service' ... has no attribute 'MAX_CARDS'` at `backend/app/api/aria.py:68` (`def _proactive(..., limit=service.MAX_CARDS)`), because `service.py:18` imports `from app.api import deps`, triggering `app/api/__init__.py` -> `app/api/aria.py` before `service.MAX_CARDS` is defined. *(Reported against the pinned PR #79 reference; not fixed or independently retested by this docs-only change.)*
