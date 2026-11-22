from fastapi import FastAPI

from app.db import ping_db

app = FastAPI(title="ZAAD API")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/health/db")
def health_db():
    return {"db": "ok" if ping_db() else "unavailable"}