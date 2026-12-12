# S3-SA-14 and S3-SA-17 evidence

## S3-SA-14 slice demo

- Phone demo: the integrated React dish screen, opened from the main app menu.
- Print card: use the configured v2 print link in the viewer using the published S4-HB-03 assets. The local v1 card is historical artwork and does not match the v2 target. Print at 100% on matte stock.
- Artwork preview: `frontend/public/ar-demo/marker-card.png`.
- Setup and target compile instructions: `frontend/public/ar-demo/README.md`.
- Safety demonstrations: the React screen uses the shared rules contract. SAFE displays the preview; CAUTION requires acknowledgement; DANGER and unavailable data block the viewer. The calorie evaluation is read-only. Consumption changes only through the explicitly labelled confirmation control.
- Frontend checks: `npx oxlint src` passed previously. On 2026-12-12, `npm test` passed all 46 tests and `npm run build` completed with the published AR URLs and mocks disabled, including PWA generation. This resolves the earlier local build failure. Live staging remains unverified; see `docs/s4-hb-03-staging-phone-check.md`.

Physical phone tracking evidence still must be recorded by pointing a real phone at the physically printed card. Do not mark the physical pass criteria complete until that run is observed and its copied test log is attached.

## S3-SA-17 asset audit

The audit update is in `docs/licensing-audit.md`. It records the known marker source, library and font licenses, and missing model provenance. S4-HB-03 published Sara's compiled v2 target and matching PDF on 2026-12-12. Both hosted files returned HTTP 200 with matching source hashes and cross-origin access enabled.

## Remaining inputs before the slice can run end to end

1. Configure the published v2 target and matching card environment URLs as described in `docs/s4-hb-03-marker-config.md`.
2. Confirm the source, license, and attribution terms for `burger_classic.glb` and `pizza_pepperoni.glb` in `frontend/public/models/README.md` and the asset audit.
3. Replace the marker QR placeholder with the approved deployment URL, or use the manual table code for the demo.
4. Print the card, run on the required phone, and attach the observed scan/tracking log and screenshots.
