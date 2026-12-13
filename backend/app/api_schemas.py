from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field

# Values the calorie engine accepts, as reported from Khansa's branch.
# DRAFT: to be checked against SRS Table 4.7 before the contract freeze.
DietType = Literal[
    "weight_loss",
    "muscle_gain",
    "maintenance",
    "diabetic_friendly",
    "heart_healthy",
]
Language = Literal["en", "ur"]

ALLERGEN_ID_PATTERN = r"^[a-z][a-z0-9_]*$"
EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"

AllergenId = Annotated[str, Field(pattern=ALLERGEN_ID_PATTERN)]
CalorieGoal = Annotated[int, Field(strict=True, gt=0)]


class AuthRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254, pattern=EMAIL_PATTERN)
    password: str = Field(min_length=8, max_length=128)


class AuthResponse(BaseModel):
    token: str
    profileComplete: bool


class GoogleAuthRequest(BaseModel):
    credential: str = Field(min_length=20)


class GoogleAuthResponse(AuthResponse):
    email: str
    name: str = ""


class ProfileIn(BaseModel):
    allergenIds: Annotated[list[AllergenId], Field(max_length=10)]
    calorieGoal: CalorieGoal
    dietType: DietType
    language: Language


class ProfileOut(BaseModel):
    allergenIds: list[str]
    calorieGoal: int
    dietType: str
    language: str
    profileComplete: bool
    updatedAt: datetime


class LocalizedTextOut(BaseModel):
    en: str
    ur: str


class NutritionOut(BaseModel):
    caloriesKcal: float
    proteinG: float
    carbsG: float
    fatG: float
    fiberG: float
    sugarG: float


class DishOut(BaseModel):
    id: str
    name: LocalizedTextOut
    description: LocalizedTextOut
    ingredients: list[str]
    ingredientsUr: list[str]
    allergenIds: list[str]
    traceFlags: list[str]
    nutrition: NutritionOut
    category: Literal["Pakistani Food", "Fast Food", "Desserts"]
    thumbnailUrl: str
    posterUrl: str
    glbUrl: str
    updatedAt: datetime


class MenuOut(BaseModel):
    updatedAt: datetime
    dishes: list[DishOut]


EventType = Literal["viewed", "selected", "rejected", "consumed"]
FallbackReason = Literal["timeout", "error", "offline"]


class EventIn(BaseModel):
    type: EventType
    dishId: str = Field(min_length=1, max_length=100)
    occurredAt: datetime


class StoredOut(BaseModel):
    stored: bool


class FallbackLogIn(BaseModel):
    reason: FallbackReason
    endpoint: str = Field(min_length=1, max_length=200)
    occurredAt: datetime
