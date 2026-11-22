# Guardian parity review (S2-KF-11)
Reviewer: Khansa Farooq | Reviewed: `s2-hm-10-typescript-safety-mirror` as of 22 Nov 2026 | Against: Python engine + 60 shared cases (`shared/rules/test-cases/cases.json`)

## Result
Hamna's current mirror agrees with the Python engine on **30 of 60** cases. It returns **SAFE where a warning is required in 24 cases** and crashes on 1. That is the failure the dual-engine CI exists to catch (NFR-ARCH-01/02). A replacement mirror that matches Python exactly (60/60, and identical on 3,000 random inputs) is provided in `guardian.ts`.

## Fix list for Hamna (in priority order)
| # | Problem in current mirror | Evidence (case) | Fix |
|---|---|---|---|
| 1 | Uses its own `frontend/src/data/rules.json`, not the shared rules. Hidden names exist for only 5 allergens, so e.g. paneer, maida, mayonnaise, anchovy, shrimp, whey, prawn paste, sodium metabisulfite all return SAFE | C04 C06 C07 C11 C12 C13 C48 C49 C50 | Delete the copy. Load `shared/rules/safety-rules.json` (Vite alias or copy at build). Never hand-copy rules |
| 2 | Allergen IDs differ (`peanuts`, mock diet `halal`). Unknown IDs are silently ignored, giving SAFE | C28 C37 | Use the 10 IDs from the shared rules. An unknown ID must give UNAVAILABLE |
| 3 | Missing, stale or unverified dish data can give SAFE; non-string ingredient throws | C25 C26 C30 C56 C59 | Use `evaluateDish` in `guardian.ts`: no input can throw and no bad data gives SAFE |
| 4 | Trace handling: looks for "may contain" words inside ingredient text; not tied to the user's allergen; no structured trace flags | C21 C22 C51 C52 C53 C54 | Use `traces: [{allergenId, flag}]` with the 4 flags from the shared rules |
| 5 | Substring matching: "doughnuts" matches nuts, "butternut" matches butter | C17 C41 | Whole-word matching (done in `guardian.ts`) |
| 6 | Case, spacing and multi-word names: "PANEER  tikka", "egg wash", "egg-free mayonnaise" missed | C15 C18 C43 | Normalise like Python (done in `guardian.ts`) |
| 7 | Urdu: matched only a few hard-coded words; "تلی ہوئی مچھلی" (fried fish) wrongly flags sesame | C33 | Match Urdu names from the shared rules by whole token |
| 8 | Empty allergy list returns DATA_UNAVAILABLE | C01 | Decision needed (register #12): Python treats [] as "no allergies declared" = SAFE |
| 9 | Verdict string `DATA_UNAVAILABLE` | all UNAVAILABLE cases | Use `UNAVAILABLE` (as in the shared rules) or agree one name; the UI must handle four states |
| 10 | Mock data (`mocks/data.ts`) uses `peanuts` and `halal` | n/a | Align mocks to the shared IDs and the 5 diet types |

Cases C21/22/25/26/51-54 test fields her API never had (structured traces, dataStatus); they fail by design until the new input shape is adopted.

## How to adopt
1. Copy `guardian.ts` and `guardian.parity.test.ts` into `frontend/src/safety/allergen-engine/`.
2. Make the shared rules reachable from the frontend (repo `shared/` folder).
3. Replace calls to `evaluateAllergens` with `evaluateDish(dish, profile, rules)` and show the `status`, `blocked`, `requiresStaffConfirmation` fields.
4. Run `npm test` in `frontend/`: 60 parity tests must pass. Delete the old `index.ts` / `rules.json`.

## Known gaps (not parity problems)
Peanut not covered (register #2). "Soybean" is not in the rules (register #21). Python and TypeScript both share these.
