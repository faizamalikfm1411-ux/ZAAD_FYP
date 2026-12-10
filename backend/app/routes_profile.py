from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException

from app import stores
from app.api import deps
from app.api_schemas import ProfileIn, ProfileOut
from app.auth import get_current_user_id
from app.errors import ApiError
from app.rule_ids import allergen_ids
from app.schemas import Profile

router = APIRouter(tags=["Profile"])


def _now_ms() -> datetime:
    # MongoDB stores milliseconds, so keep the same precision everywhere.
    now = datetime.now(timezone.utc)
    return now.replace(microsecond=(now.microsecond // 1000) * 1000)


def _to_out(p: Profile) -> ProfileOut:
    updated = p.updated_at
    if updated.tzinfo is None:
        updated = updated.replace(tzinfo=timezone.utc)
    return ProfileOut(
        allergenIds=p.allergen_ids,
        calorieGoal=p.calorie_goal,
        dietType=p.diet_type,
        language=p.language,
        profileComplete=p.profile_complete,
        updatedAt=updated,
    )


@router.get("/profile", response_model=ProfileOut)
def read_profile(user_id: str = Depends(get_current_user_id)):
    profile = stores.get_profile(user_id)
    if profile is None:
        raise ApiError(404, "not_found", "Profile not found")
    return _to_out(profile)


@router.put("/profile", response_model=ProfileOut)
def save_profile(
    body: ProfileIn,
    user_id: str = Depends(get_current_user_id),
    loaded_rules: dict = Depends(deps.get_rules),
):
    try:
        known = allergen_ids(loaded_rules)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(status_code=503, detail="rules_unavailable") from exc

    unknown = [
        {
            "field": f"allergenIds.{i}",
            "code": "invalid_choice",
            "message": f"Unknown allergen id: {value}",
        }
        for i, value in enumerate(body.allergenIds)
        if value not in known
    ]

    if unknown:
        raise ApiError(422, "validation_error", "Some fields are invalid", unknown)

    profile = Profile(
        user_id=user_id,
        allergen_ids=list(dict.fromkeys(body.allergenIds)),
        calorie_goal=body.calorieGoal,
        diet_type=body.dietType,
        language=body.language,
        profile_complete=True,
        updated_at=_now_ms(),
    )
    stores.save_profile(profile)
    return _to_out(profile)
