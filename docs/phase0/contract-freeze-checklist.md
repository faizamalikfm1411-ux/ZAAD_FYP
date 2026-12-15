# API Contract Freeze Checklist (Phase 0 Gate, S2-KF-07)

Updated against recorded alignment decisions (`2026-12-15`) and `integration/canonical-backend` / `origin/pr-79`. Original plan target: 15 November (overdue).

The contract remains a draft. A checked item below means the requirement is documented or supported by identified branch evidence; it does not imply that the relevant implementation is merged into main or deployed. PR #66 is unmerged. Changes after the freeze require all four owners to agree.

**Documented or supported by branch evidence (not final freeze approval)**
- [x] `docs/openapi.yaml` updated for canonical `/` routes: `/health`, `/health/db`, `/auth/register`, `/auth/login`, `GET/PUT /profile`, `GET /menu`, `GET /dishes/{dish_id}`, `GET /rules`, `POST /allergy/check`, `POST /intake/evaluate`, `POST /intake/confirm`, `GET /intake/today`, `POST /intake/undo`, `POST /events`, `POST /aria/message`, `GET /aria/proactive` (`PR #79`, superseding deprecated `GET /recommendations`), `POST /logs/fallback`, with `503 rules_unavailable` where applicable and `x-implementation-status` on every operation.
- [x] `POST /intake/undo` implemented and verified (`test_intake_api.py`, `test_two_profile_staging_flow.py`, `verify_staging.ps1`); included in `docs/openapi.yaml`.
- [x] Response shape of `/allergy/check`: `status`, `blocked`, `requiresStaffConfirmation`, `reasons`, `matches`, `traces`, per-ingredient `ingredients`, `rulesVersion` (`backend/app/api/allergy.py`, `test_allergy_api.py`).
- [x] Four statuses everywhere: `SAFE`, `CAUTION`, `DANGER`, `UNAVAILABLE` (`shared/rules/safety-rules.json` v0.5.0).
- [x] Dish record includes: `ingredients`, `ingredientsUr`, `allergenIds`, `traceFlags`, `nutrition` (`caloriesKcal`, `proteinG`, `carbsG`, `fatG`, `fiberG`, `sugarG`), `updatedAt`.
- [x] Profile includes: `allergenIds`, `calorieGoal` (required, no default), `dietType` (`weight_loss`, `muscle_gain`, `maintenance`, `diabetic_friendly`, `heart_healthy`), `language` (`en`, `ur`).
- [x] `/intake/confirm` uses JSON `idempotencyKey`; repeat returns `applied: false` (offline test evidence; live staging verification is tracked separately).
- [x] `POST /events` contract agreed (Decision 2): timezone-naive `occurredAt` -> `422 timezone_aware`; unknown/non-live `dishId` -> `404 dish_not_found`; `Idempotency-Key` header duplicate -> `202 {"stored": false}`.

**Open Items (owners retained from the earlier contract draft)**
- [ ] **`GET /rules` formal freeze & frontend consumption:** Served unauthenticated as `shared/rules/safety-rules.json` camelCase (`503 rules_unavailable` when broken); confirm whether browser consumes `/rules` directly vs bundled copy — **Owner: Khansa Farooq, Hamna Mushtaq**
- [ ] **`POST /intake/undo` formal Phase 0 sign-off:** Implemented and documented, awaiting final 4-owner freeze tag — **Owner: All four (Khansa, Faiza, Hamna, Sara)**
- [ ] **Provisional / placeholder constants sign-off:** `DIET_THRESHOLDS` (`calorie.py`), `DISH_MAX_AGE_DAYS = 30` (`deps.py`, register #26), `DAY_TZ = Asia/Karachi`, and `ranking.py` daypart/hunger weights marked **provisional** — **Owner: Khansa Farooq + supervisors**
- [ ] **Memory store choice (`MEMORY_STORE`):** `"mongo"` (Render default) vs `"chroma"` (`CHROMA_PATH`) in PR #65 — **Owner: Khansa Farooq**
- [ ] **Optional dish/nutrition fields (`spiceLevel` and `saturatedFat`):** Used by `recommend/ranking.py` (`spiceLevel`) and `health/calorie.py` (`saturatedFat` for `heart_healthy`) but not yet in `DishOut` / `NutritionOut` in `api_schemas.py` — **Owner: Faiza Malik, Khansa Farooq**
- [ ] **Frontend `DietType` alignment:** Frontend (`api.ts`, `options.ts`, PR #85) uses kebab-case (`weight-loss`, `diabetic`) vs canonical `snake_case` (`weight_loss`, `diabetic_friendly`) — **Owner: Hamna Mushtaq, Faiza Malik**
- [ ] **PR #79 circular-import bug:** Importing `app.aria.service` before `app.main` fails at `backend/app/api/aria.py:68` — **Owner: Khansa Farooq**
- [ ] **Remaining Phase 0 questions:** Explicitly confirm that an empty allergy list means no declared allergies, the staleness threshold, and Google sign-in scope. — **Owner: All four**
- [ ] **Events validation:** Implement and test the agreed timezone-aware timestamp and live-dish checks; current Events PRs do not fulfill the updated contract. — **Owner: Faiza Malik**
- [ ] **Formal four-owner sign-off:** Faiza, Hamna, Sara and Khansa approve the final contract and each endpoint before the freeze. Record any outstanding decisions.
- [ ] **Contract freeze tag & MSW regeneration:** Tag `contract-v1-frozen` only after open items close and all four owners approve, then regenerate MSW mocks from `docs/openapi.yaml` — **Owner: Faiza Malik (tag), Hamna Mushtaq (MSW)**

**After formal sign-off**
- [ ] Record the meeting date and attendees in the decision log.
- [ ] Attach the freeze tag link, slide and dish list as S2-KF-07 evidence in ClickUp.
