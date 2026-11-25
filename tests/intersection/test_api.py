"""Tests du service métier et des routes FastAPI /api/v1 du module Intersection."""

from __future__ import annotations

from collections.abc import Generator
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.core.database import Base, get_session, obtenir_moteur
from app.intersection.entities import DirectionVoie
from app.intersection.exceptions import (
    ErreurValidationIntersection,
    SuppressionImpossibleErreur,
)
from app.intersection.repository import (
    BrancheRepository,
    IntersectionRepository,
    VoieRepository,
)
from app.intersection.service import IntersectionService
from app.main import creer_application


def _contient_cle_id(donnees: object) -> bool:
    """Parcourt récursivement une structure JSON et détecte toute clé nommée 'id'."""
    if isinstance(donnees, dict):
        if "id" in donnees:
            return True
        return any(_contient_cle_id(v) for v in donnees.values())
    if isinstance(donnees, list):
        return any(_contient_cle_id(elem) for elem in donnees)
    return False


@pytest.fixture
def env_test() -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    moteur = obtenir_moteur("sqlite:///:memory:")
    Base.metadata.create_all(moteur)
    SessionLocale = sessionmaker(autocommit=False, autoflush=False, bind=moteur)

    def _override_get_session() -> Generator[Session, None, None]:
        session = SessionLocale()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    application = creer_application()
    application.dependency_overrides[get_session] = _override_get_session

    with TestClient(application) as client:
        yield client, SessionLocale

    application.dependency_overrides.clear()
    moteur.dispose()


