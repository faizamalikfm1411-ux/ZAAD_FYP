# S4-HB-03 marker storage and environment configuration

The S2-SA-04 v2 target and matching print PDF are prepared under `models/markers/` in a checkout of the existing `faizamalikfm1411-ux/zaad-assets` repository. S2-FM-08 storage and hosting are unchanged. The API does not proxy the files.

Publication is pending: asset commit `e821770` is local. GitHub rejected its push with HTTP 403 because the signed-in account `Hamna-21` lacks write permission to `zaad-assets`. The user confirmed team permission to publish both files. The configured URLs are intended destinations, not verified live resources. An owner must grant repository write access or publish the prepared asset commit, then verify the URLs after the existing Pages deployment completes.

Source: Sara Amin's `zaad-ar-test` repository, commit `4031fd15a8ed38abfcd8bbc139b16ead87af5d73`. The target is copied without recompilation. SHA-256: `1115f3a61f829a1f0014c8b9d266851b7a15446251ac07786950d34ed9557aa3` (870404 bytes). Use target index 0 and the matching v2 print card.

## Configuration

The root `.env.example` documents `MODEL_STORAGE_URL`, `AR_MARKER_TARGET_URL`, and `AR_MARKER_CARD_URL`; `backend/app/config.py` reads those environment variables. When running Uvicorn from `backend/`, place its environment file in `backend/.env` or supply process environment variables.

The frontend uses the corresponding public build-time variables in `frontend/.env.example`. From `frontend/`, copy `.env.example` to `.env` if no local configuration exists, then run `npm run dev`. Set the same values in the deployment build environment and rebuild when changing them. Backend environment variables are not automatically sent to the browser.

`MarkerArViewer` uses the configured target for both its availability check and MindAR. Its print link uses the configured matching card URL. Missing or unreachable targets retain the existing screen viewer fallback. The existing SAFE/CAUTION/DANGER gate controls whether the component mounts.

## Scope and remaining evidence

The task card labels this NFR-ARCH-05. In the supplied SRS, NFR-ARCH-05 describes backend statelessness. External static asset delivery keeps the backend stateless, but the task identifier does not itself specify these environment field names.

The source marker's QR still points to a placeholder. Updating that artwork requires recompiling its target. Physical printed-card tracking and QR evidence remain part of the phone demo tasks. The source repo supplies no explicit reuse license beyond the existing team deliverable; provenance is recorded in the asset repository.
