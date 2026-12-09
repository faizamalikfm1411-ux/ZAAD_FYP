# Printed marker AR demo

Open the main ZAAD app, enter the table code, choose a dish, and use the marker AR controls on its dish screen. The same selected dish and profile drive the safety banner, viewer gate, calorie evaluation, and explicit intake confirmation.

Print `marker-card.pdf` at 100% on matte paper. The artwork is the previously committed S1-SA-01 framed marker card. Its QR currently contains a demo placeholder, so use the app's manual table code until the team supplies the approved deployment URL.

The image target must be compiled from `marker-card.png` with MindAR's image target compiler and saved here as `targets.mind`. That binary is not included. Until it is supplied, the app reports the missing target and keeps the screen-locked viewer as the fallback. Camera access starts only after the customer taps the marker AR button.

The model is rendered inside the tracked image target. SAFE permits the viewer, CAUTION requires acknowledgement, DANGER blocks it, and unavailable safety data also blocks it. Calorie evaluation does not change intake. Intake changes only after the customer confirms consumption, following SRS 4.5.2 and FR-HLT-06.
