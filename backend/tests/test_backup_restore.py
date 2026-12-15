"""Offline mongomock tests for S4-FM-20 & S4-FM-25 backup and restore tooling (NFR-ARCH-06).

Never touches live MongoDB Atlas or Render. All records here are test data.
"""
from __future__ import annotations

from datetime import datetime, timezone

import mongomock
import pytest

from app import stores
from app.schemas import Dish, LocalizedText, Nutrition, Profile, User
from scripts.backup_restore import (
    ALL_COLLECTIONS,
    BackupError,
    export_backup,
    main,
    restore_backup,
    verify_backup,
)

NOW = datetime(2026, 12, 1, 10, 30, tzinfo=timezone.utc)


def seed_source_db(db):
    dish = Dish(
        id="chicken-biryani",
        name=LocalizedText(en="Chicken Biryani", ur="چکن بریانی"),
        description=LocalizedText(en="Spiced rice", ur="مصالحے دار چاول"),
        ingredients=["rice", "yogurt"],
        ingredients_ur=["چاول", "دہی"],
        allergen_ids=["dairy"],
        trace_flags=[],
        nutrition=Nutrition(calories_kcal=520, protein_g=26, carbs_g=62, fat_g=18, fiber_g=2.5, sugar_g=3.5),
        category="Pakistani Food",
        thumbnail_url="https://example.com/t.jpg",
        poster_url="https://example.com/p.jpg",
        glb_url="https://example.com/m.glb",
        lifecycle_state="draft",
        updated_at=NOW,
    )
    user = User(id="u1", email="test@example.com", password_hash="salt$digest", created_at=NOW)
    profile = Profile(
        user_id="u1",
        allergen_ids=["dairy"],
        calorie_goal=2000,
        diet_type="maintenance",
        language="en",
        profile_complete=True,
        updated_at=NOW,
    )
    db.dishes.insert_one(dish.model_dump())
    db.users.insert_one(user.model_dump())
    db.profiles.insert_one(profile.model_dump())
    db.events.insert_one(
        {
            "user_id": "u1",
            "type": "viewed",
            "dish_id": "chicken-biryani",
            "occurred_at": NOW,
            "received_at": NOW,
            "idempotency_key": "evt-key-12345678",
        }
    )


def test_export_verify_and_restore_roundtrip_preserves_datetimes_and_assets(tmp_path, monkeypatch):
    source_db = mongomock.MongoClient().zaad
    seed_source_db(source_db)

    assets = tmp_path / "zaad-assets"
    (assets / "models").mkdir(parents=True)
    (assets / "models" / "test-triangle.glb").write_bytes(b"glTF\x02\x00\x00\x00fake")

    backup_dir = tmp_path / "snapshot"
    manifest = export_backup(backup_dir, collections=ALL_COLLECTIONS, assets_dir=assets, db=source_db)
    assert manifest["counts"]["dishes"] == 1
    assert manifest["counts"]["profiles"] == 1
    assert manifest["counts"]["events"] == 1
    assert manifest["assetCount"] == 1
    assert "rules/safety-rules.json" in manifest["files"]
    assert "assets/models/test-triangle.glb" in manifest["files"]

    verified = verify_backup(backup_dir)
    assert verified["files"] == manifest["files"]

    # Dry-run restore writes nothing to fresh target DB
    target_db = mongomock.MongoClient().zaad_restored
    dry = restore_backup(backup_dir, apply=False, db=target_db)
    assert dry["applied"] is False
    assert target_db.dishes.count_documents({}) == 0

    # Real restore populates target DB and is idempotent on repeat run
    applied = restore_backup(backup_dir, apply=True, db=target_db)
    applied_again = restore_backup(backup_dir, apply=True, db=target_db)
    assert applied["applied"] is True and applied["elapsed_s"] < 10.0
    assert applied_again["applied"] is True
    assert target_db.dishes.count_documents({}) == 1
    assert target_db.profiles.count_documents({}) == 1
    assert target_db.users.count_documents({}) == 1
    assert target_db.events.count_documents({}) == 1

    # Verify restored Dish parses cleanly through stores/Pydantic with datetime preserved
    monkeypatch.setattr(stores, "get_db", lambda: target_db)
    restored_dish = stores.get_dish("chicken-biryani")
    assert restored_dish is not None
    assert restored_dish.updated_at.replace(tzinfo=timezone.utc) == NOW
    assert restored_dish.allergen_ids == ["dairy"]


def test_tampered_file_fails_verify_and_blocks_restore(tmp_path):
    source_db = mongomock.MongoClient().zaad
    seed_source_db(source_db)
    backup_dir = tmp_path / "snapshot"
    export_backup(backup_dir, collections=("dishes",), db=source_db)

    # Tamper with exported dish JSON
    dishes_file = backup_dir / "db" / "dishes.json"
    dishes_file.write_text(dishes_file.read_text(encoding="utf-8") + " ", encoding="utf-8")

    with pytest.raises(BackupError, match="checksum mismatch"):
        verify_backup(backup_dir)

    target_db = mongomock.MongoClient().zaad_target
    with pytest.raises(BackupError, match="checksum mismatch"):
        restore_backup(backup_dir, apply=True, db=target_db)
    assert target_db.dishes.count_documents({}) == 0


def test_cli_verify_and_dry_run_restore(tmp_path, capsys):
    source_db = mongomock.MongoClient().zaad
    seed_source_db(source_db)
    backup_dir = tmp_path / "snap"
    export_backup(backup_dir, collections=("dishes",), db=source_db)

    assert main(["verify", "--backup-dir", str(backup_dir)]) == 0
    assert "VERIFY OK" in capsys.readouterr().out
    assert main(["restore", "--backup-dir", str(backup_dir), "--dry-run"]) == 0
    assert "RESTORE DRY RUN OK" in capsys.readouterr().out


def test_restore_apply_refuses_zaad_db_without_explicit_flag(tmp_path):
    source_db = mongomock.MongoClient().zaad_staging
    seed_source_db(source_db)
    backup_dir = tmp_path / "snap"
    export_backup(backup_dir, collections=("dishes",), db=source_db)

    prod_db = mongomock.MongoClient().zaad
    with pytest.raises(BackupError, match="zaad"):
        restore_backup(backup_dir, apply=True, db=prod_db)
    assert prod_db.dishes.count_documents({}) == 0

    applied = restore_backup(backup_dir, apply=True, allow_zaad=True, db=prod_db)
    assert applied["applied"] is True
    assert prod_db.dishes.count_documents({}) == 1


def test_default_export_dir_is_outside_repo():
    from scripts.backup_restore import DEFAULT_BACKUP_ROOT, REPO_ROOT

    assert not DEFAULT_BACKUP_ROOT.resolve().is_relative_to(REPO_ROOT.resolve())
