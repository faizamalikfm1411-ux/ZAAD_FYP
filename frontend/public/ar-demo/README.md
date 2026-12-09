# Printed marker AR demo

Serve this folder from HTTPS for camera access. Print `marker-card.pdf` at 100% on matte paper, cut one card, scan its QR, and press **Start camera**. The included artwork is the previously committed S1-SA-01 framed marker card.

The image target must be compiled from `marker-card.png` with MindAR's image target compiler and saved here as `targets.mind`. This binary is not fabricated. Until it is added, the page reports the missing target and does not request camera access.

Use SAFE, CAUTION, and DANGER to demonstrate viewer gating. CAUTION needs acknowledgement. DANGER removes the viewer. The calorie check is read-only. Intake is changed only by the separate confirmation action, following SRS 4.5.2 and FR-HLT-06.
