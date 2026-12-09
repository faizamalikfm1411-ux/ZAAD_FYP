# S3-SA-14 and S3-SA-17 evidence

## S3-SA-14 slice demo

- Phone demo: the integrated React dish screen, opened from the main app menu.
- Print card: `frontend/public/ar-demo/marker-card.pdf`, reused from the committed S1-SA-01 framed card. Print at 100% on matte stock.
- Artwork preview: `frontend/public/ar-demo/marker-card.png`.
- Setup and target compile instructions: `frontend/public/ar-demo/README.md`.
- Safety demonstrations: the React screen uses the shared rules contract. SAFE displays the preview; CAUTION requires acknowledgement; DANGER and unavailable data block the viewer. The calorie evaluation is read-only. Consumption changes only through the explicitly labelled confirmation control.
- Frontend checks: `npx oxlint src` and `npm test` passed. The suite reports 46 passing tests. TypeScript compilation passed during `npm run build`, but Vite/Rolldown and PWA generation then failed with an environment out-of-memory error, so a completed production build is still pending.

Physical phone tracking evidence still must be recorded by pointing a real phone at the physically printed card. Do not mark the physical pass criteria complete until that run is observed and its copied test log is attached.

## S3-SA-17 asset audit

The audit update is in `docs/licensing-audit.md`. It records the known marker source, library and font licenses, and marks missing model provenance and target compilation as pending rather than assuming rights or inventing compiled assets.

## Remaining inputs before the slice can run end to end

1. Compile `marker-card.png` with MindAR's target compiler and place the output at `frontend/public/ar-demo/targets.mind`.
2. Confirm the source, license, and attribution terms for `burger_classic.glb` and `pizza_pepperoni.glb` in `frontend/public/models/README.md` and the asset audit.
3. Replace the marker QR placeholder with the approved deployment URL, or use the manual table code for the demo.
4. Print the card, run on the required phone, and attach the observed scan/tracking log and screenshots.
