from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class LocalizedText(BaseModel):
    en: str
    ur: str


class Nutrition(BaseModel):
    # FR-HLT-01 and FR-MENU-04: calories, protein, carbs, fat, fiber, sugar.
    calories_kcal: float
    protein_g: float
    carbs_g: float
    fat_g: float
    fiber_g: float
    sugar_g: float


class Dish(BaseModel):
    id: str
    name: LocalizedText
    description: LocalizedText
    ingredients: list[str]
    # FR-MENU-20: Urdu ingredient list. Empty means "not translated yet".
    ingredients_ur: list[str] = Field(default_factory=list)
    allergen_ids: list[str]
    trace_flags: list[str]
    nutrition: Nutrition
    category: str  # Pakistani Food, Fast Food, Desserts (FR-MENU-05)
    thumbnail_url: str
    poster_url: str
    glb_url: str
    # FR-MENU-17/18: only live dishes appear on the menu. Defaults to draft (fail closed).
    lifecycle_state: Literal["draft", "live"] = "draft"
    updated_at: datetime

    @model_validator(mode="after")
    def urdu_ingredients_match(self):
        if self.ingredients_ur and len(self.ingredients_ur) != len(self.ingredients):
            raise ValueError(
                "ingredients_ur must be empty or the same length as ingredients"
            )
        return self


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