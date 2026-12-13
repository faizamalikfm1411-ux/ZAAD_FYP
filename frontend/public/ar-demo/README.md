# Printed Marker AR Demo (Mode 2 WebAR)

Open the main ZAAD PWA over **HTTPS** on a smartphone (run `npm run dev:https` in `frontend/` or expose port 5173 with `npx cloudflared tunnel --url http://localhost:5173`), sign in with a profile where **Classic Cheese Burger** or **Pepperoni Pizza** is **SAFE** (no gluten/dairy allergy), open the dish, tap **View in AR**, switch to **Marker AR (Mode 2)**, and tap **Start camera AR**.

## Printed Marker Card

- **Target file (`VITE_AR_MARKER_TARGET_URL`):** `https://faizamalikfm1411-ux.github.io/zaad-assets/models/markers/s2-sa-04-v2.mind`
- **Printable PDF (`VITE_AR_MARKER_CARD_URL`):** `https://faizamalikfm1411-ux.github.io/zaad-assets/models/markers/s2-sa-04-v2-print.pdf`
- Print the v2 PDF at **100% scale on matte paper** and lay it flat on a well-lit table. The local `marker-card.pdf` in this folder is historical `S1-SA-01` v1 artwork and does **not** match the compiled v2 target.

## How Mode 2 Works

- Camera permission is requested **only** after the customer explicitly taps **Start camera AR** (SRS NFR-SEC-02).
- `MarkerArViewer.tsx` loads MindAR.js 1.2.5 + A-Frame 1.5.0 / Three.js, tracks the flat v2 table card, rotates the Y-up `.glb` upright (`rotation="90 0 0"`), normalizes scale to realistic table proportion via `zaad-table-dish`, and enables walk-around 6DoF viewing plus touch drag-to-spin and pinch-to-resize (SRS FR-AR-03, FR-AR-05).
- Safety gating is enforced before AR opens: **SAFE** permits AR, **CAUTION** requires explicit **I understand** acknowledgement (NFR-UI-09), and **DANGER** or **UNAVAILABLE** blocks AR completely (FR-ALG-06, NFR-SAFE-02).
- If camera access is denied, HTTPS is missing, or the marker is not detected within 12 seconds, the app guides the customer back to **Mode 1 (3D View)** so no one sees a broken screen (SRS FR-AR-04).
