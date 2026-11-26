"""Task S1-SA-01 · marker tracking proxy test.

MindAR (Mode 2) tracks an image target by its local features. This test is an
offline proxy for that, run on each card:
  1. Feature richness  — ORB keypoints on the card, and how evenly they spread
     (share of a 6x8 grid's cells that hold >= 5 keypoints).
  2. Re-detection      — the card is "photographed" (scale, perspective tilt, rotation,
     blur, low light) and matched back to the original with ORB + RANSAC homography.
     A view passes when >= 25 inlier matches are found and the recovered card corners
     land within 3% of the card width of their true position.
It does not replace the on-phone MindAR test in S1-SA-02; it ranks the cards first.
"""
import os, json
import cv2, numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
CARDS = ["A_brand", "B_framed", "baseline_plain"]
orb = cv2.ORB_create(nfeatures=3000)
bf = cv2.BFMatcher(cv2.NORM_HAMMING)


def features(gray):
    kp, des = orb.detectAndCompute(gray, None)
    h, w = gray.shape; gy, gx = 8, 6; grid = np.zeros((gy, gx), int)
    for k in kp:
        x, y = k.pt; grid[min(gy - 1, int(y / h * gy)), min(gx - 1, int(x / w * gx))] += 1
    return kp, des, float((grid >= 5).mean())


def view(img, scale, tilt, rot, blur, dark):
    """Project the card into a 1080x1920 frame; return frame + true corner positions."""
    h, w = img.shape[:2]; cw, ch = w * scale, h * scale; cx, cy = 540, 960
    d = tilt * cw
    corners = np.float32([[-cw / 2 + d, -ch / 2], [cw / 2 - d, -ch / 2], [cw / 2, ch / 2], [-cw / 2, ch / 2]])
    a = np.deg2rad(rot); R = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
    dst = (corners @ R.T + [cx, cy]).astype(np.float32)
    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    M = cv2.getPerspectiveTransform(src, dst)
    frame = cv2.warpPerspective(img, M, (1080, 1920), borderValue=(110, 110, 110))
    if blur: frame = cv2.GaussianBlur(frame, (0, 0), blur)
    if dark: frame = (frame * dark).astype(np.uint8)
    return frame, dst, w


VIEWS = {
    "near (card ≈ 85% of frame width)": (0.70, 0.00, 0, 0, 0),
    "mid  (≈ 50%)": (0.42, 0.00, 0, 0, 0),
    "far  (≈ 30%)": (0.25, 0.00, 0, 0, 0),
    "mid + 20% tilt": (0.42, 0.20, 0, 0, 0),
    "mid + 30° rotation": (0.42, 0.00, 30, 0, 0),
    "mid + blur": (0.42, 0.00, 0, 1.5, 0),
    "mid + low light (45%)": (0.42, 0.00, 0, 0, 0.45),
    "far + tilt + blur": (0.25, 0.15, 10, 1.0, 0),
}

results = {}
print("Task S1-SA-01 · Marker tracking proxy test (ORB + RANSAC homography)\n")
for card in CARDS:
    img = cv2.imread(os.path.join(OUT, f"S1-SA-01_card_{card}.png"))
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    kp, des, cover = features(gray)
    # multi-scale reference set, like a compiled MindAR target (full, 1/2, 1/4 size)
    refs = []
    for f in (1.0, 0.5, 0.25):
        g = cv2.resize(gray, None, fx=f, fy=f, interpolation=cv2.INTER_AREA) if f != 1 else gray
        k_, d_ = orb.detectAndCompute(g, None); refs.append((f, k_, d_))
    rows, ok_n = [], 0
    for name, (s, t, r, b, dk) in VIEWS.items():
        frame, true_c, w = view(img, s, t, r, b, dk)
        fk, fd = orb.detectAndCompute(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), None)
        inl, err, ok = 0, None, False
        for f, rk, rd in refs:
            if fd is None or rd is None or len(fk) <= 10: continue
            good = [m for m, n in (p for p in bf.knnMatch(rd, fd, k=2) if len(p) == 2) if m.distance < 0.75 * n.distance]
            if len(good) < 8: continue
            A = np.float32([rk[m.queryIdx].pt for m in good]) / f; B = np.float32([fk[m.trainIdx].pt for m in good])
            H_, mask = cv2.findHomography(A, B, cv2.RANSAC, 5.0)
            if H_ is None: continue
            h0, w0 = gray.shape
            est = cv2.perspectiveTransform(np.float32([[[0, 0]], [[w0, 0]], [[w0, h0]], [[0, h0]]]), H_).reshape(4, 2)
            e = float(np.max(np.linalg.norm(est - true_c, axis=1)) / (w * s)); i_ = int(mask.sum())
            if (i_ >= 25 and e <= 0.03) and not ok or (not ok and i_ > inl):
                inl, err = i_, e; ok = i_ >= 25 and e <= 0.03
        ok_n += ok
        rows.append({"view": name, "inliers": inl, "corner_err_pct": None if err is None else round(err * 100, 2), "pass": ok})
    results[card] = {"keypoints": len(kp), "grid_coverage_pct": round(cover * 100), "views_passed": f"{ok_n}/{len(VIEWS)}", "rows": rows}
    print(f"== {card}: {len(kp)} keypoints · grid coverage {cover * 100:.0f}% · views tracked {ok_n}/{len(VIEWS)}")
    for r in rows:
        e = "—" if r["corner_err_pct"] is None else f"{r['corner_err_pct']:.2f}%"
        print(f"   {r['view']:34} inliers {r['inliers']:>4}  corner error {e:>7}  {'PASS' if r['pass'] else 'FAIL'}")
    print()

for c in CARDS:
    errs = [r["corner_err_pct"] for r in results[c]["rows"] if r["corner_err_pct"] is not None]
    results[c]["mean_corner_err_pct"] = round(sum(errs) / len(errs), 2)
    print(f"{c:16} coverage {results[c]['grid_coverage_pct']}% · mean corner error {results[c]['mean_corner_err_pct']}%")
best = max(CARDS[:2], key=lambda c: (int(results[c]["views_passed"].split('/')[0]), results[c]["grid_coverage_pct"], -results[c]["mean_corner_err_pct"]))
results["recommendation"] = best
json.dump(results, open(os.path.join(OUT, "tracking_test_results.json"), "w"), indent=2)
print("Recommended card for S1-SA-02 on-phone MindAR test:", best)
