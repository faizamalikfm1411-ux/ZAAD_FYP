"""Task S1-SA-01 · scan test — decode each card under simulated capture conditions.

Two independent decoders: OpenCV QRCodeDetector and OpenCV WeChatQRCode.
A case passes when the decoded text equals the expected URL exactly.
Timing is checked against NFR-PERF-01 (QR recognition < 1 s).
"""
import sys, os, time, json
import cv2, numpy as np

URL = sys.argv[1] if len(sys.argv) > 1 else "https://zaad.app/m?t=01"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
CARDS = ["A_brand", "B_framed", "baseline_plain"]

det = cv2.QRCodeDetector()
wechat = cv2.wechat_qrcode_WeChatQRCode()


def phone_frame(img, scale):
    """Place the card on a grey table background in a 1080x1920 'phone camera' frame."""
    h, w = img.shape[:2]
    s = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    canvas = np.full((1920, 1080, 3), 120, np.uint8)
    y, x = (1920 - s.shape[0]) // 2, (1080 - s.shape[1]) // 2
    canvas[max(0, y):max(0, y) + min(s.shape[0], 1920), max(0, x):max(0, x) + min(s.shape[1], 1080)] = \
        s[max(0, -y):max(0, -y) + min(s.shape[0], 1920), max(0, -x):max(0, -x) + min(s.shape[1], 1080)]
    return canvas


def rotate(img, deg):
    h, w = img.shape[:2]
    M = cv2.getRotationMatrix2D((w / 2, h / 2), deg, 1)
    return cv2.warpAffine(img, M, (w, h), borderValue=(120, 120, 120))


def tilt(img, amt):
    """Perspective tilt, like holding the phone at an angle over a flat card."""
    h, w = img.shape[:2]
    d = amt * w
    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    dst = np.float32([[d, 0], [w - d, 0], [w, h], [0, h]])
    return cv2.warpPerspective(img, cv2.getPerspectiveTransform(src, dst), (w, h), borderValue=(120, 120, 120))


def jpeg(img, q):
    ok, b = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, q])
    return cv2.imdecode(b, cv2.IMREAD_COLOR)


def noise(img, sd):
    rng = np.random.default_rng(7)
    return np.clip(img.astype(np.int16) + rng.normal(0, sd, img.shape).astype(np.int16), 0, 255).astype(np.uint8)


CONDITIONS = {
    "clean · near (card fills frame)": lambda c: phone_frame(c, 0.85),
    "clean · mid distance": lambda c: phone_frame(c, 0.5),
    "clean · far (card ~25% of frame)": lambda c: phone_frame(c, 0.3),
    "rotated 15°": lambda c: rotate(phone_frame(c, 0.5), 15),
    "rotated 90°": lambda c: rotate(phone_frame(c, 0.5), 90),
    "tilted 20% perspective": lambda c: tilt(phone_frame(c, 0.5), 0.2),
    "motion/defocus blur": lambda c: cv2.GaussianBlur(phone_frame(c, 0.5), (0, 0), 2.0),
    "low light (35% brightness)": lambda c: (phone_frame(c, 0.5) * 0.35).astype(np.uint8),
    "glare / overexposed": lambda c: cv2.convertScaleAbs(phone_frame(c, 0.5), alpha=0.6, beta=110),
    "sensor noise": lambda c: noise(phone_frame(c, 0.5), 18),
    "heavy JPEG compression": lambda c: jpeg(phone_frame(c, 0.5), 25),
    "combined: far + tilt + blur + low light": lambda c: (cv2.GaussianBlur(tilt(phone_frame(c, 0.35), 0.15), (0, 0), 1.2) * 0.5).astype(np.uint8),
}


def try_decode(img):
    res = {}
    t = time.perf_counter(); txt, *_ = det.detectAndDecode(img); res["opencv"] = (txt, (time.perf_counter() - t) * 1000)
    t = time.perf_counter(); out, _ = wechat.detectAndDecode(img); res["wechat"] = (out[0] if out else "", (time.perf_counter() - t) * 1000)
    return res


rows, summary = [], {}
for card in CARDS:
    img = cv2.imread(os.path.join(OUT, f"S1-SA-01_card_{card}.png"))
    passed = 0
    for cond, fn in CONDITIONS.items():
        frame = fn(img)
        r = try_decode(frame)
        ok_cv = r["opencv"][0] == URL
        ok_wc = r["wechat"][0] == URL
        best_ms = min([ms for (txt, ms) in r.values() if txt == URL], default=None)
        ok = (ok_cv or ok_wc) and best_ms is not None and best_ms < 1000
        passed += ok
        rows.append({"card": card, "condition": cond, "opencv": ok_cv, "wechat": ok_wc,
                     "opencv_ms": round(r["opencv"][1], 1), "wechat_ms": round(r["wechat"][1], 1), "pass": ok})
    summary[card] = f"{passed}/{len(CONDITIONS)}"

with open(os.path.join(OUT, "scan_test_results.json"), "w") as f:
    json.dump({"url": URL, "summary": summary, "rows": rows}, f, indent=2)

print(f"Expected URL: {URL}\n")
print(f"{'card':16} {'condition':42} {'OpenCV':>8} {'WeChat':>8} {'ms(cv/wc)':>14}  result")
for r in rows:
    print(f"{r['card']:16} {r['condition']:42} {'✓' if r['opencv'] else '✗':>8} {'✓' if r['wechat'] else '✗':>8} "
          f"{r['opencv_ms']:>6}/{r['wechat_ms']:<7}  {'PASS' if r['pass'] else 'FAIL'}")
print("\nSummary:", summary)
