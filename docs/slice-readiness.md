# Vertical slice readiness for Thursday 3 December 2026

**Owner:** Khansa Farooq (integration) | **Checked:** Saturday 28 November 2026
**Slice (plan section 1.3):** QR, sign-in, mandatory profile, one dish in AR, allergen banner, calorie check, running on a real phone.

**Method.** I merged the frontend branches (s1-hm-05, s2-hm-09, s2-hm-13, s2-hm-12, s2-sa-05, s2-sa-11, s2-hm-14) and the TypeScript Guardian (feat/s2-fm-10-ts-dual-runner) into one tree. They merge without conflicts, `tsc` and `vite build` pass, and 71 tests pass. The result is a mock-driven demo, not yet the slice. What is missing:

| # | Slice step | Owner | State today | What is missing | Done when |
|---|---|---|---|---|---|
| 1 | QR or manual code | Hamna | `QrMenuEntry` exists | Needs a phone test on iPhone and Android (camera permission) | Opens the menu from a printed table card |
| 2 | Sign-up and sign-in | Hamna | **No screen.** `features/auth` is empty. | A sign-up and sign-in screen calling `/auth/register` and `/auth/login`; token kept in memory or IndexedDB; sign-out | A new account can sign in on a phone |
| 3 | Mandatory profile | Hamna | `OnboardingForm` exists, but saves through a mock (`/api/v1/profile/complete`) | Save with `PUT /profile` (allergenIds, calorieGoal, dietType, language); route guard back to the requested dish | Profile saved on the real API; returning user skips it |
| 4 | Real API | Hamna, Faiza | **All calls go to mock paths** (`/api/v1/profile/me`, `/api/v1/menu`) with no base URL | An API base URL setting, the real paths (`/menu`, `/profile`), a token header, and a loading state for a 28 s cold start | The menu shows the 3 real test dishes |
| 5 | CORS | Faiza | Not set | `CORS_ORIGINS` with the PWA address only | The browser can call the API |
| 6 | Dish in AR | Sara, Hamna | Panel exists; **`@google/model-viewer` is never imported**, so the model never renders | Import it inside the lazy panel; a real `.glb` for at least one dish | One dish shows in 3D on a phone |
| 7 | Allergen banner | Hamna | Uses `getDishSafety` (tags only). `evaluateDish` is not used anywhere | Switch to `evaluateDish`; add the UNAVAILABLE state and the disclaimer (docs/safety-copy.md); adapt the API dish shape (`allergenIds`, `nutrition.caloriesKcal`, `name.en`) | The three states show correctly for two profiles |
| 8 | Calorie check | Hamna, Khansa | **No screen.** `features/calories` is empty. | A nutrition sheet and "I ate this" with undo, using the TypeScript calorie engine (PR #27), the daily summary | Confirming twice counts once; undo works |
| 9 | Backend for the demo | Faiza | Deployed branch has auth, profile, menu only | Either deploy the Guardian and intake routes (PRs #16, #18, #24) or run the slice with the browser engines for allergen and calorie logic and the API for auth, profile and menu | Decision recorded before Tuesday |
| 10 | Real phone | All | Not done | iPhone and two Android phones | Thursday demo |

## Order of work (suggested)

1. **Mon 30 Nov:** items 5 and 4 (Faiza adds CORS; Hamna sets the API base URL and the real paths).
2. **Tue 1 Dec:** items 2, 3 and 6 (sign-in, profile on the real API, model viewer import).
3. **Wed 2 Dec:** items 7 and 8 (banner on `evaluateDish`, calorie screen), then a full run on a phone.
4. **Thu 3 Dec:** live demo of what runs. Whatever does not run on a phone is not done (plan section 1.3).

## Decision needed from the team

Item 9. The safest choice for Thursday is: the browser runs the allergen and calorie engines (they pass the same 68 cases as the backend), and the API provides auth, profile and menu only. The backend Guardian and intake routes then follow in the next phase.
