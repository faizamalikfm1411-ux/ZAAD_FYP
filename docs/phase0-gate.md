# Phase 0 Gate (S2-KF-07)

**Task:** S2-KF-07 Phase 0 gate: contract freeze, four-verdict slide, dish list
**Prepared by:** Khansa Farooq (Team Lead) | **Reviewer:** Faiza Malik
**Plan reference:** Merged Development Plan v2.0, Section 4 (Phase 0 exit gate: four verdicts on one slide; contract frozen; stack in the decision log)

> Rule for this file: a verdict is filled in only when a test result exists. Nothing here is claimed without evidence. PENDING means the test is not recorded yet.

## 1. Four verdicts (one slide)

| # | Spike | Task | Owner | Verdict | Evidence link | Consequence if it fails |
|---|---|---|---|---|---|---|
| 1 | MindAR marker on 2 to 3 phones | S1-SA-02 | Sara Amin | PARTIAL: PASS on 1 Android (Realme, Chrome) with the card on a screen, 3 distances plus tilt, 54 to 56 FPS, first found 3.2 s. Printed card, second Android and iPhone not yet tested | `docs/evidence/S1-SA-02/summary.md` | Mode 1 is the guaranteed path (SRS 4.3, UC-03 A1); extra tuning in W16 |
| 2 | Urdu voice (ur-PK) | S1-HM-07, scored by S1-KF-06 | Hamna Mushtaq, Khansa Farooq | PENDING (scoring sheet and script ready on `docs/s2-registers-and-urdu-voice`) | | Urdu text and touch plus English voice, one-time notice (FR-VCE-08) |
| 3 | LLM latency, 30 calls (20 en, 10 ur), median and p95 vs 3 s | S1-KF-02 | Khansa Farooq | PASS with conditions: median 0.573 s, p95 0.842 s, slowest 2.346 s, 0 of 30 over 3 s | `docs/evidence/S1-KF-02/summary.md` | Rule-based fallback stays required; repeat with a bigger Urdu sample and measure from a phone |
| 4 | Model pipeline on 2 dishes, load time and size | S1-SA-03 | Sara Amin | PENDING | | Size budget 2 to 3 MB, poster image, preload top recommendation |

Verdict values: PASS, PARTIAL, FAIL. Add the device, browser, build and date for each.

## 2. Contract freeze checklist

- [ ] `docs/openapi.yaml` lists every endpoint in Plan Section 6.3: `/auth/register`, `/auth/login`, `/profile`, `/menu`, `/dishes/{id}`, `/rules`, `/allergy/check`, `/intake/evaluate`, `/intake/confirm`, `/intake/today`, `/events`, `/aria/message`, `/recommendations`, `/logs/fallback`
- [ ] `/intake/undo` is in the OpenAPI file but not in Plan 6.3: record it as an accepted addition (needed for "I ate this" undo, FR-HLT-06)
- [ ] Open questions answered (`docs/api-open-questions-answers.md`)
- [ ] All four owners agreed (Khansa, Sara, Hamna, Faiza): name and date each
- [ ] Freeze date recorded (plan: Sun 15 Nov 2026)
- [ ] Any change after freeze needs all four owners to agree

## 3. Dish list (20 dishes, SRS 4.2)

The repo has only 3 test dishes (`backend/seed/dishes.test.json`). The real 20 are not chosen in any file I could find, so none are invented here. Fill this table once the team picks them. Each member owns 5.

| # | Dish | Category (Pakistani Food, Fast Food, Desserts) | Owner | Model (.glb) | Urdu name | Allergen flags | Nutrition | Checklist passed |
|---|---|---|---|---|---|---|---|---|
| 1 to 20 | TBD | | | | | | | |

Open SRS issue to settle before choosing: the stretch menu category split differs between SRS 1.1 and Appendix D.

## 4. Gate decision

Gate passes only when: four verdicts recorded, contract frozen with four agreements, stack decisions in the decision log updated from Provisional to Final or changed with a reason.
