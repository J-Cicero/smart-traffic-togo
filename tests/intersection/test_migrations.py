"""Tests d'intégration des migrations Alembic sur une base SQLite vierge."""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import create_engine, inspect

from app.core.config import charger_configuration


def test_alembic_upgrade_head_et_check_sur_sqlite_vierge(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    chemin_db = tmp_path / "vierge_migration.db"
    url_db = f"sqlite:///{chemin_db.as_posix()}"
    monkeypatch.setenv("TRAFFIC_DATABASE_URL", url_db)

    assert charger_configuration().database_url == url_db

    racine = Path(__file__).resolve().parents[2]
    cfg = Config(str(racine / "alembic.ini"))
    cfg.set_main_option("script_location", str(racine / "migrations"))

    command.upgrade(cfg, "head")

    moteur = create_engine(url_db)
    try:
        inspecteur = inspect(moteur)
        tables = set(inspecteur.get_table_names())
        assert {"intersections", "branches", "voies"}.issubset(tables)
    finally:
        moteur.dispose()

    # Vérifie l'absence d'écart entre la base migrée et les modèles SQLAlchemy
    command.check(cfg)
