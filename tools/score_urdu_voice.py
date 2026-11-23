"""Scores the Urdu voice test results (S1-KF-06). Standard library only.

Usage: python tools/score_urdu_voice.py docs/urdu-voice/results.csv
Rules are in docs/urdu-voice/phrases.md (placeholders, register #42). Prints a table and the verdict;
exit code 0 always (the verdict is a result, not an error), 2 if the file is malformed.
"""
from __future__ import annotations

import csv
import sys
from collections import defaultdict

RESULTS = {"exact", "partial", "wrong", "none"}
MIN_PHONES = 3
EXACT_MIN, ACCEPT_MIN = 0.60, 0.80


class ScoreError(ValueError):
    pass


def score(rows: list[dict]) -> dict:
    phones: dict[str, list[dict]] = defaultdict(list)
    for i, r in enumerate(rows, start=2):
        if (r.get("phone") or "").strip().lower() in ("", "example phone"):
            continue  # skip blank and the example row
        res = (r.get("result") or "").strip().lower()
        if res not in RESULTS:
            raise ScoreError(f"line {i}: result must be one of {sorted(RESULTS)}, got {res!r}")
        if (r.get("sr_supported") or "").strip().lower() not in ("yes", "no"):
            raise ScoreError(f"line {i}: sr_supported must be yes or no")
        phones[r["phone"].strip()].append({**r, "result": res})
    table = []
    for name, rs in phones.items():
        n = len(rs)
        exact = sum(r["result"] == "exact" for r in rs)
        accepted = exact + sum(r["result"] == "partial" for r in rs)
        sr = all(r["sr_supported"].strip().lower() == "yes" for r in rs)
        ok = sr and exact / n >= EXACT_MIN and accepted / n >= ACCEPT_MIN
        table.append({"phone": name, "phrases": n, "exact_pct": round(100 * exact / n), "accepted_pct": round(100 * accepted / n),
                      "sr_supported": sr, "tts_ur": rs[0].get("tts_ur_supported", "").strip().lower(), "ok": ok})
    oks = sum(t["ok"] for t in table)
    if len(table) < MIN_PHONES:
        verdict = "INCOMPLETE"
    elif oks == len(table):
        verdict = "SUPPORTED"
    elif oks == 0:
        verdict = "UNSUPPORTED"
    else:
        verdict = "PARTIAL"
    return {"phones": table, "verdict": verdict, "min_phones": MIN_PHONES}


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    try:
        with open(argv[1], encoding="utf-8", newline="") as f:
            out = score(list(csv.DictReader(f)))
    except (OSError, ScoreError) as e:
        print("ERROR:", e)
        return 2
    print(f"{'phone':28} {'n':>3} {'exact%':>7} {'accepted%':>10} {'speech':>7} {'ur tts':>7}  OK")
    for t in out["phones"]:
        print(f"{t['phone'][:28]:28} {t['phrases']:>3} {t['exact_pct']:>7} {t['accepted_pct']:>10} {str(t['sr_supported']):>7} {t['tts_ur'] or '-':>7}  {'yes' if t['ok'] else 'NO'}")
    print(f"\nPhones tested: {len(out['phones'])} (minimum {out['min_phones']})")
    print("VERDICT:", out["verdict"])
    if out["verdict"] in ("PARTIAL", "UNSUPPORTED"):
        print("FR-VCE-08 applies on the affected devices: continue in Urdu by touch and text, tell the customer once.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
