"""Tests unitaires de CalculIndicateursFile."""

from __future__ import annotations

import pytest

from app.observation.entities import (
    PARAMETRES_CLASSES_PROVISOIRES,
    ClasseVehicule,
    ComptageClasse,
    ParametresClasse,
)
from app.observation.exceptions import ErreurConfigurationObservation
from app.observation.indicateurs import CalculIndicateursFile


def _construire_comptages(
    en_file: dict[ClasseVehicule, int],
    nombre_arrives: int = 0,
) -> tuple[ComptageClasse, ...]:
    return tuple(
        ComptageClasse(
            classe=classe,
            nombre_en_file=en_file.get(classe, 0),
            nombre_arrives=nombre_arrives,
        )
        for classe in ClasseVehicule
    )


@pytest.mark.parametrize(
    ("en_file", "file_attendue", "ecoulement_attendu"),
    [
        ({}, 0, 0),
        ({ClasseVehicule.VOITURE: 1}, 20, 40),
        ({ClasseVehicule.MOTO: 3, ClasseVehicule.VOITURE: 2}, 70, 90),
        ({ClasseVehicule.CAMION: 1}, 35, 85),
        ({ClasseVehicule.MOTO: 1, ClasseVehicule.CAMION: 1}, 45, 95),
        ({ClasseVehicule.TRICYCLE: 2, ClasseVehicule.BUS: 1}, 66, 106),
        ({ClasseVehicule.MOTO: 10}, 100, 110),
    ],
)
def test_indicateurs_file_et_ecoulement(
    en_file: dict[ClasseVehicule, int],
    file_attendue: int,
    ecoulement_attendu: int,
) -> None:
    calcul = CalculIndicateursFile(PARAMETRES_CLASSES_PROVISOIRES)

    comptages_0 = _construire_comptages(en_file, nombre_arrives=0)
    assert calcul.file_ponderee_dixiemes_s(comptages_0) == file_attendue
    assert calcul.temps_ecoulement_dixiemes_s(comptages_0) == ecoulement_attendu

    # nombre_arrives ne change jamais les résultats
    comptages_7 = _construire_comptages(en_file, nombre_arrives=7)
    assert calcul.file_ponderee_dixiemes_s(comptages_7) == file_attendue
    assert calcul.temps_ecoulement_dixiemes_s(comptages_7) == ecoulement_attendu


def test_indicateurs_erreurs_parametres_et_comptages() -> None:
    with pytest.raises(ErreurConfigurationObservation):
        CalculIndicateursFile(PARAMETRES_CLASSES_PROVISOIRES[:5])
    with pytest.raises(ErreurConfigurationObservation):
        CalculIndicateursFile(
            PARAMETRES_CLASSES_PROVISOIRES[:5]
            + (ParametresClasse(ClasseVehicule.MOTO, 10, 10, False),)
        )
    with pytest.raises(ErreurConfigurationObservation):
        CalculIndicateursFile(PARAMETRES_CLASSES_PROVISOIRES[:5] + ("invalide",))  # type: ignore[operator]
    with pytest.raises(ErreurConfigurationObservation):
        CalculIndicateursFile(list(PARAMETRES_CLASSES_PROVISOIRES))  # type: ignore[arg-type]

    calcul = CalculIndicateursFile(PARAMETRES_CLASSES_PROVISOIRES)
    comptages = _construire_comptages({ClasseVehicule.MOTO: 1})

    for mauvais in (
        comptages[:5],
        list(comptages),
        comptages[:5] + (ComptageClasse(ClasseVehicule.MOTO, 0, 0),),
    ):
        with pytest.raises(ErreurConfigurationObservation):
            calcul.file_ponderee_dixiemes_s(mauvais)  # type: ignore[arg-type]
        with pytest.raises(ErreurConfigurationObservation):
            calcul.temps_ecoulement_dixiemes_s(mauvais)  # type: ignore[arg-type]
