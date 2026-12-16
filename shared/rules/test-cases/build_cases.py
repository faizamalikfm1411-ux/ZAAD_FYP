"""Writes cases.json. Expectations are written BY HAND from the SRS rules, not copied from engine output."""
import json
from pathlib import Path

V = "verified"
cases = []
def case(id, desc, ings, allergens, status, matches=(), traces=(), reasons=(), data=V, dish_traces=(), profile=True, tags=None):
    dish = {"ingredients": ings, "dataStatus": data}
    if tags is not None:
        dish["allergens"] = tags
    if dish_traces:
        dish["traces"] = [{"allergenId": a, "flag": f} for a, f in dish_traces]
    cases.append({
        "id": id, "description": desc,
        "input": {"dish": dish, "profile": {"allergens": allergens} if profile else None},
        "expect": {"status": status, "matches": sorted(matches), "traces": sorted(traces), "reasons": sorted(reasons)},
    })

# SAFE
case("C01", "no allergens declared, plain dish", ["rice", "chicken"], [], "SAFE")
case("C02", "allergen declared, not in dish", ["rice", "chicken"], ["dairy"], "SAFE")
case("C03", "trace flag for an allergen the user does not have", ["rice"], ["dairy"], "SAFE", dish_traces=[("nuts", "shared_fryer")])
# DANGER: direct and hidden names
case("C04", "direct name: paneer is dairy", ["paneer tikka"], ["dairy"], "DANGER", matches=[("dairy", "paneer")])
case("C05", "hidden name: ghee is dairy", ["rice", "ghee"], ["dairy"], "DANGER", matches=[("dairy", "ghee")])
case("C06", "hidden name: maida is gluten", ["maida"], ["gluten"], "DANGER", matches=[("gluten", "maida")])
case("C07", "hidden name: mayonnaise is eggs", ["mayonnaise"], ["eggs"], "DANGER", matches=[("eggs", "mayonnaise")])
case("C08", "hidden name: tahini is sesame", ["tahini sauce"], ["sesame"], "DANGER", matches=[("sesame", "tahini")])
case("C09", "hidden name: almond is nuts", ["almond slivers"], ["nuts"], "DANGER", matches=[("nuts", "almond")])
case("C10", "hidden name: soy sauce is soy", ["soy sauce"], ["soy"], "DANGER", matches=[("soy", "soy sauce")])
case("C11", "hidden name: anchovy is fish", ["anchovy paste"], ["fish"], "DANGER", matches=[("fish", "anchovy")])
case("C12", "hidden name: shrimp is shellfish", ["shrimp"], ["shellfish"], "DANGER", matches=[("shellfish", "shrimp")])
case("C13", "hidden name: sulphur dioxide is sulfites", ["dried apricot (sulphur dioxide)"], ["sulfites"], "DANGER", matches=[("sulfites", "sulphur dioxide")])
case("C14", "hidden name: mustard oil is mustard", ["mustard oil"], ["mustard"], "DANGER", matches=[("mustard", "mustard oil")])
# Matching rules
case("C15", "case and extra spaces ignored", ["  PANEER   Tikka "], ["dairy"], "DANGER", matches=[("dairy", "paneer")])
case("C16", "plural form matches", ["eggs", "rice"], ["eggs"], "DANGER", matches=[("eggs", "eggs")])
case("C17", "whole words only: butternut is not butter", ["butternut squash"], ["dairy"], "SAFE")
case("C18", "multi-word term: egg wash", ["egg wash"], ["eggs"], "DANGER", matches=[("eggs", "egg wash")])
case("C19", "two allergens in one dish", ["wheat flour", "milk"], ["gluten", "dairy"], "DANGER", matches=[("dairy", "milk"), ("gluten", "flour"), ("gluten", "wheat")])
case("C20", "only the user's allergens are reported", ["flour", "milk"], ["dairy"], "DANGER", matches=[("dairy", "milk")])
# CAUTION
case("C21", "may contain traces of user's allergen", ["rice"], ["nuts"], "CAUTION", traces=[("nuts", "may_contain_traces")], dish_traces=[("nuts", "may_contain_traces")])
case("C22", "shared fryer", ["fries"], ["gluten"], "CAUTION", traces=[("gluten", "shared_fryer")], dish_traces=[("gluten", "shared_fryer")])
case("C23", "DANGER wins over a trace", ["milk"], ["dairy"], "DANGER", matches=[("dairy", "milk")], traces=[("dairy", "shared_kitchen")], dish_traces=[("dairy", "shared_kitchen")])
# UNAVAILABLE: never SAFE
case("C24", "missing ingredients", [], ["dairy"], "UNAVAILABLE", reasons=["missing_ingredients"])
case("C25", "unverified data", ["rice"], ["dairy"], "UNAVAILABLE", reasons=["unverified_data"], data="draft")
case("C26", "stale data", ["rice"], ["dairy"], "UNAVAILABLE", reasons=["stale_data"], data="stale")
case("C27", "no profile", ["rice"], [], "UNAVAILABLE", reasons=["no_profile"], profile=False)
case("C28", "unknown allergen id in profile (e.g. 'peanuts')", ["rice"], ["peanuts"], "UNAVAILABLE", reasons=["unknown_allergen_id"])
case("C29", "DANGER wins over stale data", ["milk"], ["dairy"], "DANGER", matches=[("dairy", "milk")], reasons=["stale_data"], data="stale")
case("C30", "blank ingredient is invalid data", ["rice", "  "], ["dairy"], "UNAVAILABLE", reasons=["invalid_dish_data"])

