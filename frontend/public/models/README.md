# Supplied dish models

These two GLB files were supplied in the project workspace for the ZAAD demo, copied into `frontend/public/models/`, and repaired (165 invalid normals fixed with clean validation reports in `codex/s4-sa-26-ar-demo`).

| Dish ID in PWA | File | Size | Source recorded | License and attribution | Release state |
|---|---|---|---|---|---|
| `classic-cheese-burger` | `burger_classic.glb` | 263 KB | Supplied project file, source URL not provided | Unknown — obtain creator and license before public release | Demo only (Mode 1 verified; Mode 2 smartphone card check pending) |
| `pepperoni-pizza` | `pizza_pepperoni.glb` | 178 KB | Supplied project file, source URL not provided | Unknown — obtain creator and license before public release | Demo only (Mode 1 verified; Mode 2 smartphone card check pending) |

## Missing 3D Models (No Fake Models Policy)

All other menu dishes (`chicken-biryani`, `beef-biryani`, `chicken-karahi`, `chicken-malai-boti`, `smoky-beef-burger`, `gulab-jamun`, salads, pastas, etc.) do **not** have verified `.glb` files in any repository branch or teammate asset repo as of 2026-12-13.

- In `frontend/src/mocks/data.ts` and `frontend/src/lib/api.ts`, dishes without a real `.glb` leave `modelUrl: ""` (placeholder `https://example.com/*.glb` staging URLs are also filtered out).
- Opening Mode 1 or Mode 2 on those dishes displays a truthful bilingual notice (`3D model not available yet — showing the dish photo.`) instead of rendering a fake or unrelated 3D model.
- Do not mark any dish model-complete or publish it as 3D-ready until its `.glb` file, source, license, attribution terms, and Mode 1 + Mode 2 phone checks are recorded (SRS FR-MENU-12..14).
