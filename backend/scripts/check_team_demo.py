"""Exercise only the disposable local team demo."""
import json
import secrets
from urllib.request import Request, urlopen


def check():
    base = "http://127.0.0.1:8012"
    for allergens, expected in [([], "SAFE"), (["dairy"], "DANGER")]:
        headers = {"Content-Type": "application/json", "Origin": "http://localhost:5173"}

        def call(path, body=None, method=None):
            data = json.dumps(body).encode() if body is not None else None
            with urlopen(Request(base + path, data, headers, method=method), timeout=10) as response:
                assert response.headers["Access-Control-Allow-Origin"] == headers["Origin"]
                return json.load(response)

        credentials = dict(email=secrets.token_hex(8) + "@example.test", password=secrets.token_hex(16))
        call("/auth/register", credentials)
        headers["Authorization"] = "Bearer " + call("/auth/login", credentials)["token"]
        call("/profile", dict(allergenIds=allergens, dietType="maintenance",
                              calorieGoal=2000, language="en"), "PUT")
        assert call("/profile")["allergenIds"] == allergens
        menu = {dish["id"]: dish for dish in call("/menu")["dishes"]}
        assert menu["dish-pizza"]["glbUrl"] == "/models/pizza_pepperoni.glb"
        pizza = dict(dishId="dish-pizza")
        assert call("/allergy/check", pizza)["status"] == expected
        if allergens:
            assert call("/allergy/check", dict(dishId="dish-burger"))["status"] == "CAUTION"
        else:
            assert call("/intake/evaluate", pizza)["remainingAfter"] == 1280
            entry = dict(**pizza, idempotencyKey=secrets.token_hex(12))
            assert call("/intake/confirm", entry)["applied"]
            assert not call("/intake/confirm", entry)["applied"]
        assert call("/intake/today")["remaining"] == (2000 if allergens else 1280)
        for language in ("en", "ur"):
            assert call("/aria/message", dict(message="Menu", inputMode="text", language=language))["reply"]
        print(expected, "profile passed")


if __name__ == "__main__":
    check()
