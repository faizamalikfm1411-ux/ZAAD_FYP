# API open questions: Khansa's answers (for the contract freeze, S1-FM-03 / S2-KF-07)
Prepared by Khansa Farooq, 23 Nov 2026. Answers to the questions where Khansa is an owner. Each is a proposal until decided at the freeze session; record the final decision in decision-log.md.

| # | Question | Proposed answer | Needs |
|---|---|---|---|
| 1 | Idempotency: body or header | `Idempotency-Key` header for every mutating POST (`/intake/confirm`, `/intake/undo`, `/events`). Missing key on confirm gives 422. Khansa changes the route. | Faiza, Hamna |
| 2 | Undo endpoint | Add `POST /intake/undo` to the frozen contract (the "I ate this" with undo screen needs it). | All four |
| 3 | Nutrition mapping | The backend maps in one place (`dish_to_engine`, `app/api/deps.py`). API manifest keeps `caloriesKcal`, `proteinG`, etc. Faiza adds `fiber` (required by FR-HLT-01, missing in `Nutrition`) and an optional `saturatedFatG` (heart-healthy flag applies only when present). | Faiza |
| 4 | Diet thresholds | Supervisor or nutrition source approves. Move the numbers into a `dietRules` section of `shared/rules/safety-rules.json` so changes need no code. Deadline: before dish data entry (1 Dec). | Supervisors |
| 5 | Timezone | Asia/Karachi is the project timezone. Each intake entry also stores a UTC timestamp. | Team |
| 6 | Persistence | Done on branch `feat/s2-kf-10-wiring`: MongoDB `intake` collection, one document per user per day. Not atomic yet. S2-FM-12 (Faiza) makes confirm atomic, e.g. unique index on user, day and key, by 30 Nov. | Faiza |
| 7 | Authentication | Switch to `get_current_user_id` (done in the wiring branch). 401 body follows the common error format (item 8). | Faiza |
| 8 | Error format | One format: `{code, message, fieldErrors?}`. One handler for `HTTPException`, one for request validation (422 becomes `fieldErrors` by field name). Do not accept two formats. | Faiza, Hamna |
| 9 | Allergy status model | Intended: API says `UNAVAILABLE` (UI label "Data unavailable"); ingredient risk is DANGER or SAFE; CAUTION is dish-level. | Hamna |
| 10 | Allergy response fields the UI shows | `status`, `blocked` choose the banner; `requiresStaffConfirmation` shows the staff line; `ingredients[]` highlights; `matches` names the allergen (translated by ID); `traces` names the trace type; `reasons` picks the UNAVAILABLE message; `rulesVersion` is not shown (logs and parity only). | Hamna |
| 12 | `GET /rules` format | Serve `shared/rules/safety-rules.json` exactly as stored (camelCase); the frontend reads it as is. Keep one rules file; drop the duplicate `shared/rules.json` skeleton. | Faiza, Hamna |
| 13 | Diet types | SRS Table 4.7 lists the same five: weight_loss, muscle_gain, maintenance, diabetic_friendly, heart_healthy. Make `diet_type` an enum in the schema. | Faiza |
| 14 | `/aria/message` timeout | Server cancels the LLM at 3 s and returns HTTP 200 with the rule-based fallback reply (`source: "fallback"`) and logs it; not 504. The client aborts at 3.5 s as a backstop and uses the local fallback if offline. | Hamna |

Items settled quickly: 1, 2, 5, 7, 8, 13. Need discussion: 3, 14. Need a supervisor: 4.
