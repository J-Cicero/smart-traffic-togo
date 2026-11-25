"""Tests de persistance du module Intersection (SQLite en mémoire)."""

from __future__ import annotations

from collections.abc import Generator
from uuid import UUID, uuid4

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import Base, obtenir_fabrique_sessions, obtenir_moteur
from app.intersection.entities import DirectionVoie
from app.intersection.exceptions import ConflitDonneesErreur, EntiteNonTrouveeErreur
from app.intersection.models import BrancheModel, IntersectionModel, VoieModel
from app.intersection.repository import (
    BrancheRepository,
    IntersectionRepository,
    VoieRepository,
)
from app.intersection.validator import ValidateurIntersection


@pytest.fixture
def session_memoire() -> Generator[Session, None, None]:
    moteur = obtenir_moteur("sqlite:///:memory:")
    Base.metadata.create_all(moteur)
    fabrique = obtenir_fabrique_sessions("sqlite:///:memory:")
    # Lie explicitement la session au moteur créé ci-dessus
    from sqlalchemy.orm import sessionmaker

    SessionLocale = sessionmaker(autocommit=False, autoflush=False, bind=moteur)
    session = SessionLocale()
    try:
        yield session
    finally:
        session.close()
        moteur.dispose()


def test_creation_et_lecture_par_tracking_id_sans_exposer_id_entier(
    session_memoire: Session,
) -> None:
    repo_inter = IntersectionRepository(session_memoire)
    repo_branche = BrancheRepository(session_memoire)
    repo_voie = VoieRepository(session_memoire)

    inter = repo_inter.creer(nom="Carrefour Deckon", description="Centre-ville")
    tid_inter = UUID(inter.id_intersection)
    assert not hasattr(inter, "id")
    assert repo_inter.trouver_par_tracking_id(tid_inter) == inter
    assert repo_inter.trouver_par_tracking_id(uuid4()) is None

    branche = repo_branche.creer(
        intersection_tracking_id=tid_inter,
        nom="Approche Nord",
        angle_degres=0.0,
    )
    tid_branche = UUID(branche.id_branche)
    assert not hasattr(branche, "id")
    assert branche.id_intersection == str(tid_inter)
    assert repo_branche.trouver_par_tracking_id(tid_branche) == branche
    assert repo_branche.trouver_par_tracking_id(uuid4()) is None

    voie = repo_voie.creer(
        branche_tracking_id=tid_branche,
        nom="Voie Entrante 1",
        direction=DirectionVoie.ENTRANTE,
        position=1,
    )
    tid_voie = UUID(voie.id_voie)
    assert not hasattr(voie, "id")
    assert voie.id_branche == str(tid_branche)
    assert repo_voie.trouver_par_tracking_id(tid_voie) == voie
    assert repo_voie.trouver_par_tracking_id(uuid4()) is None


def test_entites_retournees_par_repository_passent_validateur(
    session_memoire: Session,
) -> None:
    repo_inter = IntersectionRepository(session_memoire)
    repo_branche = BrancheRepository(session_memoire)
    repo_voie = VoieRepository(session_memoire)

    inter = repo_inter.creer(nom="Carrefour GTA", description="4 branches")
    tid_inter = UUID(inter.id_intersection)

    for nom_b, angle in (("Nord", 0.0), ("Est", 90.0), ("Sud", 180.0), ("Ouest", 270.0)):
        b = repo_branche.creer(tid_inter, nom=nom_b, angle_degres=angle)
        tid_b = UUID(b.id_branche)
        repo_voie.creer(tid_b, nom=f"{nom_b} E1", direction=DirectionVoie.ENTRANTE, position=1)
        repo_voie.creer(tid_b, nom=f"{nom_b} S1", direction=DirectionVoie.SORTANTE, position=1)

    inter_relue = repo_inter.trouver_par_tracking_id(tid_inter)
    assert inter_relue is not None
    branches_relues = repo_branche.lister_par_intersection(tid_inter, limit=None)
    voies_relues = repo_voie.lister_par_intersection(tid_inter, limit=None)

    rapport = ValidateurIntersection().valider(
        intersection=inter_relue,
        branches=branches_relues,
        voies=voies_relues,
    )
    assert rapport.est_valide is True
    assert rapport.anomalies == ()


def test_cle_etrangere_reellement_imposee_par_sqlite(
    session_memoire: Session,
) -> None:
    # Tentative d'insertion SQL directe d'une branche avec un intersection_id inexistant
    branche_orpheline = BrancheModel(
        intersection_id=999999,
        nom="Branche Orpheline",
        angle_degres=45.0,
    )
    session_memoire.add(branche_orpheline)
    with pytest.raises(IntegrityError):
        session_memoire.flush()
    session_memoire.rollback()

    # Tentative d'insertion SQL directe d'une voie avec un branche_id inexistant
    voie_orpheline = VoieModel(
        branche_id=999999,
        nom="Voie Orpheline",
        direction=DirectionVoie.ENTRANTE.value,
        position=1,
    )
    session_memoire.add(voie_orpheline)
    with pytest.raises(IntegrityError):
        session_memoire.flush()
    session_memoire.rollback()

    # Vérification RESTRICT au niveau base lors d'une suppression directe d'un parent ayant un enfant
    repo_inter = IntersectionRepository(session_memoire)
    repo_branche = BrancheRepository(session_memoire)
    inter = repo_inter.creer(nom="Parent")
    repo_branche.creer(UUID(inter.id_intersection), nom="Enfant", angle_degres=10.0)
    with pytest.raises(ConflitDonneesErreur):
        repo_inter.supprimer(UUID(inter.id_intersection))
    session_memoire.rollback()


