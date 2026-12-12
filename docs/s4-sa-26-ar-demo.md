# ZAAD Sprint 4 AR demo | S4-SA-26

Hamna Mushtaq · Reviewer Sara Amin · 12 December 2026 · Evidence pending

**Demo candidate only.** Both files pass glTF validation. Formal handoff remains pending. No phone pass is claimed. S4-SA-25 requires the S4-SA-23 print findings and S4-SA-24 device findings to be fixed or accepted by Khansa for P1/P2. Those logs and sign-off were unavailable.

## Section 12 of the AR and 3D Working Agreement v2

Dates below record inspection, not team approval. Open rows identify decisions still needed.

| Item | Observed value or open decision | Owner | Date |
|---|---|---|---|
| Framework and model storage | React 19.3.1, Vite. GitHub Pages zaad-assets hosts marker and PDF. Demo GLBs ship in frontend/public/models. | Khansa | 2026-12-12 |
| Blender | Open. Confirm shared authoring version from export workstation. | Faiza | 2026-12-12 |
| glTF-Transform | Open. Export version absent from GLB metadata. | Faiza | 2026-12-12 |
| toktx | Open. No working export test supplied. | Faiza | 2026-12-12 |
| Geometry compression | Neither Draco nor Meshopt declared in these GLBs. Production choice open. | Faiza and Hamna | 2026-12-12 |
| Largest texture | 512 × 512 JPEG for both samples. Team ceiling open. | Faiza | 2026-12-12 |
| Triangle budget | 7,492 burger and 4,160 pizza observed. Budget open. | Faiza | 2026-12-12 |
| File budget | Both below proposed 2 to 3 MB. Approval open. | Khansa | 2026-12-12 |
| Thumbnail and poster sizes | Demo uses the 192 px app icon. Dish-specific exports needed. | Faiza | 2026-12-12 |
| Shared folder | [Marker storage](https://github.com/faizamalikfm1411-ux/zaad-assets/tree/main/models/markers) and [demo models](../frontend/public/models/). Authoring folder unconfirmed. | Faiza | 2026-12-12 |
| Test phones | Need two Android phones and one iPhone, exact OS/browser versions and reference phone designation. | Faiza | 2026-12-12 |
| Five matrix dishes | Burger and pizza available. Confirm final five and supply remaining files. | Faiza | 2026-12-12 |
| Viewer versions | Lockfile model-viewer 4.0.0 and Three.js 0.169.0. CDN MindAR 1.2.5 with A-Frame 1.5.0. | Hamna | 2026-12-12 |
| Marker axes | Target 0, position and rotation 0 0 0. Physical orientation unmeasured. | Hamna | 2026-12-12 |
| Mode 2 scale | Uniform 0.25. Check physical size on card. | Hamna | 2026-12-12 |
| Zoom | Mode 1 buttons set 25° and 45° field of view. No custom Mode 2 zoom. | Hamna | 2026-12-12 |
| Print size | A6 105 × 148 mm, 3 mm bleed, actual size. Ruler check pending. | Hamna | 2026-12-12 |
| Table QR | v2 QR is a placeholder. Use manual ZAAD-TABLE-01. Recompile target if artwork changes. | Hamna and Khansa | 2026-12-12 |
| Marker wait | Proposed 10 seconds after arReady or targetLost. Scene load has a separate 15 second limit. | Hamna | 2026-12-12 |
| Ingredient highlights | Separate ingredient list. Highlight overlay versus mesh mapping open. | Khansa | 2026-12-12 |
| Tap, double tap, long press | Nutrition, highlights and voice gesture ownership open. Use visible controls. | Khansa | 2026-12-12 |

## Section 9 status ladder and evidence

Khronos glTF Validator 2.0.0-dev.3.10, all issues enabled. Both GLBs pass with zero errors and zero warnings. Repaired 131 burger and 34 pizza non-unit normals using normalized averages from coincident vertices or normalization of the original nonzero vector. A byte comparison against 8b8c6ae confirmed only invalid normals changed. The locally served files matched the SHA-256 hashes in the reports. Check lighting and seams on device.

| Asset | Delivered | Mode 1 passed | Mode 2 passed | Model-complete |
|---|---|---|---|---|
| [Classic Burger](s4-sa-26-burger_classic.json), 268,984 bytes | Validator passed, handoff pending | Unmeasured | Unmeasured | No |
| [Pepperoni Pizza](s4-sa-26-pizza_pepperoni.json), 181,840 bytes | Validator passed, handoff pending | Unmeasured | Unmeasured | No |

Both still need handoff notes, [source and licence evidence](../frontend/public/models/README.md), posters, thumbnails, admin validation and manifest fields. Live menu approval is separate (FR-MENU-16).

## Android USB option for local testing

Start the [team demo](team-integration.md) on the laptop. On a trusted computer, connect an Android phone with USB debugging enabled and authorize the computer. In desktop Chrome open chrome://inspect/#devices, enable USB discovery and open Port forwarding. Forward device port 5173 to localhost:5173 and device port 8012 to 127.0.0.1:8012. Enable forwarding. Open http://localhost:5173 in Android Chrome, keeping the USB cable connected. Use synthetic data only. Follow steps 2 to 6 with the card from step 1. Disable forwarding and USB debugging after testing.

## Phone rehearsal

1. Use an HTTPS build with the matching [v2 target](https://faizamalikfm1411-ux.github.io/zaad-assets/models/markers/s2-sa-04-v2.mind) and [print card](https://faizamalikfm1411-ux.github.io/zaad-assets/models/markers/s2-sa-04-v2-print.pdf). Print at 100%. Use a reachable HTTPS API with the PWA origin allowed. Team mode points to the laptop loopback and cannot serve a separate phone as configured.
2. With synthetic data, sign in, enter ZAAD-TABLE-01, select pizza and complete a no-allergy profile. Verify SAFE, rotate and zoom in Mode 1. Record first visible model time. Camera permission should only appear when starting AR from this manual path.
3. Start Mode 2, allow camera, frame the whole card on a flat surface. Capture the marker-found message and upright, stable dish while moving the phone. Cover briefly, uncover and verify reacquisition. A camera feed alone does not prove tracking.
4. Cover continuously for 10 seconds. Verify camera indicator turns off, the fallback message appears and Mode 1 still rotates. Retry, stop manually, then repeat with permission denied. Repeat in Urdu and with burger.
5. Use a dairy profile. Pizza must block both viewers with zero GLB requests. Burger requires CAUTION acknowledgement. Check unavailable safety data also blocks both modes.
6. Attach a recording, screenshots and network evidence. For each device/model record build, OS/browser, network, five or more raw loads, median, range, tracking rating, forced failures and defect IDs in AR-3D-test-log. Include mobile data and Wi-Fi. Target ≤2 s, fail above 3 s. Obtain S4-SA-25 disposition before submission.

## Checks and limits

From frontend run `npm test`, `npm run build -- --mode team` and `npm run lint`. 49 tests passed, including four viewer gate tests and three simulated marker-event tests. Build passed with a bundle-size warning. Lint reported one QR cleanup warning. These tests do not exercise camera hardware or prove network suppression.

The marker timer starts on tracker readiness. A stalled permission prompt or library load can still delay startup. Mode 1 has an error poster but no enforced three-second deadline. CDN access, camera support and physical tracking remain device dependencies.
