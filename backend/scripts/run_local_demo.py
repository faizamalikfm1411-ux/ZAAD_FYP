"""Run the full unified ZAAD FastAPI backend locally with an in-memory MongoDB (mongomock).

Starts Faiza's canonical backend (PR #66: auth, profile, menu, Allergy Guardian v0.5.0,
calorie intake, rules) + Events API + Khansa's Taste Memory + ARIA Chat + Proactive ARIA +
Personalized Greetings + Google Auth on http://127.0.0.1:8000 with pre-seeded bilingual
dishes and synthetic demo accounts — no external MongoDB credentials required.

Usage:
    python backend/scripts/run_local_demo.py
"""
from __future__ import annotations

import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Safe local-only dev secret and CORS defaults before importing app modules.
os.environ.setdefault("JWT_SECRET", "zaad-local-demo-jwt-secret-key-at-least-32-bytes")
os.environ.setdefault("CORS_ORIGINS", "http://localhost:5173,https://localhost:5173,http://127.0.0.1:5173")
os.environ.setdefault("MEMORY_STORE", "mongo")

import mongomock  # noqa: E402
import uvicorn  # noqa: E402

from app import auth, db, stores  # noqa: E402
from app.main import app  # noqa: E402
from app.schemas import Dish, LocalizedText, Nutrition, Profile, User  # noqa: E402


