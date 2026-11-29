# Task S2-SA-04 · Marker card v2, target regenerated, first print test

**Assignee:** Sara Amin · **Reviewer:** Hamna Mushtaq · **Sprint:** 2 · **Estimate:** 4 h · **Depends on:** S1-SA-02
**Deliverable:** Final card + `.mind` target; tracking at 2+ distances.

## 1. What changed from v1

v2 is based on v1 variant **B (framed)**, which S1-SA-01 recommended.

![v1 vs v2](out/v1_vs_v2.png)

| Change | Why |
|---|---|
| Small food doodles in the white panel: around the logo, at the sides of the QR, and under the text | v1 had tracking features only in the border. Now the whole card has them, so tracking survives a plate or hand covering part of it. |
| Second badge, bottom-left (ink circle + leaf) | The card no longer looks the same when turned 180°. |
| QR quiet zone unchanged (4 white modules) | Scanning stays as reliable as v1. |
| Print files with 3 mm bleed, crop marks and a 4-up A4 sheet | Ready for a print shop or office printer. |

A finer mosaic on the inner border was also tried. It made the steepest tilted view worse, so it was left out. The `FINE=1` switch in `make_card_v2.py` turns it back on.

## 2. Offline test: v1-B vs v2 (`test_v2.py`)

This is the same method as S1-SA-01 (ORB features + RANSAC homography), extended to 4 distances, stronger tilt and partial covering. It ranks designs before the phone test; it does not replace it.

| | v1-B | **v2** |
|---|---|---|
| Feature grid coverage | 69 % | **81 %** |
| Views tracked (of 13) | 13 | **13** |
| Distances tracked | 12, 20, 35, 50 cm | **12, 20, 35, 50 cm** ✅ (2+ required) |
| 40 % of card covered (bottom / left / top) | 3/3 | **3/3** |
| QR scanned (of 13) | 11 | 11 (both fail only when the QR itself is covered) |

Both cards stop tracking at about 33 % tilt (looking at the card from roughly 60° off vertical). That is a limit of the method, not of the card.

The full output is in `out/test_v2_output.txt` and `out/test_v2_results.json`.

## 3. Files

| File | Use |
|---|---|
| `out/S2-SA-04_card_v2.png` | Final artwork, A6 105 × 148 mm at 300 dpi |
| `out/S2-SA-04_card_v2_print.pdf` | Print-shop file (A6 + 3 mm bleed + crop marks). Print at **100 %**. |
| `out/S2-SA-04_card_v2_A4_x4.pdf` | 4 cards on an A4 sheet for an office printer. Cut on the grey lines. |
| `out/S2-SA-04_target.png` | 1000 px target image used to make `targets.mind` |
| `out/targets.mind` | **Add this file**: the compiled target (made with https://hiukim.github.io/mind-ar-js-doc/tools/compile) |
| `out/compile.html` | Optional in-browser compiler (the online tool above was used instead) |
| `out/ar_test.html` | Phone AR test: tracks the card and shows the burger model from S1-SA-03; logs results |
| `out/burger_classic.glb`, `out/pizza_pepperoni.glb` | Test models from S1-SA-03 |
| `make_card_v2.py`, `cards_v1.py`, `test_v2.py` | Scripts to rebuild and retest |

The QR still uses the placeholder `https://zaad.app/m?t=01`. When Faiza gives the real menu URL, run:

```bash
python3 make_card_v2.py <real-url> <table>
```

## 4. Steps for Sara (about 1 hour)

1. **Host the `out/` folder on HTTPS.** GitHub Pages on the repo is easiest. The camera needs HTTPS.
2. **Make the target.**
   - Open `compile.html` on a laptop in Chrome.
   - Press **Make targets.mind**.
   - Put the downloaded `targets.mind` into `out/` and push it.
3. **Print.**
   - Print `S2-SA-04_card_v2_A4_x4.pdf` at 100 % on matte paper. Glossy paper reflects light and hurts tracking.
   - Cut out one card.
   - Measure it: it should be **105 × 148 mm**.
4. **QR check.** Scan the printed QR with each phone's normal camera. It should open the link.
5. **AR check.**
   - Open `ar_test.html` on each phone and press **Start**.
   - Lay the card flat.
   - For each distance (15 cm, 30 cm, 50 cm, tilted):
     1. tap the distance button;
     2. hold the phone still for 10 s;
     3. tap ✓ or ✗.
   - Tap **Copy log** and paste the result below.

## 5. First print test results (fill in)

Test date: 28 Nov 2026 · Card: shown on a **laptop screen** (not yet printed) · Phone: **Realme**

| Phone / OS / browser | QR opens link | First found (ms) | 10 cm | 15 cm | 50 cm | Tilted | FPS | Notes |
|---|---|---|---|---|---|---|---|---|
| Android 1: Realme, Chrome | not tested (screen) | 3233 | ✅ | ✅ | ✅ | ✅ | 54–56 | Burger appeared on the card and stayed on it for 10 s at every distance |
| Android 2: | not tested | | | | | | | Only one phone available. Second Android is re-run in S3-SA-13 / S4-SA-24 |
| iPhone: | not tested | | | | | | | No iPhone available; carried to S3-SA-18 (needs a team member's iPhone) |

**Pass rule:** the card is tracked and the burger stays on it for 10 s at **2 or more distances** on each phone.

**Result: PASS on the tested phone (Realme), card on a laptop screen.** Tracked at **3 distances** (10, 15, 50 cm) plus a tilted view. `targets.mind` was made with the MindAR online compiler and is in the test repo.

**Test site:** https://sara1amin.github.io/zaad-ar-test/ar_test.html

**Still to do:** repeat with a **printed** card (step 3 above) and scan the printed QR. A screen has no paper glare, so the printed test is the real check (also covered by S4-SA-23).

Evidence: `evidence/realme_30cm.png` (0 losses at 30 cm) and `evidence/realme_tilted.png` (5 brief losses while tilting), plus `targets.mind`.

## 6. Link to other tasks

- **S1-SA-02 (MindAR feasibility):** use the same `ar_test.html` and results table. Its go/no-go verdict comes from these phone results.
- **S3-SA-14 / S4-SA-23 (print tests):** reuse `S2-SA-04_card_v2_print.pdf` with the real URL.
