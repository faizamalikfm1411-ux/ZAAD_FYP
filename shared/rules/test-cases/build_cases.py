"""Writes cases.json. Expectations are written BY HAND from the SRS rules, not copied from engine output."""
import json
from pathlib import Path

V = "verified"
cases = []
def case(id, desc, ings, allergens, status, matches=(), traces=(), reasons=(), data=V, dish_traces=(), profile=True):
    dish = {"ingredients": ings, "dataStatus": data}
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
case("C19", "two allergens in one dish", ["wheat flour", "milk"], ["gluten", "dairy"], "DANGER", matches=[("dairy", "milk"), ("gluten", "flour")])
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

out = Path(__file__).with_name("cases.json")
out.write_text(json.dumps({"version": 1, "count": len(cases), "cases": cases}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(len(cases), "cases")
