# Staging runbook

Staging is intended for test data only. It must not be used for real customers. Allergy profiles contain health-related information and must be handled carefully.

## What runs where

| Part | Where |
|---|---|
| API | Render Free web service `zaad-api` (Singapore), https://zaad-api.onrender.com |
| Database | MongoDB Atlas Free tier, database `zaad`. The application should use a dedicated database user with readWrite access limited to `zaad`. |
| 3D models | Static files on GitHub Pages, repository `zaad-assets` (see `docs/model-storage.md`) |
| Deploy branch | `deploy/staging`. To roll back, select the last known-good branch in Render. |

## Wake the service before a demo

The Render Free service may sleep after a period of inactivity. In our staging test, the first request after approximately 16 minutes without API traffic took about 29 seconds.

Five minutes before a demo, run:

```powershell
Invoke-RestMethod -TimeoutSec 120 https://zaad-api.onrender.com/health
```

Wait for the health response before opening the application. If the deployed PWA is available, open it once to warm up the application.

## Check health

- `https://zaad-api.onrender.com/health` should return `{"status":"ok"}`.
- `https://zaad-api.onrender.com/health/db` should return `{"db":"ok"}`.
- If the database health check fails, check the Atlas network access configuration and database connection settings.

## Environment variables on Render (names only)
![alt text](image.png)

## Allow a new web address (CORS)

1. In Render, open `zaad-api` → Environment.
2. Edit `CORS_ORIGINS` and add the new exact web address, separated by a comma. Do not add spaces or use a wildcard.
3. Save and wait for the deployment to show Live.
4. Test the new origin in PowerShell:

```powershell
$h = @{ Origin = "<the address>"; "Access-Control-Request-Method" = "GET" }
(Invoke-WebRequest -Method Options -Uri https://zaad-api.onrender.com/menu -Headers $h -UseBasicParsing).Headers["Access-Control-Allow-Origin"]
```

The response should contain the same address. An origin that has not been allowed should be rejected with HTTP status 400.

## Replace the signing secret (logs everyone out)

1. Generate a new random secret:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

2. In Render, open `zaad-api` → Environment.
3. Replace `JWT_SECRET` with the new value, save, and wait for the deployment to show Live.
4. Check `/health`.
5. Users will need to log in again because tokens signed with the previous secret will no longer be valid.

## Replace the database password

1. In Atlas, open Database Access and edit the application database user.
2. Set a new password.
3. Update the connection string in Render's `MONGODB_URI`.
4. Update the local `backend/.env` connection string if that file is used by the local development setup.
5. Check `/health/db` to confirm the API can connect to the database.

## Atlas network access

The Atlas network access list must allow connections from the deployment environment and authorized developer addresses.

Render outbound IP ranges can be shared with other Render customers and may change. If `/health/db` fails, compare the current Render outbound IP ranges with the Atlas network access list. Developer home IP addresses may also change.

Do not assume the network access list is correct without checking the current Atlas and Render configurations.

## Roll back a bad deploy

1. Open the Render dashboard.
2. Select `zaad-api`.
3. Open Settings → Build and Deploy.
4. Change the branch to the last known-good branch.
5. Save and wait for the deployment to show Live.
6. Check `/health` and `/health/db`.

## Seed or check the dishes

From the repository's backend folder:

```powershell
cd backend
python -m scripts.seed_dishes --dry-run
```

Review the output. Only run the command without `--dry-run` when intentionally seeding test data on staging.

## Known limits

- The first request after inactivity may be slow. In our test, the cold-start response took approximately 29 seconds.
- Render Free services have usage limits and may become unavailable when those limits are reached.
- Do not rely on the service's local disk for persistent storage. Use the configured database or external storage.
- Login rate limiting and token invalidation after user deletion have not been verified as implemented. Treat these as limitations until confirmed.
- Staging is for test data only.