# ---- Week 4 additions (C31-C60) ----
case("C31", "Urdu ingredient: cashew", ["چاول", "کاجو"], ["nuts"], "DANGER", matches=[("nuts", "کاجو")])
case("C32", "Urdu ingredient: milk", ["دودھ"], ["dairy"], "DANGER", matches=[("dairy", "دودھ")])
case("C33", "Urdu whole-token: 'تلی ہوئی مچھلی' (fried fish) is not sesame", ["تلی ہوئی مچھلی"], ["sesame"], "SAFE")
case("C34", "Urdu ingredient: sesame (til)", ["تل"], ["sesame"], "DANGER", matches=[("sesame", "تل")])
case("C35", "allergen tag declared on dish, benign ingredients", ["rice"], ["fish"], "DANGER", matches=[("fish", "declared_tag")], tags=["fish"])
case("C36", "declared tag for an allergen the user does not have", ["rice"], ["dairy"], "SAFE", tags=["fish"])
case("C37", "unknown allergen id declared on dish", ["rice"], ["dairy"], "UNAVAILABLE", reasons=["invalid_dish_data"], tags=["peanuts"])
case("C38", "tag and ingredient both match", ["milk"], ["dairy"], "DANGER", matches=[("dairy", "milk"), ("dairy", "declared_tag")], tags=["dairy"])
case("C39", "compound: peanut butter flags dairy via butter (conservative)", ["peanut butter"], ["dairy"], "DANGER", matches=[("dairy", "butter")])
case("C40", "peanut is covered by the nuts category (decision 23 Nov 2026)", ["peanut"], ["nuts"], "DANGER", matches=[("nuts", "peanut")])
case("C41", "whole word: doughnuts is not nuts", ["doughnuts"], ["nuts"], "SAFE")
case("C42", "whole word: eggplant is not egg", ["eggplant"], ["eggs"], "SAFE")
case("C43", "egg-free mayonnaise is still flagged (conservative)", ["egg-free mayonnaise"], ["eggs"], "DANGER", matches=[("eggs", "egg"), ("eggs", "mayonnaise")])
case("C44", "comma-separated single string", ["flour, butter"], ["dairy"], "DANGER", matches=[("dairy", "butter")])
case("C45", "upper case", ["MILK"], ["dairy"], "DANGER", matches=[("dairy", "milk")])
case("C46", "soybean direct name (closed register #21 in S3-KF-14)", ["soybean oil"], ["soy"], "DANGER", matches=[("soy", "soybean")])
case("C47", "two profile allergens, only dairy present", ["ghee"], ["dairy", "gluten"], "DANGER", matches=[("dairy", "ghee")])
case("C48", "hidden name: whey", ["whey protein"], ["dairy"], "DANGER", matches=[("dairy", "whey")])
case("C49", "hidden name: sodium metabisulfite", ["sodium metabisulfite"], ["sulfites"], "DANGER", matches=[("sulfites", "sodium metabisulfite")])
case("C50", "hidden name: prawn paste", ["prawn paste"], ["shellfish"], "DANGER", matches=[("shellfish", "prawn paste")])
case("C51", "trace: shared kitchen", ["rice"], ["nuts"], "CAUTION", traces=[("nuts", "shared_kitchen")], dish_traces=[("nuts", "shared_kitchen")])
case("C52", "two trace flags, same allergen", ["rice"], ["nuts"], "CAUTION", traces=[("nuts", "shared_fryer"), ("nuts", "shared_utensils")], dish_traces=[("nuts", "shared_utensils"), ("nuts", "shared_fryer")])
case("C53", "unknown trace flag", ["rice"], ["nuts"], "UNAVAILABLE", reasons=["invalid_dish_data"], dish_traces=[("nuts", "contains_unicorns")])
case("C54", "trace with unknown allergen id", ["rice"], ["nuts"], "UNAVAILABLE", reasons=["invalid_dish_data"], dish_traces=[("peanuts", "shared_fryer")])
case("C55", "two data problems at once", [], ["dairy"], "UNAVAILABLE", reasons=["missing_ingredients", "stale_data"], data="stale")
case("C56", "stale data beats CAUTION", ["rice"], ["nuts"], "UNAVAILABLE", traces=[("nuts", "shared_fryer")], reasons=["stale_data"], data="stale", dish_traces=[("nuts", "shared_fryer")])
case("C57", "duplicate profile ids give one match", ["milk"], ["dairy", "dairy"], "DANGER", matches=[("dairy", "milk")])
case("C58", "DANGER wins over an unknown profile id; reason kept", ["milk"], ["dairy", "peanuts"], "DANGER", matches=[("dairy", "milk")], reasons=["unknown_allergen_id"])
case("C59", "non-string ingredient is invalid data", ["rice", 5], ["dairy"], "UNAVAILABLE", reasons=["invalid_dish_data"])
case("C60", "no profile hides nothing: UNAVAILABLE, not SAFE", ["milk"], [], "UNAVAILABLE", reasons=["no_profile"], profile=False)

