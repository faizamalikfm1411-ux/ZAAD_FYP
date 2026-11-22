from datetime import datetime

from pydantic import BaseModel


class LocalizedText(BaseModel):
    en: str
    ur: str


class Nutrition(BaseModel):
    calories_kcal: float
    protein_g: float
    carbs_g: float
    fat_g: float
    sugar_g: float


class Dish(BaseModel):
    id: str
    name: LocalizedText
    description: LocalizedText
    ingredients: list[str]
    allergen_ids: list[str]
    trace_flags: list[str]
    nutrition: Nutrition
    category: str  # Pakistani Food, Fast Food, Desserts (FR-MENU-05)
    thumbnail_url: str
    poster_url: str
    glb_url: str
    updated_at: datetime


class User(BaseModel):
    id: str
    email: str
    password_hash: str
    created_at: datetime


class Profile(BaseModel):
    user_id: str
    allergen_ids: list[str]
    calorie_goal: int
    diet_type: str
    language: str  # "en" or "ur"
    profile_complete: bool
    updated_at: datetime