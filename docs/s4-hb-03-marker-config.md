# S4-HB-03 marker storage and environment configuration

The S2-SA-04 v2 target and matching print PDF are prepared under `models/markers/` in a checkout of the existing `faizamalikfm1411-ux/zaad-assets` repository. S2-FM-08 storage and hosting are unchanged. The API does not proxy the files.

Published on 2026-12-12 in asset commit `e821770` after repository collaborator access was accepted. Both hosted files returned HTTP 200, with `Access-Control-Allow-Origin: *`, and their downloaded SHA-256 hashes matched the originals. Team permission to publish both files is confirmed. Existing S2-FM-08 storage and hosting were not changed.

| Hosted file | Bytes | Content type | SHA-256 |
| --- | ---: | --- | --- |
| [Marker target](https://faizamalikfm1411-ux.github.io/zaad-assets/models/markers/s2-sa-04-v2.mind) | 870404 | application/octet-stream | `1115f3a61f829a1f0014c8b9d266851b7a15446251ac07786950d34ed9557aa3` |
| [Matching print PDF](https://faizamalikfm1411-ux.github.io/zaad-assets/models/markers/s2-sa-04-v2-print.pdf) | 333090 | application/pdf | `8d4e58cdfb30cefaa165d0907409a592ea5660f59743cbb179fd42a7e576bf0c` |

These checks verify static delivery and file integrity. They do not establish physical phone tracking or staging deployment configuration.

The local production build and 46 frontend tests passed on 2026-12-12 with the published AR URLs and mocks disabled for the build. Live staging and physical phone checks remain outstanding. See [staging and phone verification](s4-hb-03-staging-phone-check.md) for exact setup, observed evidence, and the phone checklist.

Source: Sara Amin's `zaad-ar-test` repository, commit `4031fd15a8ed38abfcd8bbc139b16ead87af5d73`. The target is copied without recompilation. SHA-256: `1115f3a61f829a1f0014c8b9d266851b7a15446251ac07786950d34ed9557aa3` (870404 bytes). Use target index 0 and the matching v2 print card.

## Configuration

The root `.env.example` documents `MODEL_STORAGE_URL`, `AR_MARKER_TARGET_URL`, and `AR_MARKER_CARD_URL`; `backend/app/config.py` reads those environment variables. When running Uvicorn from `backend/`, place its environment file in `backend/.env` or supply process environment variables.

The frontend uses the corresponding public build-time variables in `frontend/.env.example`. From `frontend/`, copy `.env.example` to `.env` if no local configuration exists, then run `npm run dev`. Set the same values in the deployment build environment and rebuild when changing them. Backend environment variables are not automatically sent to the browser.

`MarkerArViewer` uses the configured target for both its availability check and MindAR. Its print link uses the configured matching card URL. Missing or unreachable targets retain the existing screen viewer fallback. The existing SAFE/CAUTION/DANGER gate controls whether the component mounts.

## Scope and remaining evidence

The task card labels this NFR-ARCH-05. In the supplied SRS, NFR-ARCH-05 describes backend statelessness. External static asset delivery keeps the backend stateless, but the task identifier does not itself specify these environment field names.

The source marker's QR still points to a placeholder. Updating that artwork requires recompiling its target. Physical printed-card tracking and QR evidence remain part of the phone demo tasks. The source repo supplies no explicit reuse license beyond the existing team deliverable; provenance is recorded in the asset repository.
