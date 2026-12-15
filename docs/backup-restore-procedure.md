# ZAAD Backup & Restore Procedure (`S4-FM-20`, `S4-FM-25`, `NFR-ARCH-06`)

Supports **SRS `NFR-ARCH-06`**: separate backups of dish records, allergen rules, and `.glb` assets, with verified restore readiness within the 30-minute recovery target.

## Local Tooling (`backend/scripts/backup_restore.py`)

Run from `backend/` with `backend\.venv` activated:

1. **Export dish records + allergen rules + local `.glb` assets (stored outside this repo!):**
   ```powershell
   python -m scripts.backup_restore export --out-dir C:\path\outside\repo\zaad-backup-YYYYMMDD --assets-dir C:\path\to\zaad-assets
   ```
   Pass `--include-all` to also export `profiles`, `users`, `intake`, `events`, `fallback_logs`, and `taste_fingerprints`. Store any backup containing `users` or `profiles` in encrypted/private storage only — **never** commit backup files to GitHub.

2. **Verify checksums and JSON integrity:**
   ```powershell
   python -m scripts.backup_restore verify --backup-dir C:\path\outside\repo\zaad-backup-YYYYMMDD
   ```

3. **Dry-run restore (verifies manifest and counts; writes nothing):**
   ```powershell
   python -m scripts.backup_restore restore --backup-dir C:\path\outside\repo\zaad-backup-YYYYMMDD --dry-run
   ```

4. **Apply restore into a target database (requires explicit `--apply`; targeting `zaad` also requires `--allow-prod-zaad`):**
   ```powershell
   python -m scripts.backup_restore restore --backup-dir C:\path\outside\repo\zaad-backup-YYYYMMDD --apply
   ```
   *(If `--out-dir` is omitted on `export`, backups are written outside the repo under `%TEMP%\zaad_backups\`.)*

## What Was Verified Locally vs. What Requires Human Execution

- **Verified locally (`mongomock`, `pytest`):** Export, SHA-256 manifest checksum verification, tamper rejection, `--dry-run` no-write safety, idempotent `--apply` restore into a clean database with `datetime` preservation, and local `.glb` + `safety-rules.json` snapshot verification.
- **Pending external human execution (`S4-FM-20` / `S4-FM-25`):**
  - Running `export` / `restore` against a live MongoDB Atlas staging database and recording actual Atlas restore duration (`<= 30 min`).
  - Storing off-host backup copies separately from Render/Atlas/GitHub (e.g., encrypted offline/cloud archive).
  - Running a live staging deploy & Render health/stability check (`docs/runbook.md`).
