"""Task S2-SA-04 · v1-B vs v2 offline test: tracking proxy at 2+ distances and QR scan.
Same method as S1-SA-01 (ORB + RANSAC homography, multi-scale reference), extended to
4 distances and stronger tilt. It ranks designs before the real phone test; it does not replace it."""
import os, json
import cv2, numpy as np

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
CARDS = {"v1_B": "v1_card_B_framed.png", "v2": "S2-SA-04_card_v2.png"}
orb = cv2.ORB_create(nfeatures=3000); bf = cv2.BFMatcher(cv2.NORM_HAMMING)
qr = cv2.QRCodeDetector()
try: wq = cv2.wechat_qrcode_WeChatQRCode()
except Exception: wq = None

# card width as share of a 1080x1920 portrait frame; at a typical phone FOV an A6 card
# fills ~85% at ~12 cm, ~50% at ~20 cm, ~30% at ~35 cm, ~20% at ~50 cm (approximate)
VIEWS = [("~12 cm", .70, 0, 0, 0, 0), ("~20 cm", .42, 0, 0, 0, 0), ("~35 cm", .25, 0, 0, 0, 0), ("~50 cm", .165, 0, 0, 0, 0),
         ("~20 cm + 30% tilt", .42, .30, 0, 0, 0), ("~35 cm + 20% tilt", .25, .20, 0, 0, 0),
         ("~20 cm + 45° rotation", .42, 0, 45, 0, 0), ("~35 cm + blur", .25, 0, 0, 1.2, 0),
         ("~20 cm + dim light 40%", .42, 0, 0, 0, .40), ("~35 cm + tilt + blur + dim", .25, .15, 15, 1.0, .55),
         ("~20 cm, plate covers bottom 40%", .42, 0, 0, 0, 0, "bottom"), ("~20 cm, hand covers left 40%", .42, 0, 0, 0, 0, "left"),
         ("~35 cm, top 40% covered", .25, 0, 0, 0, 0, "top")]


def view(img, scale, tilt, rot, blur, dark, occ=None):
    h, w = img.shape[:2]; cw, ch = 1080 * scale / (w / w), 1080 * scale * h / w
    d = tilt * cw
    c = np.float32([[-cw / 2 + d, -ch / 2], [cw / 2 - d, -ch / 2], [cw / 2, ch / 2], [-cw / 2, ch / 2]])
    a = np.deg2rad(rot); R = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
    dst = (c @ R.T + [540, 960]).astype(np.float32)
    M = cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]), dst)
    f = cv2.warpPerspective(img, M, (1080, 1920), borderValue=(110, 110, 110))
    if blur: f = cv2.GaussianBlur(f, (0, 0), blur)
    if dark: f = (f * dark).astype(np.uint8)
    if occ:  # cover part of the card (plate / hand), measured on the card's own outline
        x0, y0 = dst.min(0); x1, y1 = dst.max(0)
        box = {"bottom": (x0 - 20, y1 - .4 * (y1 - y0), x1 + 20, y1 + 20), "top": (x0 - 20, y0 - 20, x1 + 20, y0 + .4 * (y1 - y0)),
               "left": (x0 - 20, y0 - 20, x0 + .4 * (x1 - x0), y1 + 20)}[occ]
        cv2.rectangle(f, (int(box[0]), int(box[1])), (int(box[2]), int(box[3])), (205, 200, 195), -1)
    return f, dst


def refs(gray):
    out = []
    for s in (1.0, 0.5, 0.25):
        g = cv2.resize(gray, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
        kp, des = orb.detectAndCompute(g, None); out.append((s, kp, des))
    return out


def track(R, frame, dst, w):
    fk, fd = orb.detectAndCompute(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), None)
    best = (0, 99.0)
    for s, kp, des in R:
        if fd is None or des is None: continue
        m = [a for a, b in (x for x in bf.knnMatch(des, fd, k=2) if len(x) == 2) if a.distance < .75 * b.distance]
        if len(m) < 8: continue
        src = np.float32([kp[x.queryIdx].pt for x in m]) / s; tgt = np.float32([fk[x.trainIdx].pt for x in m])
        H, mask = cv2.findHomography(src, tgt, cv2.RANSAC, 5.0)
        if H is None: continue
        hh = R[0][1] and None
        inl = int(mask.sum())
        if inl > best[0]:
            best = (inl, H)
    if best[0] == 0: return 0, 99.0
    h_img = W_H[1]
    corners = cv2.perspectiveTransform(np.float32([[[0, 0], [w, 0], [w, h_img], [0, h_img]]]), best[1])[0]
    err = float(np.linalg.norm(corners - dst, axis=1).mean() / np.linalg.norm(dst[1] - dst[0]) * 100)
    return best[0], err


def scan(frame):
    g = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    if qr.detectAndDecode(g)[0]: return True
    return bool(wq and wq.detectAndDecode(frame)[0])


res = {}
print("Task S2-SA-04 · v1-B vs v2 · tracking proxy + QR scan\n")
for name, f in CARDS.items():
    img = cv2.imread(os.path.join(OUT, f)); gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    W_H = (img.shape[1], img.shape[0]); R = refs(gray)
    kp = R[0][1]; gy, gx = 8, 6; grid = np.zeros((gy, gx), int)
    for k in kp: grid[min(gy - 1, int(k.pt[1] / W_H[1] * gy)), min(gx - 1, int(k.pt[0] / W_H[0] * gx))] += 1
    cov = float((grid >= 5).mean()) * 100
    rows = []; tp = sp = 0
    print(f"== {name}: {len(kp)} keypoints · grid coverage {cov:.0f}%")
    for label, *v in VIEWS:
        fr, dst = view(img, *v)
        inl, err = track(R, fr, dst, W_H[0]); ok = inl >= 25 and err < 3.0; sc = scan(fr)
        tp += ok; sp += sc
        rows.append(dict(view=label, inliers=inl, corner_err_pct=round(err, 2), tracked=ok, qr_scanned=sc))
        print(f"   {label:28} inliers {inl:4}  corner err {err:5.2f}%  track {'PASS' if ok else 'FAIL'}  QR {'PASS' if sc else 'FAIL'}")
    tilt = [r["inliers"] for r in rows if "tilt" in r["view"]]
    res[name] = dict(keypoints=len(kp), coverage_pct=round(cov), tracked=f"{tp}/{len(VIEWS)}", qr=f"{sp}/{len(VIEWS)}",
                     mean_tilt_inliers=round(float(np.mean(tilt))), rows=rows)
    print(f"   -> tracked {tp}/{len(VIEWS)} · QR {sp}/{len(VIEWS)} · mean inliers on tilted views {res[name]['mean_tilt_inliers']}\n")
json.dump(res, open(os.path.join(OUT, "test_v2_results.json"), "w"), indent=1)
