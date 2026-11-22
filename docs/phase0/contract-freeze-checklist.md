# API contract freeze checklist (Phase 0 gate, S2-KF-07)
Plan target: contract frozen Sun 15 Nov (overdue). Changing it afterwards needs all four owners to agree.

**Before the meeting**
- [ ] OpenAPI file from S1-FM-03 lists every plan 6.3 endpoint: /auth/register, /auth/login, GET/PUT /profile, GET /menu, GET /dishes/{id}, GET /rules, POST /allergy/check, POST /intake/evaluate, POST /intake/confirm, GET /intake/today, POST /events, POST /aria/message, GET /recommendations, POST /logs/fallback
- [ ] Added by Khansa, to approve: POST /intake/undo (needed for "I ate this" with undo)
- [ ] Response shape of /allergy/check: status, blocked, requiresStaffConfirmation, reasons, matches, traces, per-ingredient risk, rulesVersion (see backend/api/allergy.py)
- [ ] Four statuses everywhere: SAFE, CAUTION, DANGER, UNAVAILABLE
- [ ] Dish record includes: ingredients, allergen ids, trace flags `{allergenId, flag}`, nutrition, `updatedAt`
- [ ] Profile includes: allergens (ids), dailyCalorieGoal (required, no default), dietType (5 values), language
- [ ] /intake/confirm needs an `idempotencyKey`; repeat gives `applied: false`

**In the meeting (all four owners)**
- [ ] Faiza, Hamna, Sara and Khansa agree each endpoint
- [ ] Open questions answered: empty allergy list = no allergies? staleness limit in days? Google sign-in?
- [ ] Faiza tags the OpenAPI file `contract-v1-frozen` in git
- [ ] Hamna regenerates MSW mocks from the frozen file

**After**
- [ ] Record the date and attendees in decision-log.md
- [ ] ClickUp: S2-KF-07 evidence = tag link + slide + dish list
