from .allergy import router as allergy_router
from .intake import router as intake_router
from .recommendations import router as recommendations_router

__all__ = ["allergy_router", "intake_router", "recommendations_router"]
