"""Tests unitaires de ControleMesures."""

from __future__ import annotations

import pytest

from app.observation.controle_mesures import ControleMesures
from app.observation.entities import (
    ClasseVehicule,
    ComptageClasse,
    EvaluationMesure,
    MesureVoie,
    ResumeMesures,
)
from app.observation.exceptions import ErreurConfigurationObservation


def _mesure(
    id_voie: str,
    horodatage_s: int,
    confiance: float,
    id_mesure: str = "m1",
) -> MesureVoie:
    comptages = tuple(
        ComptageClasse(classe=c, nombre_en_file=0, nombre_arrives=0) for c in ClasseVehicule
    )
    return MesureVoie(
        id_mesure=id_mesure,
        id_voie=id_voie,
        horodatage_s=horodatage_s,
        periode_s=5,
        confiance=confiance,
        version_modele="v0.1",
        comptages=comptages,
    )


@pytest.mark.parametrize(
    ("horodatage_s", "confiance", "age_attendu", "fiable_attendu"),
    [
        (98, 0.9, 2, True),
        (100, 0.6, 0, True),
        (100, 0.59, 0, False),
        (50, 1.0, 50, True),
        (101, 1.0, 0, False),
    ],
)
def test_evaluer_mesure(
    horodatage_s: int,
    confiance: float,
    age_attendu: int,
    fiable_attendu: bool,
) -> None:
    controle = ControleMesures(confiance_min=0.6)
    res = controle.evaluer(_mesure("v1", horodatage_s, confiance), maintenant_s=100)
    assert res == EvaluationMesure(age_s=age_attendu, fiable=fiable_attendu)


@pytest.mark.parametrize("mauvaise_conf", [-0.1, 1.1, float("nan"), True, "0.5"])
def test_controle_mesures_confiance_min_invalide(mauvaise_conf: object) -> None:
    with pytest.raises(ErreurConfigurationObservation):
        ControleMesures(confiance_min=mauvaise_conf)  # type: ignore[arg-type]


@pytest.mark.parametrize("mauvais_maintenant", [-1, True, 1.5])
def test_evaluer_maintenant_invalide(mauvais_maintenant: object) -> None:
    controle = ControleMesures(confiance_min=0.6)
    with pytest.raises(ErreurConfigurationObservation):
        controle.evaluer(_mesure("v1", 98, 0.9), maintenant_s=mauvais_maintenant)  # type: ignore[arg-type]


def test_resumer_cas_nominaux_et_limites() -> None:
    controle = ControleMesures(confiance_min=0.6)
    attendues = ("v1", "v2")

    assert controle.resumer(
        attendues,
        (_mesure("v1", 98, 0.9), _mesure("v2", 95, 0.8)),
        maintenant_s=100,
    ) == ResumeMesures(5, True)

    assert controle.resumer(
        attendues,
        (_mesure("v1", 98, 0.9), _mesure("v2", 95, 0.5)),
        maintenant_s=100,
    ) == ResumeMesures(5, False)

    assert controle.resumer(
        attendues,
        (_mesure("v1", 98, 0.9),),
        maintenant_s=100,
    ) == ResumeMesures(None, False)

    assert controle.resumer(attendues, (), maintenant_s=100) == ResumeMesures(None, False)

    # C'est la dernière mesure de v1 qui compte (99, pas 90)
    assert controle.resumer(
        attendues,
        (_mesure("v1", 90, 0.9, "m1"), _mesure("v1", 99, 0.9, "m2"), _mesure("v2", 95, 0.8, "m3")),
        maintenant_s=100,
    ) == ResumeMesures(5, True)

    # Voie non attendue v3 ignorée
    assert controle.resumer(
        attendues,
        (_mesure("v1", 98, 0.9, "m1"), _mesure("v2", 95, 0.8, "m2"), _mesure("v3", 10, 0.1, "m3")),
        maintenant_s=100,
    ) == ResumeMesures(5, True)

    # Mesure du futur non fiable
    assert controle.resumer(
        attendues,
        (_mesure("v1", 101, 0.9), _mesure("v2", 95, 0.8)),
        maintenant_s=100,
    ) == ResumeMesures(5, False)

    # Seuil de confiance inclusif et âge 0
    assert controle.resumer(
        attendues,
        (_mesure("v1", 100, 0.6), _mesure("v2", 100, 0.6)),
        maintenant_s=100,
    ) == ResumeMesures(0, True)

    # Égalité d'horodatage : départage alphabétique sur id_mesure ("m2" > "m1")
    assert controle.resumer(
        attendues,
        (_mesure("v1", 98, 0.9, "m1"), _mesure("v1", 98, 0.1, "m2"), _mesure("v2", 95, 0.8, "m3")),
        maintenant_s=100,
    ) == ResumeMesures(5, False)


def test_resumer_entrees_invalides() -> None:
    controle = ControleMesures(confiance_min=0.6)
    mesure = _mesure("v1", 98, 0.9)

    for mauvaises_voies in ((), ("v1", "v1"), ["v1", "v2"], ("v1", "")):
        with pytest.raises(ErreurConfigurationObservation):
            controle.resumer(mauvaises_voies, (mesure,), maintenant_s=100)  # type: ignore[arg-type]

    with pytest.raises(ErreurConfigurationObservation):
        controle.resumer(("v1",), (mesure, "pas_une_mesure"), maintenant_s=100)  # type: ignore[arg-type]
