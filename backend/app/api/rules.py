from fastapi import APIRouter

from app.guardian import load_default_rules

router = APIRouter(tags=["rules"])


@router.get("/rules")
def get_rules():
    """Serve the canonical shared rules document to backend and browser clients."""
    return load_default_rules()
