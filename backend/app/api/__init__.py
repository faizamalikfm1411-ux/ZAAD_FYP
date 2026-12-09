from .allergy import router as allergy_router
from .intake import router as intake_router
from .rules import router as rules_router

__all__ = ["allergy_router", "intake_router", "rules_router"]
