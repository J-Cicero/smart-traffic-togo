"""Tests unitaires des entités et règles de validation de app/regulation/entities.py."""

from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

from app.regulation.entities import (
    DureePlanPhase,
    EtatCarrefour,
    EtatSignal,
    ParametresSecurite,
    PlanClassique,
    SignalBranche,
)
from app.regulation.exceptions import ErreurConfigurationRegulation


def test_etat_signal_valeurs_attendues() -> None:
    assert [e.value for e in EtatSignal] == ["VERT", "JAUNE", "TOUT_ROUGE", "ROUGE"]


def test_parametres_securite_valides_et_immuables() -> None:
    params = ParametresSecurite(vert_min_s=10, vert_max_s=60, jaune_s=3, tout_rouge_s=0)
    assert params.vert_min_s == 10
    assert params.vert_max_s == 60
    assert params.jaune_s == 3
    assert params.tout_rouge_s == 0

    with pytest.raises(FrozenInstanceError):
        params.vert_min_s = 12  # type: ignore[misc]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"vert_min_s": 0, "vert_max_s": 60, "jaune_s": 3, "tout_rouge_s": 2},
        {"vert_min_s": -5, "vert_max_s": 60, "jaune_s": 3, "tout_rouge_s": 2},
        {"vert_min_s": 30, "vert_max_s": 20, "jaune_s": 3, "tout_rouge_s": 2},
        {"vert_min_s": 10, "vert_max_s": 60, "jaune_s": 0, "tout_rouge_s": 2},
        {"vert_min_s": 10, "vert_max_s": 60, "jaune_s": -1, "tout_rouge_s": 2},
        {"vert_min_s": 10, "vert_max_s": 60, "jaune_s": 3, "tout_rouge_s": -1},
        # bool refusé
        {"vert_min_s": True, "vert_max_s": 60, "jaune_s": 3, "tout_rouge_s": 2},
        {"vert_min_s": 10, "vert_max_s": True, "jaune_s": 3, "tout_rouge_s": 2},
        {"vert_min_s": 10, "vert_max_s": 60, "jaune_s": True, "tout_rouge_s": 2},
        {"vert_min_s": 10, "vert_max_s": 60, "jaune_s": 3, "tout_rouge_s": False},
        # float ou str refusé
        {"vert_min_s": 10.0, "vert_max_s": 60, "jaune_s": 3, "tout_rouge_s": 2},
        {"vert_min_s": 10, "vert_max_s": "60", "jaune_s": 3, "tout_rouge_s": 2},
    ],
)
def test_parametres_securite_invalides_levent_erreur_configuration(kwargs: dict[str, object]) -> None:
    with pytest.raises(ErreurConfigurationRegulation):
        ParametresSecurite(**kwargs)  # type: ignore[arg-type]


def test_etat_carrefour_valide_et_immuable() -> None:
    for etape in (EtatSignal.VERT, EtatSignal.JAUNE, EtatSignal.TOUT_ROUGE):
        etat = EtatCarrefour(
            id_intersection="int_1",
            id_phase_courante="ph_1",
            etape=etape,
            debut_etape_s=0,
            fin_etape_s=10,
        )
        assert etat.etape == etape

    with pytest.raises(FrozenInstanceError):
        etat.fin_etape_s = 20  # type: ignore[misc]


@pytest.mark.parametrize(
    "kwargs",
    [
        {
            "id_intersection": "",
            "id_phase_courante": "ph_1",
            "etape": EtatSignal.VERT,
            "debut_etape_s": 0,
            "fin_etape_s": 10,
        },
        {
            "id_intersection": "int_1",
            "id_phase_courante": "   ",
            "etape": EtatSignal.VERT,
            "debut_etape_s": 0,
            "fin_etape_s": 10,
        },
        # ROUGE interdit pour EtatCarrefour
        {
            "id_intersection": "int_1",
            "id_phase_courante": "ph_1",
            "etape": EtatSignal.ROUGE,
            "debut_etape_s": 0,
            "fin_etape_s": 10,
        },
        {
            "id_intersection": "int_1",
            "id_phase_courante": "ph_1",
            "etape": "VERT",
            "debut_etape_s": 0,
            "fin_etape_s": 10,
        },
        # fin <= debut refusé
        {
            "id_intersection": "int_1",
            "id_phase_courante": "ph_1",
            "etape": EtatSignal.VERT,
            "debut_etape_s": 10,
            "fin_etape_s": 10,
        },
        {
            "id_intersection": "int_1",
            "id_phase_courante": "ph_1",
            "etape": EtatSignal.VERT,
            "debut_etape_s": 15,
            "fin_etape_s": 10,
        },
        # bool refusé
        {
            "id_intersection": "int_1",
            "id_phase_courante": "ph_1",
            "etape": EtatSignal.VERT,
            "debut_etape_s": False,
            "fin_etape_s": 10,
        },
        {
            "id_intersection": "int_1",
            "id_phase_courante": "ph_1",
            "etape": EtatSignal.VERT,
            "debut_etape_s": 0,
            "fin_etape_s": True,
        },
    ],
)
def test_etat_carrefour_invalide_leve_erreur_configuration(kwargs: dict[str, object]) -> None:
    with pytest.raises(ErreurConfigurationRegulation):
        EtatCarrefour(**kwargs)  # type: ignore[arg-type]


