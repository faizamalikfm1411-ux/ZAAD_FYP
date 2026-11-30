
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import stores
from app.config import settings
from app.db import ping_db
from app.errors import register_error_handlers
from app.routes_auth import router as auth_router
from app.routes_menu import router as menu_router
from app.routes_profile import router as profile_router
from app.config import settings

log = logging.getLogger("zaad")


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        stores.ensure_indexes()
    except Exception as exc:  # keep /health working even if Mongo is down
        log.warning("Could not create indexes at startup: %s", exc)
    yield


app = FastAPI(title="ZAAD API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip()
        for origin in settings.cors_origins.split(",")
        if origin.strip()
    ],
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
)
register_error_handlers(app)
app.include_router(auth_router)
app.include_router(profile_router)
app.include_router(menu_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/health/db")
def health_db():
    return {"db": "ok" if ping_db() else "unavailable"}

@app.get("/health/db")
def health_db():
    return {"db": "ok" if ping_db() else "unavailable"}