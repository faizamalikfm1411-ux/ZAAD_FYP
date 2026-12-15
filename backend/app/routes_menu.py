import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from pydantic import ValidationError

from app import stores
from app.api_schemas import DishOut, LocalizedTextOut, MenuOut, NutritionOut
from app.auth import get_current_user_id
from app.errors import ApiError
from app.schemas import Dish

log = logging.getLogger("zaad")
router = APIRouter(tags=["Menu"])

# An empty menu reports the oldest possible time, so a client comparing
# updatedAt treats it as stale and shows the data-unavailable advisory.
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def _aware(value: datetime) -> datetime:
    # MongoDB hands datetimes back without a timezone, so mark them as UTC.
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def to_dish_out(d: Dish) -> DishOut:
    n = d.nutrition
    return DishOut(
        id=d.id,
        name=LocalizedTextOut(**d.name.model_dump()),
        description=LocalizedTextOut(**d.description.model_dump()),
        ingredients=d.ingredients,
        ingredientsUr=d.ingredients_ur,
        allergenIds=d.allergen_ids,
        traceFlags=d.trace_flags,
        nutrition=NutritionOut(
            caloriesKcal=n.calories_kcal,
            proteinG=n.protein_g,
            carbsG=n.carbs_g,
            fatG=n.fat_g,
            fiberG=n.fiber_g,
            sugarG=n.sugar_g,
        ),
        category=d.category,
        thumbnailUrl=d.thumbnail_url,
        posterUrl=d.poster_url,
        glbUrl=d.glb_url,
        updatedAt=_aware(d.updated_at),
    )


@router.get("/menu", response_model=MenuOut)
def read_menu(_: str = Depends(get_current_user_id)):
    live = [d for d in stores.list_dishes() if d.lifecycle_state == "live"]
    dishes = [to_dish_out(d) for d in sorted(live, key=lambda d: d.id)]
    updated = max((d.updatedAt for d in dishes), default=EPOCH)
    return MenuOut(updatedAt=updated, dishes=dishes)


@router.get("/dishes/{dish_id}", response_model=DishOut)
def read_dish(dish_id: str, _: str = Depends(get_current_user_id)):
    try:
        dish = stores.get_dish(dish_id)
    except ValidationError as exc:
        log.warning("Skipping unreadable dish record %r: %s", dish_id, exc)
        raise ApiError(404, "dish_not_found", "Dish not found")
    if dish is None or dish.lifecycle_state != "live":
        raise ApiError(404, "dish_not_found", "Dish not found")
    return to_dish_out(dish)