def test_signal_branche_valide_invalide_et_immuable() -> None:
    sig = SignalBranche(id_branche="br_nord", etat=EtatSignal.VERT)
    assert sig.id_branche == "br_nord"
    assert sig.etat == EtatSignal.VERT

    with pytest.raises(FrozenInstanceError):
        sig.etat = EtatSignal.ROUGE  # type: ignore[misc]

    with pytest.raises(ErreurConfigurationRegulation):
        SignalBranche(id_branche="", etat=EtatSignal.VERT)

    with pytest.raises(ErreurConfigurationRegulation):
        SignalBranche(id_branche="br_nord", etat="VERT")  # type: ignore[arg-type]


def test_plan_classique_valide_et_immuable() -> None:
    plan = PlanClassique(id_plan="plan_1", id_intersection="int_1", nom="Plan nominal")
    assert plan.id_plan == "plan_1"
    assert plan.id_intersection == "int_1"
    assert plan.nom == "Plan nominal"

    with pytest.raises(FrozenInstanceError):
        plan.nom = "Autre"  # type: ignore[misc]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"id_plan": "", "id_intersection": "int_1", "nom": "Plan"},
        {"id_plan": "   ", "id_intersection": "int_1", "nom": "Plan"},
        {"id_plan": None, "id_intersection": "int_1", "nom": "Plan"},
        {"id_plan": 5, "id_intersection": "int_1", "nom": "Plan"},
        {"id_plan": "plan_1", "id_intersection": "", "nom": "Plan"},
        {"id_plan": "plan_1", "id_intersection": "int_1", "nom": "   "},
        {"id_plan": "plan_1", "id_intersection": "int_1", "nom": 5},
    ],
)
def test_plan_classique_invalide_leve_erreur_configuration(kwargs: dict[str, object]) -> None:
    with pytest.raises(ErreurConfigurationRegulation):
        PlanClassique(**kwargs)  # type: ignore[arg-type]


def test_duree_plan_phase_valide_et_immuable() -> None:
    duree = DureePlanPhase(id_plan="plan_1", id_phase="ph_a", duree_vert_s=35)
    assert duree.id_plan == "plan_1"
    assert duree.id_phase == "ph_a"
    assert duree.duree_vert_s == 35

    with pytest.raises(FrozenInstanceError):
        duree.duree_vert_s = 40  # type: ignore[misc]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"id_plan": "plan_1", "id_phase": "ph_a", "duree_vert_s": 0},
        {"id_plan": "plan_1", "id_phase": "ph_a", "duree_vert_s": -1},
        {"id_plan": "plan_1", "id_phase": "ph_a", "duree_vert_s": True},
        {"id_plan": "plan_1", "id_phase": "ph_a", "duree_vert_s": False},
        {"id_plan": "plan_1", "id_phase": "ph_a", "duree_vert_s": 35.0},
        {"id_plan": "plan_1", "id_phase": "ph_a", "duree_vert_s": "35"},
        {"id_plan": "plan_1", "id_phase": "", "duree_vert_s": 35},
        {"id_plan": "", "id_phase": "ph_a", "duree_vert_s": 35},
    ],
)
def test_duree_plan_phase_invalide_leve_erreur_configuration(kwargs: dict[str, object]) -> None:
    with pytest.raises(ErreurConfigurationRegulation):
        DureePlanPhase(**kwargs)  # type: ignore[arg-type]
