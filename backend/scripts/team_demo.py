"""Local synthetic demo only. Run python -m scripts.team_demo from backend."""
from datetime import datetime, timezone
from pathlib import Path
import secrets

import mongomock
import uvicorn


def create_demo():
    from app import db, stores
    from app.config import settings
    from app.main import app
    from scripts.seed_dishes import load_dishes

    settings.jwt_secret = secrets.token_hex(32)
    settings.llm_provider = "none"
    settings.memory_store = "none"
    settings.mongodb_db = "zaad_demo"
    db._client = mongomock.MongoClient()
    seed = Path(__file__).resolve().parents[1] / "seed" / "dishes.staging-test.json"
    now = datetime.now(timezone.utc)
    for dish in load_dishes(seed):
        dish.updated_at = now
        dish.glb_url = ""
        dish.poster_url = ""
        stores.upsert_dish(dish)

    from app.schemas import Dish, Nutrition
    for key, name, ur, model, calories, ingredients, allergens, flags in [
        ("burger", "Classic Burger", "کلاسک برگر", "burger_classic", 570,
         ["beef", "wheat bun", "lettuce"], ["gluten"], ["shared_kitchen"]),
        ("pizza", "Pepperoni Pizza", "پیپرونی پیزا", "pizza_pepperoni", 720,
         ["wheat", "mozzarella", "tomato"], ["gluten", "dairy"], []),
    ]:
        stores.upsert_dish(Dish(
            id="dish-" + key, name={"en": name, "ur": ur},
            description={"en": "Demo only. Synthetic nutrition and allergens.",
                         "ur": "صرف ڈیمو کے لیے۔ غذائی اور الرجی کی معلومات فرضی ہیں۔"},
            ingredients=ingredients, allergen_ids=allergens, trace_flags=flags,
            nutrition=Nutrition(calories_kcal=calories, protein_g=24, carbs_g=60,
                                fat_g=22, fiber_g=3, sugar_g=4),
            category="Fast Food", thumbnail_url="/icons/icon-192.png",
            poster_url="/icons/icon-192.png", glb_url=f"/models/{model}.glb",
            lifecycle_state="live", updated_at=now,
        ))
    return app


if __name__ == "__main__":
    uvicorn.run(create_demo(), host="127.0.0.1", port=8012)
