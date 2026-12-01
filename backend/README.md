# ZAAD Backend

## 1. What this is

The ZAAD backend is a FastAPI application that provides API services for authentication, customer profiles, menu, and dishes.

## 2. Requirements

- Python 3.12 is used in CI.
- Your local Python version may differ. Check it using:

```powershell
python --version
```

## 3. First-time setup

Run these commands from the `backend` directory in Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## 4. Settings

Copy the example environment file:

```powershell
Copy-Item .env.example .env
```

Configure these environment variables in `.env`:

- `MONGODB_URI`
- `MONGODB_DB`
- `JWT_SECRET`
- `CORS_ORIGINS`
- `PYTHON_VERSION`

Do not commit actual secret values.

## 5. Run

Run from the `backend` directory with the virtual environment activated:

```powershell
uvicorn app.main:app --reload
```

Open the API documentation at:

`http://127.0.0.1:8000/docs`

## 6. Test

Run from the `backend` directory:

```powershell
python -m pytest -q
```

## 7. Seed

Run a dry-run from the `backend` directory:

```powershell
python -m scripts.seed_dishes --dry-run
```

**Warning:** Running the seed command without `--dry-run` writes data to whichever database is configured in `MONGODB_URI`. Always check the database target before running it.

## 8. Folders

- `app/` — FastAPI application code, including routes, authentication, schemas, and database stores.
- `scripts/` — Utility and maintenance scripts, including dish seeding.
- `seed/` — Seed data used to populate the database.
- `tests/` — Automated backend tests.

## 9. Routes

The following route groups are currently included in the deployed staging backend:

- **Health:** `/health` and `/health/db`
- **Authentication:** account registration and login
- **Profile:** customer profile operations
- **Menu:** menu listing
- **Dishes:** dish-related API operations

Only currently deployed routes are listed. Planned endpoints are excluded.