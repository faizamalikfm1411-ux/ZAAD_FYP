# S4-HB-03 staging and phone verification

## Current evidence (2026-12-12)

Tested source: `b99821e` on `feat/s4-hb-03-marker-config`, PR 71.

| Check | Result |
| --- | --- |
| Published target and matching PDF | GET and HEAD returned 200; cross-origin header `*`; SHA-256 matched the source files. See `s4-hb-03-marker-config.md`. |
| Local production build with the published AR URLs and `VITE_ENABLE_MOCKS=false` | PASS: `npm run build` completed, including PWA service-worker generation. A non-fatal large-chunk warning remains. |
| Built configuration | PASS: both exact published URLs occur in the generated JavaScript; no MSW browser chunk was generated. |
| Frontend tests | PASS: 46 tests across allergen engine (32), onboarding (10), and dish gate (4). |
| Live staging application | NOT RUN: staging HTTPS URL and test-profile access have not been supplied or found in the repository/PR. |
| Physical phone and printed target | NOT RUN: requires a real phone and the matching printed v2 card. |

The repository's CI workflow contains a placeholder check. Green CI alone is not evidence of a frontend staging pass. PR 71 was observed closed; the user requested reopening it as a draft after verification. Do not describe it as merged or accepted.

## Required deployment configuration

Deploy the PR branch, including commit `b99821e` or a descendant, using the team's existing staging deployment. Record the deployed commit and URL. Set these public frontend variables in the build environment before building:

```dotenv
VITE_AR_MARKER_TARGET_URL=https://faizamalikfm1411-ux.github.io/zaad-assets/models/markers/s2-sa-04-v2.mind
VITE_AR_MARKER_CARD_URL=https://faizamalikfm1411-ux.github.io/zaad-assets/models/markers/s2-sa-04-v2-print.pdf
VITE_ENABLE_MOCKS=false
```

Build command: `npm ci` followed by `npm run build` from `frontend/`; output directory: `frontend/dist`. Changing these values requires a rebuild. Backend environment variables alone do not configure the Vite bundle.

The frontend makes same-origin requests to `/api/v1/profile/me`, `/api/v1/profile/complete`, `/api/v1/menu`, `/intake/evaluate`, and `/intake/confirm`. The staging host must route them to the agreed API and provide the agreed authentication. This branch's backend mounts the rules, allergy, and intake routers, but does not expose those profile/menu routes. An authenticated staging integration must be confirmed before claiming an end-to-end pass. Do not enable mocks to conceal failed real API requests.

## Desktop staging checks

1. Open the confirmed staging HTTPS URL in a fresh browser session. Record the deployed commit. Confirm no MSW mock responses or mock service worker controls the session.
2. Verify profile and menu requests return the agreed JSON rather than HTML, redirects to a login page, or 404/401 responses. Use designated test accounts only.
3. Open DevTools Network, disable cache, and clear the request log before each case. A prior SAFE request still visible in the log is not a new DANGER request.
4. Use approved fixtures with known outcomes: SAFE permits the viewer; CAUTION does not create a viewer until acknowledgement; DANGER and missing data do not create a viewer or start new model/marker requests. Compare each with the real Guardian response for that test profile.
5. On an allowed dish, confirm the configured `.mind` HEAD and GET requests succeed and the printable-card link is the matching v2 PDF. Check for CORS, mixed-content, and script-load errors.
6. Repeat with a second test profile and confirm no profile or acknowledgement state leaks. Verify English and Urdu RTL.
7. For the broader calorie flow, record `/intake/today` before and after evaluation. Evaluation alone must not add intake. On a designated test account, explicitly confirm one consumption and verify the expected entry and total. Do not use real customer data for this check.

## Phone test instructions

1. Print the [matching v2 PDF](https://faizamalikfm1411-ux.github.io/zaad-assets/models/markers/s2-sa-04-v2-print.pdf) at 100% scale on matte paper. Keep the complete target visible. The older local v1 PDF is not the matching target.
2. Open the confirmed staging HTTPS app URL in Chrome on Android or Safari on iPhone. Record phone model, OS, browser version, URL, and deployed commit. Ordinary `http://192.168...:5173` is not a valid camera-test setup; camera access requires a secure context. See [MDN secure contexts](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Secure_Contexts).
3. Sign in with the designated test profile. Enter `ZAAD-TABLE-01` in the manual table-code field and tap **Open menu**. This is the code accepted by this PR's current UI. The printed marker's QR is still a placeholder, so manual entry verifies the AR flow but does not establish QR-scan acceptance.
4. Choose a dish with an available model and a known SAFE verdict, then tap **View dish**. Complete the profile form if prompted. Confirm the normal 3D model loads.
5. Tap **Start marker AR**, allow camera access, and point at the printed target in even lighting. Move the phone slowly. Confirm the dish stays anchored to the target, tracking recovers after briefly moving away, and no missing-target error appears.
6. Tap **Stop camera** and verify the camera indicator turns off. Start again, stop again, and switch dishes after stopping. Also check switching dishes while active: the previous camera/scene must be released. Record any failure instead of marking the case passed.
7. With the designated CAUTION fixture, verify AR is blocked until **Acknowledge caution**. With the DANGER fixture, verify neither preview nor AR controls are offered. Repeat in Urdu and check RTL layout and translated status text.
8. If calorie verification is in scope, use **Check calorie budget** first and confirm intake is unchanged. Only on the designated test account, tap **Confirm I ate this** once and verify the saved result.
9. Capture a short screen recording showing the banner, camera start, visible anchored model, and camera stop. Capture SAFE, CAUTION before/after acknowledgement, DANGER, and Urdu screenshots. A camera-start status without an anchored model is not a tracking pass.

The local demo fixtures define no-allergen profiles as SAFE for the burger/pizza, and a dairy-allergic profile as CAUTION for the burger and DANGER for the pizza. These are fixture expectations, not confirmed staging results. Verify staging dish IDs, ingredients, trace data, and profiles before using them as evidence.

## Evidence to attach before review

Record the staging URL, deployed commit, tester, date, phone/browser, test-profile identifiers (no credentials), dish IDs, expected and observed verdicts, target network results, and screenshots/recording. Mark each case PASS, FAIL, or NOT RUN. Keep staging/API blockers and physical-phone evidence separate from the completed asset publication. Reopen PR 71 as a draft after verification, as requested; mark it ready for review only when its required evidence is complete.
