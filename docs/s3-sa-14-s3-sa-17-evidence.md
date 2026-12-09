# S3-SA-14 and S3-SA-17 evidence

## S3-SA-14 slice demo

- Phone demo: `frontend/public/ar-demo/index.html`.
- Print card: `frontend/public/ar-demo/marker-card.pdf`, reused from the committed S1-SA-01 framed card. Print at 100% on matte stock.
- Artwork preview: `frontend/public/ar-demo/marker-card.png`.
- Setup and target compile instructions: `frontend/public/ar-demo/README.md`.
- Safety demonstrations: SAFE displays the preview; CAUTION requires acknowledgement; DANGER removes the viewer. The calorie evaluation is read-only. Consumption changes only through the explicitly labelled confirmation control.
- Frontend checks: `npm run build` passed; `npm test` passed, 30 tests.

Physical phone tracking evidence still must be recorded by pointing a real phone at the physically printed card. Do not mark the physical pass criteria complete until that run is observed and its copied test log is attached.

## S3-SA-17 asset audit

The audit update is in `docs/licensing-audit.md`. It records the known marker source, library and font licenses, and marks missing model provenance and target compilation as pending rather than assuming rights or inventing compiled assets.

## Remaining inputs before the slice can run end to end

1. Compile `marker-card.png` with MindAR's target compiler and place the output at `frontend/public/ar-demo/targets.mind`.
2. Supply the actual licensed burger model at `frontend/public/models/burger_classic.glb` and add its source/license record to the audit.
3. Print the card, run on the required phone, and attach the observed scan/tracking log and screenshots.
