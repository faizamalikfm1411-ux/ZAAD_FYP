from fastapi import FastAPI

from app.api import allergy_router, intake_router, rules_router
from app.db import ping_db

app = FastAPI(title="ZAAD API")
app.include_router(allergy_router)
app.include_router(intake_router)
app.include_router(rules_router)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/health/db")
def health_db():
    return {"db": "ok" if ping_db() else "unavailable"}
