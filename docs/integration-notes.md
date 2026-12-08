# Backend Integration Notes (Guardian + Atomic Intake + Staging)

## Connected on this branch (`feat/s2-fm-12-staging-intake-integration`)
- **Auth, Profile, Menu, Dishes:** `POST /auth/register`, `POST /auth/login`, `GET/PUT /profile` (validating allergen IDs against `shared/rules/safety-rules.json` v0.4.0), `GET /menu`, `GET /dishes/{id}`.
- **Allergy Guardian (`POST /allergy/check`):** Wired to production dish/profile stores and JWT auth (`get_current_user_id`), using `shared/rules/safety-rules.json` v0.4.0 (peanut + tree-nut coverage merged on `main`).
  - Flat `trace_flags` (`shared_fryer`, `shared_utensils`, `shared_kitchen`, `may_contain_traces`) expand conservatively across the customer's declared allergens -> `CAUTION` with `requiresStaffConfirmation: true` (SRS `FR-ALG-05`, matching `main` register #37 and `S3-KF-13`). Unknown trace flags fail closed to `UNAVAILABLE`.
  - Missing/incomplete profiles, draft dishes, stale dishes (`> 30 days`), missing ingredients, and malformed records fail closed to `UNAVAILABLE` (never `SAFE`); missing rules file returns HTTP `503 rules_unavailable`.
- **Calorie / Intake (`POST /intake/evaluate`, `POST /intake/confirm`, `POST /intake/undo`, `GET /intake/today`):** Mounted and backed by atomic `MongoIntakeStore` (`S2-FM-12`, SRS `FR-HLT-06`), with unique index `intake.(user_id, day)` created in `stores.ensure_indexes()` during FastAPI lifespan startup.
- **CORS (`S2-FM-08`):** Single `CORSMiddleware` reading `CORS_ORIGINS` from environment (`app.config.settings`), plus single `/health` and `/health/db` routes.

## Open decisions
- Confirm whether the 30-day live-dish verification window (`DISH_MAX_AGE_DAYS = 30`) is the final agreed policy.
- Reconcile the backend folder layout between `main` (`backend/app/api`) and this production layout (`backend/api`, `backend/guardian`, `backend/health`) when merging PR #41 / this branch to `main`.

## Render staging deployment & handoff checklist for `S3-KF-13` (manual — Faiza)
1. **Push branch & update `deploy/staging` (or point Render `zaad-api` to this branch):**
   - Verify Render has `MONGODB_URI`, `MONGODB_DB=zaad`, `JWT_SECRET`, and `CORS_ORIGINS` set.
   - Confirm `shared/rules/safety-rules.json` is reachable from `backend/` on Render (Render clones the full repo even when Root Directory is `backend`).
2. **Seed synthetic staging test dishes (ONLY against staging Atlas, never real customer data):**
   ```powershell
   cd backend
   python -m scripts.seed_dishes --file seed/dishes.staging-test.json --dry-run
   # After confirming DRY RUN OK and checking MONGODB_URI points to staging only:
   python -m scripts.seed_dishes --file seed/dishes.staging-test.json
   ```
3. **Smoke-check live staging before pinging Khansa:**
   - `GET https://zaad-api.onrender.com/health` -> `{"status":"ok"}`
   - `GET https://zaad-api.onrender.com/health/db` -> `{"db":"ok"}`
   - Verify `/allergy/check` and `/intake/today` return `401` without a token (proving both routers are mounted and auth-gated).
