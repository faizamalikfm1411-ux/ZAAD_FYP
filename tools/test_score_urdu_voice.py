import pytest

from score_urdu_voice import ScoreError, score


def rows(phone, results, sr="yes"):
    return [{"phone": phone, "sr_supported": sr, "tts_ur_supported": "yes", "result": r, "phrase_id": f"P{i:02}"} for i, r in enumerate(results, 1)]


GOOD = ["exact"] * 10 + ["partial"] * 2     # 83% exact
BAD = ["none"] * 12


def test_supported():
    r = score(rows("a", GOOD) + rows("b", GOOD) + rows("c", GOOD))
    assert r["verdict"] == "SUPPORTED"


def test_partial():
    r = score(rows("a", GOOD) + rows("b", GOOD) + rows("c", BAD))
    assert r["verdict"] == "PARTIAL"


def test_unsupported_when_no_speech_api():
    r = score(rows("a", GOOD, sr="no") + rows("b", BAD, sr="no") + rows("c", BAD, sr="no"))
    assert r["verdict"] == "UNSUPPORTED"


def test_incomplete_with_two_phones():
    assert score(rows("a", GOOD) + rows("b", GOOD))["verdict"] == "INCOMPLETE"


def test_threshold_edges():
    just_ok = ["exact"] * 8 + ["partial"] * 1 + ["wrong"] * 3        # 8/12 = 67% exact, 9/12 = 75% accepted -> NOT ok
    assert score(rows("a", just_ok) + rows("b", just_ok) + rows("c", just_ok))["verdict"] == "UNSUPPORTED"
    ok = ["exact"] * 8 + ["partial"] * 2 + ["wrong"] * 2             # 67% exact, 83% accepted -> ok
    assert score(rows("a", ok) + rows("b", ok) + rows("c", ok))["verdict"] == "SUPPORTED"


def test_example_row_and_blank_skipped():
    ex = [{"phone": "Example Phone", "sr_supported": "yes", "result": "exact"}]
    assert score(ex)["phones"] == []


def test_bad_result_rejected():
    with pytest.raises(ScoreError):
        score(rows("a", ["great"]))
