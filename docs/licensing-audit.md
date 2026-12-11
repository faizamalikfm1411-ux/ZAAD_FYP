# ZAAD Licensing Audit — Libraries, Fonts, and Third-Party Assets (`S3-FM-16`)

**Owner:** Faiza Malik (`S3-FM-16`, libraries and fonts; co-audited with Sara Amin for 3D/AR assets per Merged Plan Week 6 & SRS Appendix B `15 Dec 2026` milestone)  
**Audit date:** 2026-12-06  
**Verification method:** Inspected installed Python package metadata (`importlib.metadata` in `backend/.venv`), `requirements*.txt` across repository branches, `frontend/package.json` & `frontend/package-lock.json` (`origin/feat/s2-fm-10-ts-dual-runner` / `origin/s2-sa-11-safe-dish-viewer-gate`), marker-card scripts (`origin/s2-sa-04-marker-card-v2`), and `zaad-assets` (`main` @ `375eb8f`).

---

## 1. Summary Verdict

| Category | Status | Summary |
|---|---|---|
| **Backend Python direct & transitive dependencies** | **PASS (Verified locally)** | All direct packages use permissive open-source licenses (`MIT`, `BSD-3-Clause`, `Apache-2.0`, `ISC`). One transitive CA-bundle package (`certifi 2026.10.23`) uses `MPL-2.0` (weak file-level copyleft; compatible with unmodified use). Zero `GPL`/`AGPL` dependencies found. |
| **Frontend npm direct & lockfile dependencies** | **PASS (Verified locally)** | All direct & transitive packages in `frontend/package-lock.json` use permissive or open-font licenses (`MIT`, `Apache-2.0`, `OFL-1.1`, `BSD`, `ISC`). Zero `GPL`/`AGPL` packages detected. |
| **Fonts** | **PASS (Verified locally)** | `Noto Nastaliq Urdu` (`@fontsource/noto-nastaliq-urdu 5.3.0`) and `DM Sans` (referenced in marker script `cards_v1.py`) are under `SIL Open Font License 1.1` (`OFL-1.1`). |
| **3D Models (`.glb`), Posters, Thumbnails (`zaad-assets`)** | **PENDING / TBD (Blocked on asset provenance)** | The two supplied demo models are present in the PWA, but their original creators and licenses are undocumented. The remaining production dish models, textures, posters, and thumbnails are still pending; each asset must log its source and license before release. |

---

## 2. Backend Python Dependencies

### 2.1 Active Direct Dependencies (`backend/requirements.txt` & `shared/rules/requirements-dev.txt`)

| Package | Installed Version (`.venv`) | License (from package metadata) | Compatible? |
|---|---:|---|:---:|
| `fastapi` | `0.162.0` | `MIT` | Yes |
| `uvicorn` | `0.54.0` | `BSD-3-Clause` | Yes |
| `pydantic` | `2.14.2` | `MIT` | Yes |
| `pydantic-settings` | `2.16.2` | `MIT` | Yes |
| `pymongo` | `4.19.0` | `Apache-2.0` | Yes |
| `pytest` | `9.2.0` | `MIT` | Yes |
| `httpx` | `0.28.1` | `BSD-3-Clause` | Yes |
| `PyJWT` | `2.15.1` | `MIT` | Yes |
| `mongomock` | `4.3.0` | `ISC` | Yes |
| `jsonschema` | `4.26.0` | `MIT` | Yes |

### 2.2 Optional / Unmerged Feature-Branch Python Dependencies

| Package | Where Referenced | Declared Version | Upstream License (verify on install) | Status |
|---|---|---:|---|---|
| `argon2-cffi` | `origin/fix/s2-fm-foundation-stores-integration:backend/requirements.txt` | `25.1.0` | `MIT` (not yet installed in local `.venv`) | Verify metadata when merged/installed |
| `chromadb` | `origin/feat/taste-memory:backend/requirements-chroma.txt` (optional, `MEMORY_STORE=chroma`) | unpinned | `Apache-2.0` (not installed in local `.venv`) | Verify metadata + transitive licenses if ChromaDB is enabled |

### 2.3 Notable Transitive Python Packages (`.venv`)
- `certifi 2026.10.23` (`MPL-2.0` — Mozilla CA certificates bundle; unmodified dependency usage is compatible with ZAAD).
- Remaining inspected transitive libraries (`starlette`, `anyio`, `pydantic_core`, `httpcore`, `h11`, `dnspython`, `python-dotenv`, `PyYAML`, `tzdata`, `pluggy`, `referencing`, `watchfiles`, etc.) use permissive `MIT`, `BSD`, `ISC`, or `Apache-2.0` licenses.

---

## 3. Frontend npm Dependencies (`frontend/package.json` & `package-lock.json`)

Inspected from `origin/feat/s2-fm-10-ts-dual-runner` (superset of `origin/s2-sa-11-safe-dish-viewer-gate` and `origin/s2-hm-14-safety-banners`):

