"""Smart Recommendation ranking (UC-06, FR-REC-01 to 09)."""
import pytest

from app.memory import derive_fingerprint
from app.recommend import daypart, parse_query, reasons_text, recommend, with_text
from app.recommend.ranking import NO_MATCH


def dish(i, cat, kcal, spice=None, **k):
    d = {"id": i, "nameEn": i.title(), "category": cat, "calories": kcal, "ingredients": ["x"], **k}
    if spice is not None:
        d["spiceLevel"] = spice
    return d


MENU = [dish("biryani", "Pakistani Food", 650, 3), dish("karahi", "Pakistani Food", 550, 2),
        dish("burger", "Fast Food", 720), dish("gulab", "Desserts", 300, 0), dish("salad", "Pakistani Food", 250, 0)]
ALL_SAFE = lambda d: "SAFE"  # noqa: E731
KW = dict(goal=2000, remaining=2000, fingerprint=None, hour=13)


def ids(r):
    return [i["dishId"] for i in r["items"]]


def test_danger_caution_and_unavailable_are_never_recommended():
    verdict = {"biryani": "DANGER", "karahi": "CAUTION", "burger": "UNAVAILABLE"}.get
    r = recommend(MENU, lambda d: verdict(d["id"], "SAFE"), **KW)
    assert set(ids(r)) <= {"gulab", "salad"}
    assert not {"biryani", "karahi", "burger"} & set(ids(r))


def test_all_dishes_blocked_is_no_match_with_message():
    r = with_text(recommend(MENU, lambda d: "DANGER", **KW), "en")
    assert r["status"] == "NO_MATCH" and r["items"] == [] and r["message"] == NO_MATCH["en"]
    assert with_text(recommend(MENU, lambda d: "DANGER", **KW), "ur")["message"] == NO_MATCH["ur"]


def test_over_budget_dishes_are_excluded():
    r = recommend(MENU, ALL_SAFE, goal=2000, remaining=500, fingerprint=None, hour=13)
    assert set(ids(r)) <= {"gulab", "salad"}


def test_exactly_on_budget_is_allowed():
    r = recommend([dish("a", "Desserts", 500)], ALL_SAFE, goal=2000, remaining=500, fingerprint=None, hour=13)
    assert ids(r) == ["a"]


def test_no_goal_skips_the_budget_filter_and_invents_no_default():
    r = recommend(MENU, ALL_SAFE, goal=None, remaining=None, fingerprint=None, hour=13, limit=10)
    assert len(ids(r)) == 5


def test_incomplete_dishes_are_excluded():
    broken = [{"id": "x", "nameEn": "X", "category": "Desserts", "calories": None, "ingredients": ["a"]},
              {"id": "y", "nameEn": "Y", "category": "Desserts", "calories": 100, "ingredients": []},
              {"id": "z", "category": "Desserts", "calories": 100, "ingredients": ["a"]}, dish("ok", "Desserts", 100)]
    assert ids(recommend(broken, ALL_SAFE, **KW)) == ["ok"]


def test_proactive_returns_at_least_one_dish_when_any_exists():
    assert len(recommend(MENU, ALL_SAFE, **KW)["items"]) >= 1


def test_limit_and_stable_order():
    a = recommend(MENU, ALL_SAFE, limit=3, **KW)
    assert len(a["items"]) == 3 and a == recommend(list(reversed(MENU)), ALL_SAFE, limit=3, **KW)


def test_taste_fingerprint_moves_the_ranking():
    get = {d["id"]: d for d in MENU}.get
    fp = derive_fingerprint([{"type": "consumed", "dishId": "gulab"}] * 3, get)
    base = recommend(MENU, ALL_SAFE, **KW)
    liked = recommend(MENU, ALL_SAFE, **{**KW, "fingerprint": fp})
    score = lambda r: next(i["score"] for i in r["items"] if i["dishId"] == "gulab")  # noqa: E731
    base, liked = recommend(MENU, ALL_SAFE, **KW, limit=10), recommend(MENU, ALL_SAFE, **{**KW, "fingerprint": fp}, limit=10)
    assert score(liked) > score(base)
    assert "taste_cuisine" in next(i for i in liked["items"] if i["dishId"] == "gulab")["reasonCodes"]


