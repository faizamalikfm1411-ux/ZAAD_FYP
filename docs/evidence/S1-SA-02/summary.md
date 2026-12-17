# S1-SA-02 MindAR feasibility: first phone evidence (from S2-SA-04)

**Source:** README_S2-SA-04.md, Sara Amin, test date 28 Nov 2026 (branch s2-sa-04-marker-card-v2)
**Test page:** https://sara1amin.github.io/zaad-ar-test/ar_test.html
**Pass rule:** the card is tracked and the model stays on it for 10 s at 2 or more distances, on each phone.

| Phone / browser | Card shown as | First found | 10 cm | 15 cm | 50 cm | Tilted | FPS | Result |
|---|---|---|---|---|---|---|---|---|
| Realme (Android), Chrome | laptop screen | 3233 ms | pass | pass | pass | pass | 54 to 56 | PASS |
| Second Android | not tested | | | | | | | pending (S3-SA-13, S4-SA-24) |
| iPhone | not tested | | | | | | | pending (S3-SA-18) |

**Verdict: PARTIAL.** Mode 2 tracking works on one Android phone with the card on a screen.

Still open before this becomes PASS:
1. Repeat with a printed card (paper glare is the real test).
2. A second Android phone and an iPhone (the plan requires 2 Android and 1 iPhone).
3. First detection took 3.2 s. Find out whether that includes the model download.
4. Replace the placeholder QR address (`https://zaad.app/m?t=01`) with an address the team controls before anything is printed.

Mode 1 remains the guaranteed path (SRS 4.3, UC-03 A1) if Mode 2 fails on iPhone.
