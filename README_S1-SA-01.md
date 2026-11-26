# Task S1-SA-01 · AR marker card design v1

**Deliverable:** 2 card variants + plain QR baseline, scan-tested
**Assignee:** Sara Amin · **Reviewer:** Hamna Mushtaq · **Depends on:** none · **Estimate:** 4 h
**Status:** Ready for review. Add the PR link (§6) and the real-phone scan results (§5) before marking it Submitted for Review.

---

## 1. Deliverables

| File | What it is |
|---|---|
| `S1-SA-01_card_A_brand.png` / `.pdf` | **Variant A (Brand):** yellow card with a field of original food doodles, QR on a white panel, table number, 3 steps |
| `S1-SA-01_card_B_framed.png` / `.pdf` | **Variant B (Framed):** white card with an irregular tile-mosaic border and an off-centre star badge, large QR, table badge |
| `S1-SA-01_card_baseline_plain.png` / `.pdf` | **Plain QR baseline:** black on white, nothing else (the control) |
| `S1-SA-01_preview.png` | All three cards side by side (screenshot evidence) |
| `make_cards.py` | Generates all cards: `python3 make_cards.py <URL> <TABLE>` |
| `scan_test.py` → `scan_test_output.txt` | QR scan test (test output evidence) |
| `tracking_test.py` → `tracking_test_output.txt` | AR marker tracking test (test output evidence) |
| `*_results.json` | Results of both tests, machine-readable |

Cards are A6 portrait (105 × 148 mm), 300 dpi, print-ready.

## 2. Design rationale

Each card does **two jobs**: it is the QR that opens the ZAAD menu (SRS single-QR entry), and it is the **image target for Mode 2 marker AR (MindAR)**.

- **QR:** version 3, error correction H (30%), pure black on pure white, 4-module white quiet zone kept clean on every card.
- **Marker:** MindAR tracks the image by its distinctive local detail. A QR on its own is a weak target: its few repeating squares give few, clustered features. So both variants surround the QR with **dense, high-contrast, non-repeating and asymmetric artwork**: scattered food doodles on A, and an irregular mosaic plus an off-centre badge on B. The asymmetry stops the card looking the same when rotated.
- All artwork is original and drawn procedurally (no stock or copyrighted images).

## 3. QR scan test: PASS

The method was 12 simulated phone-camera conditions per card: near, mid and far; 15° and 90° rotation; 20% tilt; blur; low light; glare; sensor noise; heavy JPEG; and a combined worst case. Each card was read by 2 decoders (OpenCV and WeChatQR). A case passes when the exact URL is decoded in under 1 s (NFR-PERF-01).

| Card | Result |
|---|---|
| A · Brand | **12/12** |
| B · Framed | **12/12** |
| Baseline | **12/12** |

The slowest decode was about 0.5 s (sensor noise, OpenCV). See `scan_test_output.txt`.

## 4. Marker tracking test (offline proxy for MindAR)

**Method:**
- ORB feature points on each card, plus how evenly they cover the card (% of a 6 × 8 grid with at least 5 points).
- Each card is then "photographed" in 8 views (near, mid and far; tilt; rotation; blur; low light; far + tilt + blur) and re-located with a RANSAC homography, against a multi-scale reference like a compiled MindAR target.
- A view passes when it finds at least 25 inlier matches and the recovered card corners are within 3% of the card width.

| Card | Feature points | Grid coverage | Views tracked | Mean corner error |
|---|---|---|---|---|
| A · Brand | 3004 | 54% | **8/8** | 0.72% |
| **B · Framed** | 3001 | **69%** | **8/8** | 0.39% |
| Baseline | 2185 | 33% | 8/8 | 0.31% |

**Result:** both variants track at near, mid and far distances (the 2+ distances needed for S2-SA-04). Variant B has the most even feature coverage, so it should stay locked when part of the card is covered by a hand or plate. The plain QR also tracks in this clean simulation, but with half the coverage, so it is the weakest real-world target.

**→ Recommended for the S1-SA-02 on-phone MindAR test: Variant B (Framed), with Variant A as backup.**

*Method note:* a first run matched only the full-size image, and all cards failed at "far". That was a limitation of the test, not of the cards, because MindAR compiles targets at several scales. The test was corrected to use a multi-scale reference, and the results above are from the corrected test.

## 5. Real-phone check (to do before Submitted for Review)

Print A, B and the baseline at 100% scale on matte paper and scan them with the phone camera:

| Device / OS | A | B | Baseline | Opens correct link? | Notes |
|---|---|---|---|---|---|
| Android: ______ | ☐ | ☐ | ☐ | ☐ | |
| iPhone: ______ | ☐ | ☐ | ☐ | ☐ | |

Test at about 30 cm and 60 cm, in normal restaurant light. Add a photo of the printed cards to the PR.

## 6. Open items

- **URL:** the cards encode the placeholder `https://zaad.app/m?t=01`. When the real PWA URL is live (S1-FM-04), run `python3 make_cards.py <real URL> 01`, then re-run both tests. This takes about 1 minute.
- **Logo:** the ZAAD logo on the cards is a placeholder mark until the final logo is ready.
- **`.mind` target:** compiling the MindAR target and testing it on-phone are **S1-SA-02 / S2-SA-04**, not this task.
- **PR:** `PR: ______`
