"""Gestionnaire central de la persistance SQLAlchemy et des sessions de base de données."""

from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import charger_configuration


class Base(DeclarativeBase):
    """Classe de base déclarative pour tous les modèles ORM."""


_moteur: Engine | None = None
_fabrique_sessions: sessionmaker[Session] | None = None


def _minuscule_unicode(valeur: object) -> object:
    """Conversion en minuscules compatible Unicode (accents français) pour SQLite."""
    return valeur.lower() if isinstance(valeur, str) else valeur


def activer_cles_etrangeres_sqlite(dbapi_connection: object, connection_record: object) -> None:
    """Active PRAGMA foreign_keys=ON et LOWER() Unicode pour chaque connexion SQLite."""
    cursor = getattr(dbapi_connection, "cursor", None)
    if cursor is not None:
        cur = cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()
    creer_fonction = getattr(dbapi_connection, "create_function", None)
    if creer_fonction is not None:
        creer_fonction("lower", 1, _minuscule_unicode)


def obtenir_moteur(database_url: str | None = None) -> Engine:
    """Retourne ou initialise le moteur SQLAlchemy (singleton par défaut)."""
    global _moteur
    url = database_url or charger_configuration().database_url
    if _moteur is None or database_url is not None:
        kwargs_moteur: dict[str, object] = {"pool_pre_ping": True}
        if url.startswith("sqlite"):
            kwargs_moteur["connect_args"] = {"check_same_thread": False}
            if url in ("sqlite://", "sqlite:///:memory:"):
                kwargs_moteur["poolclass"] = StaticPool
        moteur = create_engine(url, **kwargs_moteur)
        if url.startswith("sqlite"):
            event.listen(moteur, "connect", activer_cles_etrangeres_sqlite)
        if database_url is None:
            _moteur = moteur
        return moteur
    return _moteur


def obtenir_fabrique_sessions(
    database_url: str | None = None,
) -> sessionmaker[Session]:
    """Retourne ou initialise la fabrique de sessions SQLAlchemy."""
    global _fabrique_sessions
    if _fabrique_sessions is None or database_url is not None:
        moteur = obtenir_moteur(database_url)
        fabrique = sessionmaker(autocommit=False, autoflush=False, bind=moteur)
        if database_url is None:
            _fabrique_sessions = fabrique
        return fabrique
    return _fabrique_sessions


def get_session() -> Generator[Session, None, None]:
    """
    Dépendance FastAPI fournissant une session transactionnelle.
    Valide (commit) si aucune exception n'est levée, annule (rollback) sinon.
    """
    fabrique = obtenir_fabrique_sessions()
    session: Session = fabrique()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
