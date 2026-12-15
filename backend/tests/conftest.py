from datetime import datetime, timezone

import mongomock
import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from app import stores
from app.api import allergy_router, deps, intake_router
from app.config import settings
from app.main import app as main_app

NOW = datetime(2026, 11, 22, 12, 0, tzinfo=timezone.utc)
FRESH, OLD = "2026-11-20T10:00:00Z", "2026-09-01T10:00:00Z"

DISHES = {
    "d1": {"id": "d1", "nameEn": "Chicken Biryani", "ingredients": ["basmati rice", "chicken", "yogurt", "ghee", "onion"],
           "ingredientsUr": ["باسمتی چاول", "چکن", "دہی", "گھی", "پیاز"],
           "allergens": ["dairy"], "traces": [], "calories": 650, "protein": 32, "carbs": 80, "fat": 22, "sugar": 4, "updatedAt": FRESH},
    "d2": {"id": "d2", "nameEn": "Seekh Kebab", "ingredients": ["beef mince", "onion", "spices"],
           "ingredientsUr": ["بیف قیمہ", "پیاز", "مصالحے"], "allergens": [],
           "traces": [{"allergenId": "nuts", "flag": "shared_kitchen"}], "calories": 320, "protein": 28, "carbs": 5, "fat": 20, "sugar": 1, "updatedAt": FRESH},
    "d3": {"id": "d3", "nameEn": "Gulab Jamun", "ingredients": ["milk powder", "flour", "ghee", "sugar syrup"],
           "ingredientsUr": ["خشک دودھ", "آٹا", "گھی", "شیرہ"],
           "allergens": ["dairy", "gluten"], "traces": [], "calories": 400, "protein": 6, "carbs": 62, "fat": 15, "sugar": 45, "updatedAt": FRESH},
    "d4": {"id": "d4", "nameEn": "Chicken Burger", "ingredients": ["bun (flour, sesame)", "chicken patty", "mayonnaise", "lettuce"],
           "ingredientsUr": ["بن (آٹا، تل)", "چکن پیٹی", "مایونیز", "سلاد پتہ"],
           "allergens": ["gluten", "sesame", "eggs"], "traces": [{"allergenId": "gluten", "flag": "shared_fryer"}],
           "calories": 720, "protein": 30, "carbs": 60, "fat": 38, "sugar": 8, "updatedAt": FRESH},
    "d5": {"id": "d5", "nameEn": "Fruit Chaat", "ingredients": ["apple", "banana", "chaat masala"],
           "ingredientsUr": ["سیب", "کیلا", "چاٹ مصالحہ"], "allergens": [], "traces": [],
           "calories": 150, "protein": 2, "carbs": 35, "fat": 1, "sugar": 25, "updatedAt": OLD},
}
PROFILES = {
    "p1": {"allergens": ["dairy", "gluten"], "dailyCalorieGoal": 1800, "dietType": "weight_loss"},
    "p2": {"allergens": ["nuts", "sesame"], "dailyCalorieGoal": 2200, "dietType": "maintenance"},
    "nogoal": {"allergens": [], "dietType": "maintenance"},
}


def _user(request: Request) -> str:
    return request.headers.get("x-test-user", "p1")


class Dicts:
    def __init__(self, d): self.d = d
    def get(self, k): return self.d.get(k)


@pytest.fixture
def make_client():
    def _make(profiles=None):
        app = FastAPI()
        app.include_router(allergy_router)
        app.include_router(intake_router)
        app.dependency_overrides[deps.get_dish_store] = lambda: Dicts(DISHES)
        app.dependency_overrides[deps.get_profile_store] = lambda: Dicts(PROFILES if profiles is None else profiles)
        app.dependency_overrides[deps.get_user_id] = _user
        app.dependency_overrides[deps.get_intake_store] = (lambda s=deps.InMemoryIntakeStore(): (lambda: s))()
        app.dependency_overrides[deps.get_now] = lambda: NOW
        return TestClient(app)
    return _make


@pytest.fixture
def db(monkeypatch):
    database = mongomock.MongoClient().zaad
    monkeypatch.setattr(stores, "get_db", lambda: database)
    return database


@pytest.fixture
def api(db, monkeypatch):
    monkeypatch.setattr(settings, "jwt_secret", "test-secret-for-zaad-auth-tests-32-bytes")
    with TestClient(main_app) as client:
        yield client
