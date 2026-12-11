# Printed marker AR demo

Open the main ZAAD app, enter the table code, choose a dish, and use the marker AR controls on its dish screen. The same selected dish and profile drive the safety banner, viewer gate, calorie evaluation, and explicit intake confirmation.

Print the matching v2 PDF from the viewer's configured print link at 100% on matte paper. The local `marker-card.pdf` is historical S1-SA-01 artwork and does not match the configured v2 target. The v2 QR still contains a placeholder, so use the app's manual table code until the team supplies the approved deployment URL.

S4-HB-03 configures Sara's compiled v2 target and matching v2 PDF through `VITE_AR_MARKER_TARGET_URL` and `VITE_AR_MARKER_CARD_URL`. Copy `frontend/.env.example` to `frontend/.env` for local use. Use the viewer's configured print link for that target; the v1 files in this directory are historical artwork. See `docs/s4-hb-03-marker-config.md`. Camera access starts only after the customer taps the marker AR button.

The model is rendered inside the tracked image target. SAFE permits the viewer, CAUTION requires acknowledgement, DANGER blocks it, and unavailable safety data also blocks it. Calorie evaluation does not change intake. Intake changes only after the customer confirms consumption, following SRS 4.5.2 and FR-HLT-06.
