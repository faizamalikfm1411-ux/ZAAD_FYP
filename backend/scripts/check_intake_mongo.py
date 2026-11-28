"""Manual check against a REAL MongoDB for S2-FM-12 and S2-KF-10 (idempotent, atomic confirm and undo).

Usage (from the backend folder):
    MONGODB_URI="mongodb://localhost:27017" JWT_SECRET=anything-at-least-32-characters-long python scripts/check_intake_mongo.py

It creates a throwaway database named zaad_check_<random>, runs the checks and drops the database.
It never touches your real database (MONGODB_DB is ignored)."""
import os
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

if not os.environ.get("MONGODB_URI"):
    sys.exit("Set MONGODB_URI first, for example mongodb://localhost:27017")
os.environ["MONGODB_DB"] = f"zaad_check_{uuid.uuid4().hex[:8]}"  # must be set before the app is imported
os.environ.setdefault("JWT_SECRET", "check-script-secret-at-least-32-characters")

from app import stores  # noqa: E402
from app.api.deps import MongoIntakeStore  # noqa: E402
from app.db import get_db, ping_db  # noqa: E402

results: list[tuple[str, bool]] = []


def check(name: str, ok: bool) -> None:
    results.append((name, bool(ok)))
    print(("PASS  " if ok else "FAIL  ") + name)


def entry(key: str, kcal: int = 650) -> dict:
    return {"confirmationId": key, "dishId": "d1", "calories": kcal}


def main() -> int:
    if not ping_db():
        print("Cannot reach MongoDB at MONGODB_URI. Is it running, and is the address right?")
        return 2
    db = get_db()
    print(f"Connected. Using throwaway database {db.name}")
    try:
        stores.ensure_indexes()
        store = MongoIntakeStore()
        u, day = "u1", "2026-11-24"

        info = db.intake.index_information()
        check("unique index on (user_id, day) exists",
              any(v.get("unique") and [k for k, _ in v["key"]] == ["user_id", "day"] for v in info.values()))

        check("first confirm is applied", store.add(u, day, entry("k1")) is True)
        check("same key again is NOT applied", store.add(u, day, entry("k1")) is False)
        check("a different key is applied", store.add(u, day, entry("k2", 300)) is True)
        check("stored total is 950 kcal (counted once each)", sum(e["calories"] for e in store.consumed(u, day)) == 950)

        with ThreadPoolExecutor(max_workers=20) as ex:
            applied = list(ex.map(lambda _: store.add(u, "2026-11-25", entry("race")), range(20)))
        check("20 parallel confirms with one key: exactly one applied", applied.count(True) == 1)
        check("and exactly one entry stored", len(store.consumed(u, "2026-11-25")) == 1)

        check("undo removes the entry", store.remove(u, day, "k1") is True)
        check("undo again is NOT applied", store.remove(u, day, "k1") is False)
        check("total after undo is 300 kcal", sum(e["calories"] for e in store.consumed(u, day)) == 300)
        check("other user and other day are untouched", store.add("u2", day, entry("k1")) is True)
    finally:
        try:
            get_db().client.drop_database(db.name)
        except Exception as e:  # a user without the dropDatabase privilege: empty it collection by collection
            print(f"dropDatabase was not allowed ({type(e).__name__}); dropping the collections instead")
            for name in db.list_collection_names():
                db.drop_collection(name)
        print(f"Cleaned up {db.name}")
    failed = [n for n, ok in results if not ok]
    print(f"\n{len(results) - len(failed)} of {len(results)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