def test_rejected_dishes_are_not_recommended():
    get = {d["id"]: d for d in MENU}.get
    fp = derive_fingerprint([{"type": "rejected", "dishId": "salad"}], get)
    assert "salad" not in ids(recommend(MENU, ALL_SAFE, **{**KW, "fingerprint": fp}, limit=10))


def test_no_history_gives_neutral_taste():
    a = recommend(MENU, ALL_SAFE, **KW)
    b = recommend(MENU, ALL_SAFE, **{**KW, "fingerprint": derive_fingerprint([], {}.get)})
    assert a == b


@pytest.mark.parametrize("h,part", [(0, "snack"), (4, "snack"), (5, "breakfast"), (10, "breakfast"), (11, "lunch"),
                                    (15, "lunch"), (16, "snack"), (17, "snack"), (18, "dinner"), (22, "dinner"), (23, "snack")])
def test_dayparts(h, part):
    assert daypart(h) == part


@pytest.mark.parametrize("bad", [-1, 24, 1.5, "9", None, True])
def test_bad_hour_rejected(bad):
    with pytest.raises(ValueError):
        daypart(bad)


def test_time_of_day_changes_the_target_meal_size():
    breakfast = recommend(MENU, ALL_SAFE, **{**KW, "hour": 8}, limit=5)  # target 500 kcal
    snack = recommend(MENU, ALL_SAFE, **{**KW, "hour": 16}, limit=5)  # target 300 kcal
    assert ids(breakfast)[0] == "karahi" and ids(snack)[0] == "gulab"


def test_hunger_scales_the_target_and_is_validated():
    low = recommend(MENU, ALL_SAFE, **{**KW, "hunger": 1}, limit=5)  # target 0.6 * 700 = 420
    high = recommend(MENU, ALL_SAFE, **{**KW, "hunger": 5}, limit=5)  # target 1.4 * 700 = 980 (capped by remaining)
    assert ids(low)[0] != ids(high)[0]
    for bad in (0, 6, 2.5, "3", True):
        with pytest.raises(ValueError):
            recommend(MENU, ALL_SAFE, **KW, hunger=bad)


def test_query_filters():
    assert set(ids(recommend(MENU, ALL_SAFE, **KW, query={"light": True}, limit=10))) == {"gulab", "salad"}
    assert set(ids(recommend(MENU, ALL_SAFE, **KW, query={"category": "Desserts"}, limit=10))) == {"gulab"}
    assert set(ids(recommend(MENU, ALL_SAFE, **KW, query={"spicy": True}, limit=10))) == {"biryani", "karahi"}


def test_spicy_request_never_guesses_unknown_spice():
    no_spice = [dish("burger", "Fast Food", 720), dish("fries", "Fast Food", 400)]
    assert recommend(no_spice, ALL_SAFE, **KW, query={"spicy": True})["status"] == "NO_MATCH"


@pytest.mark.parametrize("text,expected", [
    ("show me something spicy", {"spicy": True}),
    ("a light dessert", {"light": True, "category": "Desserts"}),
    ("low calorie please", {"light": True}),
    ("what should I eat", {}),
    ("کوئی ہلکی چیز بتائیں", {"light": True}),
    ("کچھ میٹھا اور ہلکا دکھائیں", {"light": True, "category": "Desserts"}),
    ("مصالحے دار پاکستانی کھانا", {"spicy": True, "category": "Pakistani Food"}),
    ("فاسٹ\u200cفوڈ یا برگر", {"category": "Fast Food"}),
    ("kuch halka aur meetha dikhao", {"light": True, "category": "Desserts"}),
    ("teekha desi food", {"spicy": True, "category": "Pakistani Food"}),
])
def test_parse_query(text, expected):
    assert parse_query(text) == expected


def test_reasons_follow_the_language_and_never_say_safe():
    r = recommend(MENU, ALL_SAFE, **KW)
    en = reasons_text(r["items"][0], "en")
    ur = reasons_text(r["items"][0], "ur")
    assert all("safe" not in t.lower() for t in en)
    assert any("\u0600" <= c <= "\u06ff" for c in "".join(ur)) and not any("kcal" in t for t in ur)
    with pytest.raises(ValueError):
        reasons_text(r["items"][0], "fr")


def test_second_gate_a_dish_the_verdict_blocks_cannot_appear_whatever_the_caller_passes():
    only_blocked = lambda d: "DANGER"  # noqa: E731
    assert recommend(MENU, only_blocked, **KW)["items"] == []
