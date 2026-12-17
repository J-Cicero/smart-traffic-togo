"""Tests unitaires des entités du module observation."""

from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

from app.observation.entities import (
    PARAMETRES_CLASSES_PROVISOIRES,
    ClasseVehicule,
    ComptageClasse,
    EvaluationMesure,
    MesureVoie,
    ParametresClasse,
    ResumeMesures,
)
from app.observation.exceptions import ErreurConfigurationObservation
from app.observation.indicateurs import CalculIndicateursFile

CLASSES_ORDRE_LIBRE = (
    ClasseVehicule.CAMION,
    ClasseVehicule.MOTO,
    ClasseVehicule.BUS,
    ClasseVehicule.VOITURE,
    ClasseVehicule.TRICYCLE,
    ClasseVehicule.MINIBUS,
)


def _comptages_complets(ordre: tuple[ClasseVehicule, ...] = CLASSES_ORDRE_LIBRE) -> tuple[ComptageClasse, ...]:
    return tuple(ComptageClasse(classe=c, nombre_en_file=0, nombre_arrives=0) for c in ordre)


def test_parametres_classe_valide_et_fige() -> None:
    p = ParametresClasse(ClasseVehicule.MOTO, 10, 10, False)
    assert p.classe == ClasseVehicule.MOTO
    assert p.temps_passage_dixiemes_s == 10
    assert p.delai_demarrage_dixiemes_s == 10
    assert p.calibre is False

    with pytest.raises(FrozenInstanceError):
        p.calibre = True  # type: ignore[misc]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"classe": "MOTO", "temps_passage_dixiemes_s": 10, "delai_demarrage_dixiemes_s": 10, "calibre": False},
        {"classe": ClasseVehicule.MOTO, "temps_passage_dixiemes_s": 0, "delai_demarrage_dixiemes_s": 10, "calibre": False},
        {"classe": ClasseVehicule.MOTO, "temps_passage_dixiemes_s": -1, "delai_demarrage_dixiemes_s": 10, "calibre": False},
        {"classe": ClasseVehicule.MOTO, "temps_passage_dixiemes_s": True, "delai_demarrage_dixiemes_s": 10, "calibre": False},
        {"classe": ClasseVehicule.MOTO, "temps_passage_dixiemes_s": 10.0, "delai_demarrage_dixiemes_s": 10, "calibre": False},
        {"classe": ClasseVehicule.MOTO, "temps_passage_dixiemes_s": 10, "delai_demarrage_dixiemes_s": -1, "calibre": False},
        {"classe": ClasseVehicule.MOTO, "temps_passage_dixiemes_s": 10, "delai_demarrage_dixiemes_s": True, "calibre": False},
        {"classe": ClasseVehicule.MOTO, "temps_passage_dixiemes_s": 10, "delai_demarrage_dixiemes_s": 5.5, "calibre": False},
        {"classe": ClasseVehicule.MOTO, "temps_passage_dixiemes_s": 10, "delai_demarrage_dixiemes_s": 10, "calibre": 1},
        {"classe": ClasseVehicule.MOTO, "temps_passage_dixiemes_s": 10, "delai_demarrage_dixiemes_s": 10, "calibre": "oui"},
    ],
)
def test_parametres_classe_invalides(kwargs: dict[str, object]) -> None:
    with pytest.raises(ErreurConfigurationObservation):
        ParametresClasse(**kwargs)  # type: ignore[arg-type]


def test_comptage_classe_valide_invalide_et_fige() -> None:
    c = ComptageClasse(ClasseVehicule.MOTO, 0, 0)
    assert c.nombre_en_file == 0
    assert c.nombre_arrives == 0

    with pytest.raises(FrozenInstanceError):
        c.nombre_en_file = 2  # type: ignore[misc]

    for mauvais in (-1, True, 1.5):
        with pytest.raises(ErreurConfigurationObservation):
            ComptageClasse(ClasseVehicule.MOTO, mauvais, 0)  # type: ignore[arg-type]
        with pytest.raises(ErreurConfigurationObservation):
            ComptageClasse(ClasseVehicule.MOTO, 0, mauvais)  # type: ignore[arg-type]


