from fastapi import APIRouter, Depends

from app.api import deps

router = APIRouter(tags=["rules"])


@router.get("/rules")
def get_rules(loaded_rules: dict = Depends(deps.get_rules)):
    """Serve the canonical shared rules document to backend and browser clients."""
    return loaded_rules
