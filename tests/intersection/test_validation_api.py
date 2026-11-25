"""Tests de la route GET /api/v1/intersections/{tracking_id}/validation."""

from __future__ import annotations

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.core.database import Base, get_session, obtenir_moteur
from app.main import creer_application
from tests.intersection.test_api import _contient_cle_id


@pytest.fixture
def client_api() -> Generator[TestClient, None, None]:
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
        yield client

    application.dependency_overrides.clear()
    moteur.dispose()


def test_validation_carrefour_4_branches_cree_via_api_est_valide(
    client_api: TestClient,
) -> None:
    inter_tid = client_api.post(
        "/api/v1/intersections",
        json={"nom": "Carrefour 4 Branches", "description": "Topologie complète"},
    ).json()["tracking_id"]

    for nom_b, angle in (("Nord", 0.0), ("Est", 90.0), ("Sud", 180.0), ("Ouest", 270.0)):
        b_tid = client_api.post(
            f"/api/v1/intersections/{inter_tid}/branches",
            json={"nom": nom_b, "angle_degres": angle},
        ).json()["tracking_id"]
        assert (
            client_api.post(
                f"/api/v1/branches/{b_tid}/voies",
                json={"nom": f"{nom_b} Entrante", "direction": "ENTRANTE", "position": 1},
            ).status_code
            == 201
        )
        assert (
            client_api.post(
                f"/api/v1/branches/{b_tid}/voies",
                json={"nom": f"{nom_b} Sortante", "direction": "SORTANTE", "position": 1},
            ).status_code
            == 201
        )

    resp = client_api.get(f"/api/v1/intersections/{inter_tid}/validation")
    assert resp.status_code == 200
    corps = resp.json()
    assert not _contient_cle_id(corps)
    assert corps["est_valide"] is True
    assert corps["etapes_executees"] == ["identite", "topologie", "voies"]
    assert corps["anomalies"] == []


def test_validation_carrefour_2_branches_invalide_nombre_branches_insuffisant(
    client_api: TestClient,
) -> None:
    inter_tid = client_api.post(
        "/api/v1/intersections",
        json={"nom": "Carrefour Incomplet"},
    ).json()["tracking_id"]

    for nom_b, angle in (("Nord", 0.0), ("Sud", 180.0)):
        b_tid = client_api.post(
            f"/api/v1/intersections/{inter_tid}/branches",
            json={"nom": nom_b, "angle_degres": angle},
        ).json()["tracking_id"]
        client_api.post(
            f"/api/v1/branches/{b_tid}/voies",
            json={"nom": f"{nom_b} Entrante", "direction": "ENTRANTE", "position": 1},
        )
        client_api.post(
            f"/api/v1/branches/{b_tid}/voies",
            json={"nom": f"{nom_b} Sortante", "direction": "SORTANTE", "position": 1},
        )

    resp = client_api.get(f"/api/v1/intersections/{inter_tid}/validation")
    assert resp.status_code == 200
    corps = resp.json()
    assert not _contient_cle_id(corps)
    assert corps["est_valide"] is False
    codes = [a["code"] for a in corps["anomalies"]]
    assert "NOMBRE_BRANCHES_INSUFFISANT" in codes
    for anomalie in corps["anomalies"]:
        assert set(anomalie.keys()) == {"code", "message", "gravite", "champ"}