# ---- Peanut decision (23 Nov 2026): C61-C68 ----
case("C61", "peanut oil", ["peanut oil"], ["nuts"], "DANGER", matches=[("nuts", "peanut")])
case("C62", "Urdu: peanut oil (longest term wins)", ["مونگ پھلی کا تیل"], ["nuts"], "DANGER", matches=[("nuts", "مونگ پھلی کا تیل")])
case("C63", "plural: groundnuts", ["groundnuts"], ["nuts"], "DANGER", matches=[("nuts", "groundnut")])
case("C64", "generic: nut topping", ["nut topping"], ["nuts"], "DANGER", matches=[("nuts", "nut")])
case("C65", "tree nut named in open question 1: hazelnut", ["hazelnut spread"], ["nuts"], "DANGER", matches=[("nuts", "hazelnut")])
case("C66", "peanut butter hits nuts and dairy", ["peanut butter"], ["nuts", "dairy"], "DANGER", matches=[("dairy", "butter"), ("nuts", "peanut")])
case("C67", "coconut milk is not treated as nuts or dairy-nut (coconut not covered, documented)", ["coconut milk"], ["nuts"], "SAFE")
case("C68", "whole word: nutmeg is not a nut", ["nutmeg"], ["nuts"], "SAFE")

# ---- S3-KF-14 Guardian v1.1 additions (C69-C80) ----
case("C69", "direct name plural: prawns is shellfish", ["prawns", "rice"], ["shellfish"], "DANGER", matches=[("shellfish", "prawn")])
case("C70", "direct name: crab is shellfish", ["crab meat"], ["shellfish"], "DANGER", matches=[("shellfish", "crab")])
case("C71", "direct name plural: soybeans is soy", ["roasted soybeans"], ["soy"], "DANGER", matches=[("soy", "soybean")])
case("C72", "Urdu ingredient: soybean oil", ["سویا بین کا تیل"], ["soy"], "DANGER", matches=[("soy", "سویا بین")])
case("C73", "Urdu ingredient: crab", ["کیکڑا"], ["shellfish"], "DANGER", matches=[("shellfish", "کیکڑا")])
case("C74", "Urdu ZWNJ compound ingredient: peanut", ["مونگ\u200cپھلی"], ["nuts"], "DANGER", matches=[("nuts", "مونگ پھلی")])
case("C75", "Urdu comma-separated ingredients: flour before Urdu comma", ["آٹا، مکھن"], ["gluten"], "DANGER", matches=[("gluten", "آٹا")])
case("C76", "Roman-Urdu hidden name: atta is gluten", ["whole wheat atta"], ["gluten"], "DANGER", matches=[("gluten", "atta"), ("gluten", "wheat")])
case("C77", "Roman-Urdu hidden name: til is sesame", ["til chutney"], ["sesame"], "DANGER", matches=[("sesame", "til")])
case("C78", "missing dataStatus with empty profile is UNAVAILABLE, never SAFE", ["rice"], [], "UNAVAILABLE", reasons=["unverified_data"], data=None)
case("C79", "stale data with empty profile is UNAVAILABLE, never SAFE", ["rice"], [], "UNAVAILABLE", reasons=["stale_data"], data="stale")
case("C80", "missing ingredients with empty profile is UNAVAILABLE, never SAFE", [], [], "UNAVAILABLE", reasons=["missing_ingredients"])

# ---- Approved Urdu gluten (gandum) & wheat additions (C81-C84) ----
case("C81", "Urdu ingredient: wheat (gandum) is gluten", ["گندم"], ["gluten"], "DANGER", matches=[("gluten", "گندم")])
case("C82", "Urdu ZWNJ compound ingredient: wheat (gandum)", ["گندم\u200cروٹی"], ["gluten"], "DANGER", matches=[("gluten", "گندم")])
case("C83", "Urdu comma-separated ingredients: wheat (gandum) with Urdu punctuation", ["چاول، گندم۔"], ["gluten"], "DANGER", matches=[("gluten", "گندم")])
case("C84", "direct name: wheat is gluten", ["wheat"], ["gluten"], "DANGER", matches=[("gluten", "wheat")])

out = Path(__file__).with_name("cases.json")
out.write_text(json.dumps({"version": 1, "count": len(cases), "cases": cases}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(len(cases), "cases")
