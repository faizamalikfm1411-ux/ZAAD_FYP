# API contract against the implementation (S2-KF-10 / S2-KF-07 contract freeze)

Checked `docs/openapi.yaml` (s1-fm-03-api-contract) against `feat/s2-kf-10-wiring` and `shared/rules/safety-rules.json` v0.5.0.
Do not freeze the contract until the "Fixed in this PR" items are merged and the "Decide" items are answered. A frozen wrong example gets copied into the frontend mocks (MSW) and the frontend then disagrees with the backend.

## Fixed in this PR (examples and the Rules schema only, no endpoint changes)

| Where | Contract said | Implementation and rules file say |
|---|---|---|
| Allergen ids in examples (profile, dish, allergy check) | `milk`, `peanut` | `dairy`, `nuts` (decision 12: peanuts are under `nuts`). An id the rules do not know makes the Guardian answer UNAVAILABLE. |
| `GET /rules` shape | `schema_version`, `diet_rules`, `hidden_names` | `schemaVersion`, `rulesVersion`, `dietTypes`, `hiddenNames`, plus `matching`, `riskRules`, `traceFlags` |
| `/allergy/check` example | `rulesVersion: 0.1.0`, `reasons` as sentences | `rulesVersion: 0.5.0`, `reasons` are codes (for example `stale_data`), empty on a plain DANGER |

## Decide (all four owners)

1. **`GET /rules` is not implemented** (it is marked `proposed`; no route in `backend/app`). Either Faiza adds it, or the browser keeps using its bundled copy and the endpoint is dropped from the freeze.
2. **Field names.** The API uses camelCase (`allergenIds`, `calorieGoal`, `caloriesKcal`). Faiza's models use snake_case (`allergen_ids`, `calorie_goal`, `calories_kcal`), and the Guardian engine reads `allergens`, `dailyCalorieGoal`, `calories`. The adapters in `deps.py` map them. Confirm the contract names are final, because the frontend builds on them.
3. **`/intake/undo`** is in the contract but not in plan 6.3. Accept it as an addition (needed for FR-HLT-06).
4. **Auth errors.** The contract still says the 401 and validation error shapes are "TBD".
