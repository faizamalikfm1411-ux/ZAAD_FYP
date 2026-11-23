# API open questions for the contract freeze (S1-FM-03)



Owner of each question in brackets. Decide each one at the freeze session.

Items 1 to 10 and 13 come from reading Khansa's implementation on branch

origin/feat/s2-kf-10-12-api-and-gate (backend/api/allergy.py, backend/api/intake.py,

backend/health/calorie.py). The other items come from merged plan 6.3.

1. Idempotency: the implementation takes idempotencyKey in the JSON body of /intake/confirm. The original draft proposed an Idempotency-Key header. Which one is final? /events currently proposes an optional header. Decide one rule for the whole API. \[Khansa, Faiza, Hamna]
2. Undo: POST /intake/undo exists in the implementation but not in plan 6.3. Add it to the frozen contract? It is in docs/openapi.yaml marked "proposed". \[all four]
3. Nutrition mapping: the Dish model stores nested snake\_case fields (nutrition.calories\_kcal and others). The calorie engine expects flat fields (calories, protein, fat, sugar, carbs, saturatedFat). The API manifest uses caloriesKcal, proteinG and so on. Who maps between these, and where? Does the API need saturatedFat? \[Khansa, Faiza]
4. Diet thresholds: the numbers in DIET\_THRESHOLDS are placeholders. Who approves them (supervisor or nutrition review)? \[Khansa, supervisors]
5. Timezone: intake uses Asia/Karachi (DAY\_TZ). Confirm as the project timezone. \[Khansa, team]
6. Persistence: the intake store is in memory. When is MongoDB persistence connected, and does it use Faiza's idempotent confirm store (S2-FM-12)? \[Khansa, Faiza]
7. Authentication: the routes use a placeholder dependency (deps.get\_user\_id). Switch to get\_current\_user\_id from PR #10? What is the 401 response? \[Khansa, Faiza]
8. Error format: implemented routes return {"detail": "..."}. The draft proposes {code, message, fieldErrors}, and the plan needs field-level errors for the profile. Add one common error handler, or accept both? Request-validation (422) shapes for /allergy/check and /intake/evaluate, and the 404 for /intake/evaluate, are not established. \[Faiza, Khansa, Hamna]
9. Allergy status: the implementation uses UNAVAILABLE (not DATA\_UNAVAILABLE) and ingredient risk is only DANGER or SAFE. CAUTION appears at dish level through traces. Is that the intended model for the banner states? \[Khansa, Hamna]
10. Allergy response size: matches, traces, reasons, rulesVersion and requiresStaffConfirmation are in the response but were not in the plan. Hamna needs to know which ones the UI must show. \[Hamna, Khansa]
11. Field naming: API uses camelCase, database models use snake\_case. Aliases are added in S2-FM-09. \[Faiza, Hamna]
12. GET /rules is served in snake\_case as stored in shared/rules.json. Frontend reads it as is? \[Hamna, Khansa]
13. Diet types: the calorie engine accepts weight\_loss, muscle\_gain, maintenance, diabetic\_friendly and heart\_healthy. Does the SRS list the same ones? The database schema draft uses a free string. \[Faiza, Khansa]
14. /aria/message timeout: server returns 504 at 3 s, or the client cancels and the server never answers? \[Khansa, Hamna]
15. Nutrition fields and dish categories: match the SRS dish record and FR-MENU-05 exactly. \[Faiza]
16. /logs/fallback: 204 with no body, as drafted. \[Faiza]