def _seed_local_database() -> None:
    now = datetime.now(timezone.utc)
    client = mongomock.MongoClient()
    local_db = client["zaad_local"]
    # Point app.db at our in-memory mongomock database.
    db._client = client  # type: ignore[attr-defined]
    db.get_db = lambda: local_db  # type: ignore[assignment]
    stores.get_db = lambda: local_db  # type: ignore[assignment]
    stores.ensure_indexes()

    dishes = [
        Dish(
            id="classic-cheese-burger",
            name=LocalizedText(en="Classic Cheese Burger", ur="کلاسک چیز برگر"),
            description=LocalizedText(
                en="Grilled beef patty, cheddar, lettuce and tomato.",
                ur="گرل بیف، پنیر، سلاد پتہ اور ٹماٹر۔",
            ),
            ingredients=["bun", "wheat flour", "beef patty", "cheese", "lettuce", "tomato"],
            ingredients_ur=["بن", "گندم کا آٹا", "بیف پیٹی", "پنیر", "سلاد پتہ", "ٹماٹر"],
            allergen_ids=["gluten", "dairy"],
            trace_flags=[],
            nutrition=Nutrition(calories_kcal=610, protein_g=28, carbs_g=40, fat_g=30, fiber_g=3, sugar_g=6),
            category="Fast Food",
            thumbnail_url="/dishes/classic-cheese-burger.png",
            poster_url="/dishes/classic-cheese-burger.png",
            glb_url="/models/burger_classic.glb",
            lifecycle_state="live",
            updated_at=now,
        ),
        Dish(
            id="pepperoni-pizza",
            name=LocalizedText(en="Pepperoni Pizza", ur="پیپرونی پیزا"),
            description=LocalizedText(
                en="Thin crust with beef pepperoni and mozzarella.",
                ur="بیف پیپرونی اور موزریلا کے ساتھ پتلا کرسٹ۔",
            ),
            ingredients=["wheat flour", "tomato sauce", "mozzarella", "beef pepperoni", "oregano"],
            ingredients_ur=["گندم کا آٹا", "ٹماٹر ساس", "موزریلا پنیر", "بیف پیپرونی", "اوریگانو"],
            allergen_ids=["gluten", "dairy"],
            trace_flags=[],
            nutrition=Nutrition(calories_kcal=520, protein_g=22, carbs_g=48, fat_g=16, fiber_g=3, sugar_g=5),
            category="Fast Food",
            thumbnail_url="/dishes/pepperoni-pizza.png",
            poster_url="/dishes/pepperoni-pizza.png",
            glb_url="/models/pizza_pepperoni.glb",
            lifecycle_state="live",
            updated_at=now,
        ),
        Dish(
            id="chicken-karahi",
            name=LocalizedText(en="Chicken Karahi", ur="چکن کڑاہی"),
            description=LocalizedText(
                en="Wok-cooked chicken with tomato, ginger and green chilli.",
                ur="ٹماٹر، ادرک اور ہری مرچ کے ساتھ کڑاہی چکن۔",
            ),
            ingredients=["chicken", "tomato", "ginger", "garlic", "green chilli", "oil", "coriander"],
            ingredients_ur=["چکن", "ٹماٹر", "ادرک", "لہسن", "ہری مرچ", "تیل", "دھنیا"],
            allergen_ids=[],
            trace_flags=[],
            nutrition=Nutrition(calories_kcal=650, protein_g=46, carbs_g=18, fat_g=42, fiber_g=4, sugar_g=5),
            category="Pakistani Food",
            thumbnail_url="/dishes/chicken-karahi.jpg",
            poster_url="/dishes/chicken-karahi.jpg",
            glb_url="",
            lifecycle_state="live",
            updated_at=now,
        ),
        Dish(
            id="chicken-biryani",
            name=LocalizedText(en="Chicken Biryani", ur="چکن بریانی"),
            description=LocalizedText(
                en="Fragrant basmati rice layered with spiced chicken.",
                ur="خوشبودار باسمتی چاول اور مصالحے دار چکن۔",
            ),
            ingredients=["basmati rice", "chicken", "onion", "tomato", "biryani spices", "mint"],
            ingredients_ur=["باسمتی چاول", "چکن", "پیاز", "ٹماٹر", "بریانی مصالحہ", "پودینہ"],
            allergen_ids=[],
            trace_flags=["shared_kitchen"],
            nutrition=Nutrition(calories_kcal=720, protein_g=38, carbs_g=86, fat_g=22, fiber_g=3, sugar_g=4),
            category="Pakistani Food",
            thumbnail_url="/dishes/chicken-biryani.png",
            poster_url="/dishes/chicken-biryani.png",
            glb_url="",
            lifecycle_state="live",
            updated_at=now,
        ),
        Dish(
            id="green-salad-bowl",
            name=LocalizedText(en="Green Salad Bowl", ur="گرین سلاد باؤل"),
            description=LocalizedText(
                en="Chicken breast, rice, greens and cherry tomatoes.",
                ur="چکن بریسٹ، چاول، سبزیاں اور چیری ٹماٹر۔",
            ),
            ingredients=["chicken breast", "basmati rice", "cherry tomatoes", "broccoli", "olive oil", "garlic", "herbs"],
            ingredients_ur=["چکن بریسٹ", "باسمتی چاول", "چیری ٹماٹر", "بروکولی", "زیتون کا تیل", "لہسن", "جڑی بوٹیاں"],
            allergen_ids=[],
            trace_flags=[],
            nutrition=Nutrition(calories_kcal=420, protein_g=42, carbs_g=38, fat_g=12, fiber_g=6, sugar_g=4),
            category="Fast Food",
            thumbnail_url="/dishes/green-salad-bowl.png",
            poster_url="/dishes/green-salad-bowl.png",
            glb_url="",
            lifecycle_state="live",
            updated_at=now,
        ),
        Dish(
            id="gulab-jamun",
            name=LocalizedText(en="Gulab Jamun", ur="گلاب جامن"),
            description=LocalizedText(
                en="Warm milk dumplings in rose syrup.",
                ur="گلاب کے شیرے میں گرم گلاب جامن۔",
            ),
            ingredients=["milk powder", "flour", "ghee", "sugar syrup", "cardamom"],
            ingredients_ur=["خشک دودھ", "میدہ", "گھی", "چینی کا شیرہ", "الائچی"],
            allergen_ids=["dairy", "gluten"],
            trace_flags=["may_contain_traces"],
            nutrition=Nutrition(calories_kcal=340, protein_g=5, carbs_g=52, fat_g=12, fiber_g=1, sugar_g=38),
            category="Desserts",
            thumbnail_url="/dishes/gulab-jamun.png",
            poster_url="/dishes/gulab-jamun.png",
            glb_url="",
            lifecycle_state="live",
            updated_at=now,
        ),
    ]
    for dish in dishes:
        stores.upsert_dish(dish)

    # Synthetic staging/demo accounts matching Faiza's specification.
    accounts = [
        ("profile_a@example.com", "DemoPass123!", ["dairy", "gluten"], 1000, "weight_loss", "en"),
        ("profile_b@example.com", "DemoPass123!", ["nuts", "sesame"], 1500, "maintenance", "en"),
        ("demo.customer@example.com", "DemoPass123!", [], 2000, "maintenance", "en"),
    ]
    for email, pw, allergens, goal, diet, lang in accounts:
        uid = uuid.uuid4().hex
        stores.create_user(User(id=uid, email=email, password_hash=auth.hash_password(pw), created_at=now))
        stores.save_profile(Profile(
            user_id=uid,
            allergen_ids=allergens,
            calorie_goal=goal,
            diet_type=diet,
            language=lang,
            profile_complete=True,
            updated_at=now,
        ))


if __name__ == "__main__":
    _seed_local_database()
    port = int(os.environ.get("PORT", "8000"))
    print(f"ZAAD unified canonical backend running on http://127.0.0.1:{port}")
    print("Seeded accounts (password: DemoPass123!):")
    print("  - demo.customer@example.com (no allergens, 2000 kcal — burger & pizza SAFE for Mode 1/2)")
    print("  - profile_a@example.com     (dairy + gluten, 1000 kcal, weight_loss)")
    print("  - profile_b@example.com     (nuts + sesame, 1500 kcal, maintenance)")
    uvicorn.run(app, host="127.0.0.1", port=port)
