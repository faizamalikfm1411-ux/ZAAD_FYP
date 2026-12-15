"""Backup, checksum verification, and restore tool for ZAAD (S4-FM-20, S4-FM-25, NFR-ARCH-06).

Exports MongoDB collections, shared safety-rules.json, and optional local .glb model files into
separate folders under one snapshot directory with SHA-256 checksums in manifest.json.

Never commits or reads .env files or secrets. Never writes to MongoDB unless --apply is passed.

Run from the backend folder:
    python -m scripts.backup_restore export --out-dir <path> [--assets-dir <path>]
    python -m scripts.backup_restore verify --backup-dir <path>
    python -m scripts.backup_restore restore --backup-dir <path> --dry-run
    python -m scripts.backup_restore restore --backup-dir <path> --apply
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app import stores
from app.db import get_db

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_BACKUP_ROOT = Path(tempfile.gettempdir()) / "zaad_backups"
DEFAULT_RULES_FILE = REPO_ROOT / "shared" / "rules" / "safety-rules.json"
ALL_COLLECTIONS = (
    "dishes",
    "profiles",
    "users",
    "intake",
    "events",
    "fallback_logs",
    "taste_fingerprints",
)
DEFAULT_COLLECTIONS = ("dishes",)  # non-PII dish backup by default; pass --include-all for full DB

_UPSERT_KEYS: dict[str, tuple[str, ...]] = {
    "dishes": ("id",),
    "users": ("id",),
    "profiles": ("user_id",),
    "taste_fingerprints": ("user_id",),
    "intake": ("user_id", "day"),
    "events": ("user_id", "idempotency_key"),
}


class BackupError(ValueError):
    pass


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _encode(obj: Any) -> Any:
    if isinstance(obj, datetime):
        ts = obj if obj.tzinfo is not None else obj.replace(tzinfo=timezone.utc)
        return {"__dt__": ts.astimezone(timezone.utc).isoformat()}
    if isinstance(obj, dict):
        return {k: _encode(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_encode(v) for v in obj]
    return obj


def _decode(obj: Any) -> Any:
    if isinstance(obj, dict):
        if list(obj.keys()) == ["__dt__"] and isinstance(obj["__dt__"], str):
            return datetime.fromisoformat(obj["__dt__"])
        return {k: _decode(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_decode(v) for v in obj]
    return obj


def export_backup(
    out_dir: str | Path,
    *,
    collections: tuple[str, ...] = DEFAULT_COLLECTIONS,
    rules_file: Path | None = DEFAULT_RULES_FILE,
    assets_dir: str | Path | None = None,
    db=None,
) -> dict[str, Any]:
    """Export requested collections, rules JSON, and optional .glb assets with SHA-256 manifest."""
    for name in collections:
        if name not in ALL_COLLECTIONS:
            raise BackupError(f"unknown collection {name!r}; expected one of {ALL_COLLECTIONS}")

    root = Path(out_dir)
    db_dir = root / "db"
    db_dir.mkdir(parents=True, exist_ok=True)
    database = get_db() if db is None else db

    files_manifest: dict[str, str] = {}
    counts: dict[str, int] = {}

    for name in collections:
        docs = list(database[name].find({}, {"_id": 0}))
        encoded = [_encode(doc) for doc in docs]
        target = db_dir / f"{name}.json"
        target.write_text(json.dumps(encoded, indent=2, ensure_ascii=False), encoding="utf-8")
        rel = f"db/{name}.json"
        files_manifest[rel] = _sha256_file(target)
        counts[name] = len(docs)

    if rules_file is not None:
        rpath = Path(rules_file)
        if not rpath.is_file():
            raise BackupError(f"rules file not found: {rpath}")
        rules_dir = root / "rules"
        rules_dir.mkdir(parents=True, exist_ok=True)
        dest = rules_dir / rpath.name
        shutil.copy2(rpath, dest)
        files_manifest[f"rules/{rpath.name}"] = _sha256_file(dest)

    asset_count = 0
    if assets_dir is not None:
        apath = Path(assets_dir)
        if not apath.is_dir():
            raise BackupError(f"assets directory not found: {apath}")
        dest_assets = root / "assets"
        dest_assets.mkdir(parents=True, exist_ok=True)
        for src in sorted(apath.rglob("*")):
            if src.is_file() and src.suffix.lower() in (".glb", ".jpg", ".jpeg", ".png", ".webp"):
                rel_asset = src.relative_to(apath).as_posix()
                dest = dest_assets / rel_asset
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dest)
                files_manifest[f"assets/{rel_asset}"] = _sha256_file(dest)
                asset_count += 1

    manifest = {
        "schemaVersion": 1,
        "createdAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "collections": list(collections),
        "counts": counts,
        "assetCount": asset_count,
        "files": files_manifest,
    }
    (root / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def verify_backup(backup_dir: str | Path) -> dict[str, Any]:
    """Verify manifest structure, SHA-256 checksums, and JSON readability for every backed-up file."""
    root = Path(backup_dir)
    manifest_path = root / "manifest.json"
    if not manifest_path.is_file():
        raise BackupError(f"manifest.json not found in {root}")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise BackupError(f"manifest.json is invalid JSON: {exc}") from exc

    files = manifest.get("files")
    if not isinstance(files, dict) or not files:
        raise BackupError("manifest.json has no files")

    problems: list[str] = []
    for rel, expected_hash in files.items():
        path = root / rel
        if not path.is_file():
            problems.append(f"missing file: {rel}")
            continue
        actual_hash = _sha256_file(path)
        if actual_hash != expected_hash:
            problems.append(f"checksum mismatch for {rel}")
            continue
        if rel.endswith(".json"):
            try:
                parsed = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                problems.append(f"corrupt JSON in {rel}: {exc}")
                continue
            if rel.startswith("db/"):
                coll = Path(rel).stem
                expected_count = manifest.get("counts", {}).get(coll)
                if not isinstance(parsed, list) or len(parsed) != expected_count:
                    problems.append(f"count mismatch in {rel}: expected {expected_count}")

    if problems:
        raise BackupError("\n".join(problems))
    return manifest


def restore_backup(
    backup_dir: str | Path,
    *,
    apply: bool = False,
    allow_zaad: bool = False,
    db=None,
) -> dict[str, Any]:
    """Verify and (when apply=True) idempotently restore collections into MongoDB."""
    start = time.perf_counter()
    manifest = verify_backup(backup_dir)
    root = Path(backup_dir)
    restored_counts: dict[str, int] = {}

    if not apply:
        return {
            "applied": False,
            "collections": manifest["collections"],
            "counts": dict(manifest["counts"]),
            "elapsed_s": round(time.perf_counter() - start, 4),
        }

    database = get_db() if db is None else db
    if database.name == "zaad" and not allow_zaad:
        raise BackupError(
            "Refusing to restore with --apply into database 'zaad' without --allow-prod-zaad"
        )
    if db is None:
        stores.ensure_indexes()
    else:
        database.users.create_index("email", unique=True)
        database.profiles.create_index("user_id", unique=True)
        database.dishes.create_index("id", unique=True)

    for coll_name in manifest["collections"]:
        raw_docs = json.loads((root / "db" / f"{coll_name}.json").read_text(encoding="utf-8"))
        docs = [_decode(d) for d in raw_docs]
        coll = database[coll_name]
        key_fields = _UPSERT_KEYS.get(coll_name)
        for doc in docs:
            if key_fields and all(k in doc for k in key_fields):
                filt = {k: doc[k] for k in key_fields}
                coll.replace_one(filt, doc, upsert=True)
            else:
                coll.insert_one(doc)
        restored_counts[coll_name] = len(docs)

    return {
        "applied": True,
        "collections": manifest["collections"],
        "counts": restored_counts,
        "elapsed_s": round(time.perf_counter() - start, 4),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="ZAAD backup, verify, and restore tool (NFR-ARCH-06)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_exp = sub.add_parser("export", help="export collections, rules, and optional assets")
    p_exp.add_argument("--out-dir", default=None, help="output directory (defaults outside repo under system temp)")
    p_exp.add_argument("--collections", default="")
    p_exp.add_argument("--include-all", action="store_true")
    p_exp.add_argument("--assets-dir", default=None)

    p_ver = sub.add_parser("verify", help="verify backup manifest and SHA-256 checksums")
    p_ver.add_argument("--backup-dir", required=True)

    p_res = sub.add_parser("restore", help="verify and optionally restore collections")
    p_res.add_argument("--backup-dir", required=True)
    p_res.add_argument("--dry-run", action="store_true", help="verify only, write nothing (default)")
    p_res.add_argument("--apply", action="store_true", help="write restored documents into MongoDB")
    p_res.add_argument(
        "--allow-prod-zaad",
        action="store_true",
        help="explicitly allow --apply when target database is 'zaad'",
    )

    args = parser.parse_args(argv)
    try:
        if args.cmd == "export":
            if args.include_all:
                colls = ALL_COLLECTIONS
            elif args.collections.strip():
                colls = tuple(c.strip() for c in args.collections.split(",") if c.strip())
            else:
                colls = DEFAULT_COLLECTIONS
            out_dir = (
                Path(args.out_dir)
                if args.out_dir
                else DEFAULT_BACKUP_ROOT / datetime.now(timezone.utc).strftime("zaad-backup-%Y%m%dT%H%M%SZ")
            )
            manifest = export_backup(out_dir, collections=colls, assets_dir=args.assets_dir)
            print(f"BACKUP OK: counts={manifest['counts']} assets={manifest['assetCount']} dir={out_dir}")
            return 0
        if args.cmd == "verify":
            manifest = verify_backup(args.backup_dir)
            print(f"VERIFY OK: files={len(manifest['files'])} counts={manifest['counts']}")
            return 0
        if args.cmd == "restore":
            apply = bool(args.apply and not args.dry_run)
            summary = restore_backup(
                args.backup_dir,
                apply=apply,
                allow_zaad=bool(args.allow_prod_zaad),
            )
            mode = "RESTORE APPLIED" if summary["applied"] else "RESTORE DRY RUN OK"
            print(f"{mode}: counts={summary['counts']} elapsed={summary['elapsed_s']}s")
            return 0
    except (OSError, BackupError) as exc:
        print(f"BACKUP/RESTORE FAILED:\n{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