def test_unicite_tracking_id_imposee_en_base(
    session_memoire: Session,
) -> None:
    tid_commun = uuid4()
    session_memoire.add(IntersectionModel(tracking_id=tid_commun, nom="Inter 1", description=""))
    session_memoire.flush()

    session_memoire.add(IntersectionModel(tracking_id=tid_commun, nom="Inter 2", description=""))
    with pytest.raises(IntegrityError):
        session_memoire.flush()
    session_memoire.rollback()


def test_unicite_branche_direction_position(
    session_memoire: Session,
) -> None:
    repo_inter = IntersectionRepository(session_memoire)
    repo_branche = BrancheRepository(session_memoire)
    repo_voie = VoieRepository(session_memoire)

    inter = repo_inter.creer(nom="Carrefour Unicité")
    branche = repo_branche.creer(UUID(inter.id_intersection), nom="Nord", angle_degres=0.0)
    tid_b = UUID(branche.id_branche)

    repo_voie.creer(tid_b, nom="V1", direction=DirectionVoie.ENTRANTE, position=1)
    # Même position mais autre direction : autorisé
    repo_voie.creer(tid_b, nom="V1 Sortie", direction=DirectionVoie.SORTANTE, position=1)

    # Même (branche, direction, position) via le repository -> ConflitDonneesErreur
    with pytest.raises(ConflitDonneesErreur):
        repo_voie.creer(tid_b, nom="Doublon", direction=DirectionVoie.ENTRANTE, position=1)

    # Vérification directe de la contrainte UniqueConstraint SQL en contournant le repository
    from sqlalchemy import select

    branche_id_interne = session_memoire.execute(
        select(BrancheModel.id).where(BrancheModel.tracking_id == tid_b)
    ).scalar_one()
    session_memoire.add(
        VoieModel(
            branche_id=branche_id_interne,
            nom="Doublon SQL",
            direction=DirectionVoie.ENTRANTE.value,
            position=1,
        )
    )
    with pytest.raises(IntegrityError):
        session_memoire.flush()
    session_memoire.rollback()


def test_parent_inexistant_dans_repository_leve_entite_non_trouvee(
    session_memoire: Session,
) -> None:
    repo_branche = BrancheRepository(session_memoire)
    repo_voie = VoieRepository(session_memoire)

    with pytest.raises(EntiteNonTrouveeErreur):
        repo_branche.creer(uuid4(), nom="Nord", angle_degres=0.0)

    with pytest.raises(EntiteNonTrouveeErreur):
        repo_voie.creer(uuid4(), nom="V1", direction=DirectionVoie.ENTRANTE, position=1)


def test_get_session_commit_si_succes_et_rollback_si_erreur(
    tmp_path: pytest.TempPathFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from pathlib import Path
    from app.core import database
    from app.core.database import get_session

    chemin_db = Path(str(tmp_path)) / "test_session.db"
    monkeypatch.setenv("TRAFFIC_DATABASE_URL", f"sqlite:///{chemin_db.as_posix()}")
    monkeypatch.setattr(database, "_moteur", None)
    monkeypatch.setattr(database, "_fabrique_sessions", None)

    moteur = database.obtenir_moteur()
    Base.metadata.create_all(moteur)

    try:
        # Cas 1 : succès -> commit automatique
        gen_ok = get_session()
        session_ok = next(gen_ok)
        inter = IntersectionRepository(session_ok).creer(nom="Commit OK")
        with pytest.raises(StopIteration):
            next(gen_ok)

        # Cas 2 : erreur -> rollback automatique
        gen_err = get_session()
        session_err = next(gen_err)
        inter_annulee = IntersectionRepository(session_err).creer(nom="Rollback Attendu")
        with pytest.raises(RuntimeError):
            gen_err.throw(RuntimeError("Erreur simulée"))

        # Vérification dans une session neuve
        gen_verif = get_session()
        session_verif = next(gen_verif)
        repo_verif = IntersectionRepository(session_verif)
        assert repo_verif.trouver_par_tracking_id(UUID(inter.id_intersection)) is not None
        assert repo_verif.trouver_par_tracking_id(UUID(inter_annulee.id_intersection)) is None
        with pytest.raises(StopIteration):
            next(gen_verif)
    finally:
        moteur.dispose()
        monkeypatch.setattr(database, "_moteur", None)
        monkeypatch.setattr(database, "_fabrique_sessions", None)