def test_cycle_crud_complet_intersection_branche_voie_et_absence_cle_id(
    env_test: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = env_test

    # 1. Création Intersection
    r_inter = client.post(
        "/api/v1/intersections",
        json={"nom": "  Carrefour Bè  ", "description": "Axe littoral"},
    )
    assert r_inter.status_code == 201
    inter_json = r_inter.json()
    assert not _contient_cle_id(inter_json)
    assert inter_json["nom"] == "Carrefour Bè"
    assert inter_json["description"] == "Axe littoral"
    inter_tid = inter_json["tracking_id"]
    UUID(inter_tid)

    # Lecture & PATCH partiel Intersection
    r_get_inter = client.get(f"/api/v1/intersections/{inter_tid}")
    assert r_get_inter.status_code == 200
    assert not _contient_cle_id(r_get_inter.json())

    r_patch_inter = client.patch(
        f"/api/v1/intersections/{inter_tid}",
        json={"description": "Axe littoral rénové"},
    )
    assert r_patch_inter.status_code == 200
    assert not _contient_cle_id(r_patch_inter.json())
    assert r_patch_inter.json()["nom"] == "Carrefour Bè"
    assert r_patch_inter.json()["description"] == "Axe littoral rénové"

    # 2. Création Branche
    r_branche = client.post(
        f"/api/v1/intersections/{inter_tid}/branches",
        json={"nom": "  Branche Nord  ", "angle_degres": 0.0},
    )
    assert r_branche.status_code == 201
    branche_json = r_branche.json()
    assert not _contient_cle_id(branche_json)
    assert branche_json["nom"] == "Branche Nord"
    assert branche_json["intersection_tracking_id"] == inter_tid
    branche_tid = branche_json["tracking_id"]

    # Lecture & PATCH partiel Branche (le parent ne change jamais)
    r_get_branche = client.get(f"/api/v1/branches/{branche_tid}")
    assert r_get_branche.status_code == 200
    assert not _contient_cle_id(r_get_branche.json())

    r_patch_branche = client.patch(
        f"/api/v1/branches/{branche_tid}",
        json={"angle_degres": 15.5},
    )
    assert r_patch_branche.status_code == 200
    assert not _contient_cle_id(r_patch_branche.json())
    assert r_patch_branche.json()["nom"] == "Branche Nord"
    assert r_patch_branche.json()["angle_degres"] == 15.5
    assert r_patch_branche.json()["intersection_tracking_id"] == inter_tid

    # Tentative de modifier le parent via PATCH -> refusé (422)
    r_patch_parent_b = client.patch(
        f"/api/v1/branches/{branche_tid}",
        json={"intersection_tracking_id": str(uuid4())},
    )
    assert r_patch_parent_b.status_code == 422

    # 3. Création Voie
    r_voie = client.post(
        f"/api/v1/branches/{branche_tid}/voies",
        json={"nom": "  Voie 1  ", "direction": "ENTRANTE", "position": 1},
    )
    assert r_voie.status_code == 201
    voie_json = r_voie.json()
    assert not _contient_cle_id(voie_json)
    assert voie_json["nom"] == "Voie 1"
    assert voie_json["branche_tracking_id"] == branche_tid
    voie_tid = voie_json["tracking_id"]

    # Lecture & PATCH partiel Voie (le parent ne change jamais)
    r_get_voie = client.get(f"/api/v1/voies/{voie_tid}")
    assert r_get_voie.status_code == 200
    assert not _contient_cle_id(r_get_voie.json())

    r_patch_voie = client.patch(
        f"/api/v1/voies/{voie_tid}",
        json={"nom": "Voie Principale", "position": 2},
    )
    assert r_patch_voie.status_code == 200
    assert not _contient_cle_id(r_patch_voie.json())
    assert r_patch_voie.json()["nom"] == "Voie Principale"
    assert r_patch_voie.json()["position"] == 2
    assert r_patch_voie.json()["direction"] == "ENTRANTE"
    assert r_patch_voie.json()["branche_tracking_id"] == branche_tid

    # Suppression dans l'ordre inverse : Voie -> Branche -> Intersection
    assert client.delete(f"/api/v1/voies/{voie_tid}").status_code == 204
    assert client.get(f"/api/v1/voies/{voie_tid}").status_code == 404

    assert client.delete(f"/api/v1/branches/{branche_tid}").status_code == 204
    assert client.get(f"/api/v1/branches/{branche_tid}").status_code == 404

    assert client.delete(f"/api/v1/intersections/{inter_tid}").status_code == 204
    assert client.get(f"/api/v1/intersections/{inter_tid}").status_code == 404


def test_erreurs_404_parent_inexistant_et_entite_inexistante(
    env_test: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = env_test
    inconnu = str(uuid4())

    assert client.get(f"/api/v1/intersections/{inconnu}").status_code == 404
    assert client.patch(f"/api/v1/intersections/{inconnu}", json={"nom": "X"}).status_code == 404
    assert client.delete(f"/api/v1/intersections/{inconnu}").status_code == 404

    assert (
        client.post(
            f"/api/v1/intersections/{inconnu}/branches",
            json={"nom": "Nord", "angle_degres": 0.0},
        ).status_code
        == 404
    )
    assert client.get(f"/api/v1/intersections/{inconnu}/branches").status_code == 404
    assert client.get(f"/api/v1/intersections/{inconnu}/voies").status_code == 404
    assert client.get(f"/api/v1/intersections/{inconnu}/validation").status_code == 404

    assert (
        client.post(
            f"/api/v1/branches/{inconnu}/voies",
            json={"nom": "V1", "direction": "ENTRANTE", "position": 1},
        ).status_code
        == 404
    )
    assert client.get(f"/api/v1/branches/{inconnu}/voies").status_code == 404
    assert client.get(f"/api/v1/branches/{inconnu}").status_code == 404
    assert client.get(f"/api/v1/voies/{inconnu}").status_code == 404


def test_409_doublon_position_et_suppression_parent_avec_enfants(
    env_test: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = env_test

    inter_tid = client.post("/api/v1/intersections", json={"nom": "Agbalépédogan"}).json()["tracking_id"]
    branche_tid = client.post(
        f"/api/v1/intersections/{inter_tid}/branches",
        json={"nom": "Est", "angle_degres": 90.0},
    ).json()["tracking_id"]

    v1 = client.post(
        f"/api/v1/branches/{branche_tid}/voies",
        json={"nom": "V1", "direction": "ENTRANTE", "position": 1},
    )
    assert v1.status_code == 201

    # Doublon (branche, direction, position) à la création -> 409
    doublon = client.post(
        f"/api/v1/branches/{branche_tid}/voies",
        json={"nom": "V1 bis", "direction": "ENTRANTE", "position": 1},
    )
    assert doublon.status_code == 409

    # Deuxième voie en position 2 puis PATCH vers position 1 -> 409
    v2_tid = client.post(
        f"/api/v1/branches/{branche_tid}/voies",
        json={"nom": "V2", "direction": "ENTRANTE", "position": 2},
    ).json()["tracking_id"]
    assert client.patch(f"/api/v1/voies/{v2_tid}", json={"position": 1}).status_code == 409

    # Suppression d'une intersection ayant une branche -> 409 (pas de cascade)
    assert client.delete(f"/api/v1/intersections/{inter_tid}").status_code == 409
    assert client.get(f"/api/v1/intersections/{inter_tid}").status_code == 200

    # Suppression d'une branche ayant des voies -> 409 (pas de cascade)
    assert client.delete(f"/api/v1/branches/{branche_tid}").status_code == 409
    assert client.get(f"/api/v1/branches/{branche_tid}").status_code == 200


def test_filtres_nom_direction_et_pagination_stable(
    env_test: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = env_test

    for nom in ("Carrefour Lomé Port", "Rond-Point LOMÉ Centre", "Carrefour Kara", "Carrefour Atakpamé"):
        r = client.post("/api/v1/intersections", json={"nom": nom})
        assert r.status_code == 201

    # Filtre nom insensible à la casse (contient)
    r_filtre = client.get("/api/v1/intersections", params={"nom": "lomé"})
    assert r_filtre.status_code == 200
    liste_filtree = r_filtre.json()
    assert not _contient_cle_id(liste_filtree)
    noms_filtres = [item["nom"] for item in liste_filtree]
    assert noms_filtres == ["Carrefour Lomé Port", "Rond-Point LOMÉ Centre"]

    # Pagination avec tri stable
    page_1 = client.get("/api/v1/intersections", params={"limit": 2, "offset": 0}).json()
    page_2 = client.get("/api/v1/intersections", params={"limit": 2, "offset": 2}).json()
    assert not _contient_cle_id(page_1)
    assert not _contient_cle_id(page_2)
    assert [x["nom"] for x in page_1] + [x["nom"] for x in page_2] == [
        "Carrefour Atakpamé",
        "Carrefour Kara",
        "Carrefour Lomé Port",
        "Rond-Point LOMÉ Centre",
    ]

    # Bornes de pagination respectées (max 200)
    assert client.get("/api/v1/intersections", params={"limit": 201}).status_code == 422

    # Filtre direction sur les voies d'une branche et d'une intersection
    inter_tid = page_1[0]["tracking_id"]
    b1_tid = client.post(
        f"/api/v1/intersections/{inter_tid}/branches",
        json={"nom": "Nord", "angle_degres": 0.0},
    ).json()["tracking_id"]
    b2_tid = client.post(
        f"/api/v1/intersections/{inter_tid}/branches",
        json={"nom": "Sud", "angle_degres": 180.0},
    ).json()["tracking_id"]

    client.post(f"/api/v1/branches/{b1_tid}/voies", json={"nom": "N-E1", "direction": "ENTRANTE", "position": 1})
    client.post(f"/api/v1/branches/{b1_tid}/voies", json={"nom": "N-S1", "direction": "SORTANTE", "position": 1})
    client.post(f"/api/v1/branches/{b2_tid}/voies", json={"nom": "S-E1", "direction": "ENTRANTE", "position": 1})

    voies_b1_ent = client.get(f"/api/v1/branches/{b1_tid}/voies", params={"direction": "ENTRANTE"}).json()
    assert not _contient_cle_id(voies_b1_ent)
    assert [v["nom"] for v in voies_b1_ent] == ["N-E1"]

    voies_inter_ent = client.get(
        f"/api/v1/intersections/{inter_tid}/voies", params={"direction": "ENTRANTE"}
    ).json()
    assert not _contient_cle_id(voies_inter_ent)
    assert {v["nom"] for v in voies_inter_ent} == {"N-E1", "S-E1"}


def test_uuid_invalide_tracking_id_fourni_et_validations_metier(
    env_test: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, SessionLocale = env_test

    # UUID invalide dans l'URL -> 422
    assert client.get("/api/v1/intersections/pas-un-uuid").status_code == 422
    assert client.get("/api/v1/branches/12345").status_code == 422
    assert client.get("/api/v1/voies/xyz").status_code == 422
    assert client.get("/api/v1/intersections/invalide/validation").status_code == 422

    # tracking_id ou id fourni par le client -> refusé (422)
    assert (
        client.post(
            "/api/v1/intersections",
            json={"nom": "Test", "tracking_id": str(uuid4())},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/intersections",
            json={"nom": "Test", "id": 42},
        ).status_code
        == 422
    )

    inter_tid = client.post("/api/v1/intersections", json={"nom": "Valide"}).json()["tracking_id"]

    # Nom blanc après strip -> 422
    assert client.post("/api/v1/intersections", json={"nom": "   "}).status_code == 422
    assert (
        client.post(
            f"/api/v1/intersections/{inter_tid}/branches",
            json={"nom": "   ", "angle_degres": 90.0},
        ).status_code
        == 422
    )

    # bool refusé sur angle_degres et position -> 422
    assert (
        client.post(
            f"/api/v1/intersections/{inter_tid}/branches",
            json={"nom": "Est", "angle_degres": True},
        ).status_code
        == 422
    )
    b_tid = client.post(
        f"/api/v1/intersections/{inter_tid}/branches",
        json={"nom": "Est", "angle_degres": 90.0},
    ).json()["tracking_id"]
    assert (
        client.post(
            f"/api/v1/branches/{b_tid}/voies",
            json={"nom": "V1", "direction": "ENTRANTE", "position": True},
        ).status_code
        == 422
    )

    # Vérification directe au niveau IntersectionService (sans passer par Pydantic)
    with SessionLocale() as session:
        service = IntersectionService(
            IntersectionRepository(session),
            BrancheRepository(session),
            VoieRepository(session),
        )
        with pytest.raises(ErreurValidationIntersection):
            service.creer_intersection(nom="   ")
        with pytest.raises(ErreurValidationIntersection):
            service.creer_branche(UUID(inter_tid), nom="Sud", angle_degres=True)  # type: ignore[arg-type]
        with pytest.raises(ErreurValidationIntersection):
            service.creer_branche(UUID(inter_tid), nom="Sud", angle_degres=float("nan"))
        with pytest.raises(ErreurValidationIntersection):
            service.creer_voie(
                UUID(b_tid), nom="V", direction=DirectionVoie.ENTRANTE, position=True  # type: ignore[arg-type]
            )
        with pytest.raises(SuppressionImpossibleErreur):
            service.supprimer_intersection(UUID(inter_tid))
