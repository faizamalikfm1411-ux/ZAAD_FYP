from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.auth import validate_jwt_secret
from app.config import settings
from app.db import ping_db
from app.stores import ensure_indexes


@asynccontextmanager
async def lifespan(app: FastAPI):
    validate_jwt_secret()
    ensure_indexes()
    yield


app = FastAPI(title="ZAAD API", lifespan=lifespan)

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