def test_mesure_voie_valide_et_figee() -> None:
    for conf in (0, 0.5, 1):
        m = MesureVoie(
            id_mesure="m1",
            id_voie="v1",
            horodatage_s=100,
            periode_s=5,
            confiance=conf,
            version_modele="v0.1",
            comptages=_comptages_complets(),
        )
        assert m.confiance == conf

    with pytest.raises(FrozenInstanceError):
        m.horodatage_s = 101  # type: ignore[misc]


@pytest.mark.parametrize(
    "modifs",
    [
        {"id_mesure": ""},
        {"id_mesure": "   "},
        {"id_voie": ""},
        {"id_voie": "   "},
        {"version_modele": ""},
        {"version_modele": "   "},
        {"horodatage_s": -1},
        {"horodatage_s": True},
        {"periode_s": 0},
        {"periode_s": True},
        {"confiance": -0.1},
        {"confiance": 1.1},
        {"confiance": float("nan")},
        {"confiance": float("inf")},
        {"confiance": True},
        {"confiance": "0.5"},
        {"comptages": _comptages_complets()[:5]},
        {"comptages": _comptages_complets() + (ComptageClasse(ClasseVehicule.MOTO, 0, 0),)},
        {
            "comptages": _comptages_complets()[:5]
            + (ComptageClasse(ClasseVehicule.CAMION, 0, 0),)
        },
        {"comptages": list(_comptages_complets())},
        {"comptages": _comptages_complets()[:5] + ("pas_un_comptage",)},
    ],
)
def test_mesure_voie_invalides(modifs: dict[str, object]) -> None:
    base: dict[str, object] = {
        "id_mesure": "m1",
        "id_voie": "v1",
        "horodatage_s": 100,
        "periode_s": 5,
        "confiance": 0.9,
        "version_modele": "v0.1",
        "comptages": _comptages_complets(),
    }
    base.update(modifs)
    with pytest.raises(ErreurConfigurationObservation):
        MesureVoie(**base)  # type: ignore[arg-type]


def test_evaluation_et_resume_mesures_valides_invalides_et_figes() -> None:
    ev = EvaluationMesure(age_s=0, fiable=True)
    res_none = ResumeMesures(age_max_s=None, toutes_fiables=False)
    res_ok = ResumeMesures(age_max_s=5, toutes_fiables=True)
    assert ev.age_s == 0
    assert res_none.age_max_s is None
    assert res_ok.age_max_s == 5

    with pytest.raises(FrozenInstanceError):
        ev.fiable = False  # type: ignore[misc]
    with pytest.raises(FrozenInstanceError):
        res_ok.toutes_fiables = False  # type: ignore[misc]

    for mauvais_age in (-1, True, 1.5):
        with pytest.raises(ErreurConfigurationObservation):
            EvaluationMesure(age_s=mauvais_age, fiable=True)  # type: ignore[arg-type]
        with pytest.raises(ErreurConfigurationObservation):
            ResumeMesures(age_max_s=mauvais_age, toutes_fiables=True)  # type: ignore[arg-type]

    with pytest.raises(ErreurConfigurationObservation):
        EvaluationMesure(age_s=0, fiable=1)  # type: ignore[arg-type]
    with pytest.raises(ErreurConfigurationObservation):
        ResumeMesures(age_max_s=0, toutes_fiables=1)  # type: ignore[arg-type]


def test_parametres_classes_provisoires() -> None:
    assert len(PARAMETRES_CLASSES_PROVISOIRES) == 6
    classes = [p.classe for p in PARAMETRES_CLASSES_PROVISOIRES]
    assert len(set(classes)) == 6
    assert all(p.calibre is False for p in PARAMETRES_CLASSES_PROVISOIRES)

    par_classe = {p.classe: p for p in PARAMETRES_CLASSES_PROVISOIRES}
    assert (
        par_classe[ClasseVehicule.MOTO].temps_passage_dixiemes_s
        < par_classe[ClasseVehicule.TRICYCLE].temps_passage_dixiemes_s
        < par_classe[ClasseVehicule.CAMION].temps_passage_dixiemes_s
    )
    assert (
        par_classe[ClasseVehicule.MOTO].delai_demarrage_dixiemes_s
        < par_classe[ClasseVehicule.TRICYCLE].delai_demarrage_dixiemes_s
        < par_classe[ClasseVehicule.CAMION].delai_demarrage_dixiemes_s
    )

    calcul = CalculIndicateursFile(PARAMETRES_CLASSES_PROVISOIRES)
    assert calcul is not None
