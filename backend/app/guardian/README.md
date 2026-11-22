# Allergy Guardian (Python reference engine)

`evaluate_dish(dish, profile, rules) -> result`. Deterministic, standard library only, no LLM (FR-ALG-08).
Rules come from `shared/rules/safety-rules.json`. Shared test cases: `shared/rules/test-cases/cases.json` (30 now, 60 in week 4).
The TypeScript mirror must pass the same cases.

Verdict precedence: DANGER > UNAVAILABLE > CAUTION > SAFE. Missing, stale, unverified or malformed data is UNAVAILABLE, never SAFE.
Known conservative behaviour: a name inside a compound ingredient still matches (e.g. "peanut butter" flags dairy via "butter").

Run: `pip install -r shared/rules/requirements-dev.txt && pytest backend shared/rules -q`

## API
`backend/api/` holds `POST /allergy/check` and the `/intake/*` routes. They use dependencies in `backend/api/deps.py`
(dish store, profile store, user id) that Faiza's backend overrides. Tests use fake stores: `pytest backend -q`.