| Package | Scope | Resolved Version | License (`package-lock.json`) | Compatible? |
|---|---|---:|---|:---:|
| `@fontsource/noto-nastaliq-urdu` | dependency | `5.3.0` | `OFL-1.1` | Yes |
| `@google/model-viewer` | dependency | `4.0.0` | `Apache-2.0` | Yes |
| `@tailwindcss/vite` | dependency | `4.3.5` | `MIT` | Yes |
| `i18next` | dependency | `27.2.2` | `MIT` | Yes |
| `react` | dependency | `19.3.1` | `MIT` | Yes |
| `react-dom` | dependency | `19.3.1` | `MIT` | Yes |
| `react-i18next` | dependency | `18.0.3` | `MIT` | Yes |
| `tailwindcss` | dependency | `4.3.5` | `MIT` | Yes |
| `@types/node` | devDependency | `24.19.2` | `MIT` | Yes |
| `@types/react` | devDependency | `19.3.0` | `MIT` | Yes |
| `@types/react-dom` | devDependency | `19.3.0` | `MIT` | Yes |
| `@vitejs/plugin-react` | devDependency | `6.3.0` | `MIT` | Yes |
| `msw` | devDependency | `2.10.5` | `MIT` | Yes |
| `oxlint` | devDependency | `1.94.0` | `MIT` | Yes |
| `typescript` | devDependency | `7.0.2` | `Apache-2.0` | Yes |
| `vite` | devDependency | `8.3.8` | `MIT` | Yes |
| `vite-plugin-pwa` | devDependency | `2.0.0` | `MIT` | Yes |
| `vitest` | devDependency | `3.2.7` | `MIT` | Yes |

*(Planned frontend libraries in `decision-log.md` Row 2/3 not yet added to `package.json`: `react-router`, `@tanstack/react-query`, `zustand`, `playwright`, `mind-ar`, `three` — audit their locked versions when added to `package-lock.json`.)*

---

## 4. Fonts & Print Marker Scripts

| Asset / Font | Source | License | Obligations / Notes |
|---|---|---|---|
| **Noto Nastaliq Urdu** | Bundled via `@fontsource/noto-nastaliq-urdu` (`5.3.0`) | `OFL-1.1` | Keep OFL license notice intact; do not sell font standalone. |
| **DM Sans** | Referenced locally by `origin/s2-sa-04-marker-card-v2:cards_v1.py` (`/usr/share/fonts/truetype/google-fonts/ofl/dmsans/...`) | `OFL-1.1` | Used to render printable A6 marker card PDFs; verify attribution notice if bundled. |

---

## 5. 3D Dish Assets & Media Audit Log (`zaad-assets`) — PENDING

Per `docs/model-storage.md` and SRS Appendix B (`15-Dec-2026` target), every published `.glb`, poster image, and thumbnail in `zaad-assets` must record its source and license below before its dish transitions from `draft` to `live`.

| Dish Slot / Asset | File | Source | License | Attribution Required? | Audit Status |
|---|---|---|---|---|---|
| Test fixture | `models/test-triangle.glb` (`464 B`) | Generated by `zaad-assets/tools/make_test_glb.py` | Project-owned (self-generated) | No | Verified (test asset only) |
| Dishes `#1`–`#20` (`.glb`, `-poster.jpg`, `-thumb.jpg`) | *Not uploaded yet* | **TBD (Blender / licensed assets)** | **TBD** | **TBD** | **PENDING** (co-owned with Sara Amin) |

### S3-SA-17 current checkout update (2026-12-09)

The PWA now includes the two supplied demo model files under `frontend/public/models/`. Their source is recorded as files supplied in the project workspace. No creator page, license, or attribution terms were provided, so both remain demo-only and are not cleared for public release or a live menu. See `frontend/public/models/README.md`.

The legacy local card is S1-SA-01 artwork. S4-HB-03 located Sara Amin's compiled S2-SA-04 v2 target and matching print card at source commit `4031fd15a8ed38abfcd8bbc139b16ead87af5d73` in `sara1amin/zaad-ar-test`. The user confirmed team permission to publish the pair; no broader third-party reuse license is claimed. The pair was published to the existing storage on 2026-12-12 in asset commit `e821770`; both hosted files returned HTTP 200 with matching source hashes. The QR remains a placeholder and physical phone evidence remains pending. See `docs/s4-hb-03-marker-config.md` for hashes and configuration.

`@google/model-viewer` 4.0.0 is recorded above as Apache-2.0. The integrated marker view loads A-Frame 1.5.0 and MindAR 1.2.5 from pinned CDN URLs after the user requests marker AR. Their license metadata and artifact integrity still need verification before production use. Noto Nastaliq Urdu remains OFL-1.1.

| Asset | Source or file | License and attribution | Status |
|---|---|---|---|
| Burger model | `frontend/public/models/burger_classic.glb`, supplied project file | Unknown, creator and license details required | Demo only, not cleared for public release |
| Pizza model | `frontend/public/models/pizza_pepperoni.glb`, supplied project file | Unknown, creator and license details required | Demo only, not cleared for public release |
| Marker artwork | `frontend/public/ar-demo/marker-card.pdf` and `.png`, reused S1-SA-01 project artwork | Project-authored; QR still has a placeholder destination | Source known, replace or approve destination before production printing |
| MindAR image tracking | CDN `mind-ar@1.2.5` | Verify package license and integrity metadata | Development use, audit pending |
| A-Frame runtime | CDN `aframe@1.5.0` | Verify package license and integrity metadata | Development use, audit pending |
| Google model-viewer | npm `@google/model-viewer` 4.0.0 | Apache-2.0, see dependency table | Recorded |
| Noto Nastaliq Urdu | npm `@fontsource/noto-nastaliq-urdu` 5.3.0 | OFL-1.1, see font table | Recorded |

The license audit is not complete until Sara or the original creators confirm both model licenses, the runtime package license records are verified, and the demo asset ledger records the final evidence. The physical printed card and phone tracking run also remain to be evidenced for S3-SA-14.
