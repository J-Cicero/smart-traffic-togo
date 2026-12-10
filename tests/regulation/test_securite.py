"""Tests unitaires et tests de propriétés (Hypothesis) pour ControleSecurite et ResultatBornage."""

from __future__ import annotations

from dataclasses import FrozenInstanceError
import math

from hypothesis import given, settings, strategies as st
import pytest

from app.intersection.entities import ConflitBranches
from app.regulation.entities import (
    MotifBornage,
    ParametresSecurite,
    ResultatBornage,
)
from app.regulation.exceptions import (
    ErreurConfigurationRegulation,
    ErreurPropositionInvalide,
)
from app.regulation.securite import ControleSecurite

PARAMS_TEST = ParametresSecurite(vert_min_s=10, vert_max_s=60, jaune_s=3, tout_rouge_s=2)


# ===========================================================================
# 4a. Tableau borner_duree
# ===========================================================================


@pytest.mark.parametrize(
    ("entree", "duree_attendue", "borne_attendu", "motif_attendu"),
    [
        (0, 10, True, MotifBornage.TROP_COURTE),
        (0.0, 10, True, MotifBornage.TROP_COURTE),
        (-0.0, 10, True, MotifBornage.TROP_COURTE),
        (1, 10, True, MotifBornage.TROP_COURTE),
        (9, 10, True, MotifBornage.TROP_COURTE),
        (9.4, 10, True, MotifBornage.TROP_COURTE),
        (10, 10, False, MotifBornage.AUCUN),
        (35, 35, False, MotifBornage.AUCUN),
        (39.4, 39, False, MotifBornage.AUCUN),
        (39.5, 40, False, MotifBornage.AUCUN),
        (40.5, 41, False, MotifBornage.AUCUN),
        (60, 60, False, MotifBornage.AUCUN),
        (60.4, 60, False, MotifBornage.AUCUN),
        (60.5, 60, True, MotifBornage.TROP_LONGUE),
        (61, 60, True, MotifBornage.TROP_LONGUE),
        (200, 60, True, MotifBornage.TROP_LONGUE),
        (10**30, 60, True, MotifBornage.TROP_LONGUE),
    ],
)
def test_borner_duree_cas_nominaux_et_limites(
    entree: int | float,
    duree_attendue: int,
    borne_attendu: bool,
    motif_attendu: MotifBornage,
) -> None:
    controle = ControleSecurite(PARAMS_TEST, ())
    resultat = controle.borner_duree(entree)
    assert resultat == ResultatBornage(
        duree_appliquee_s=duree_attendue,
        borne=borne_attendu,
        motif=motif_attendu,
    )


# ===========================================================================
# 4b. Propositions rejetées (ErreurPropositionInvalide)
# ===========================================================================


@pytest.mark.parametrize(
    "mauvaise_entree",
    [
        -1,
        -0.1,
        -0.4,
        True,
        False,
        None,
        "40",
        b"40",
        float("nan"),
        float("inf"),
        float("-inf"),
        [],
        {},
        (),
        40 + 0j,
    ],
)
def test_borner_duree_rejette_propositions_invalides(mauvaise_entree: object) -> None:
    controle = ControleSecurite(PARAMS_TEST, ())
    with pytest.raises(ErreurPropositionInvalide):
        controle.borner_duree(mauvaise_entree)


# ===========================================================================
# 4c. Propriétés Hypothesis (P1 à P5)
# ===========================================================================


@st.composite
def _strategie_parametres_bornes(draw: st.DrawFn) -> ParametresSecurite:
    vert_min = draw(st.integers(min_value=1, max_value=30))
    vert_max = draw(st.integers(min_value=vert_min, max_value=120))
    return ParametresSecurite(vert_min_s=vert_min, vert_max_s=vert_max, jaune_s=3, tout_rouge_s=2)


_STRATEGIE_DUREE_VALIDE = st.one_of(
    st.floats(min_value=0.0, max_value=1e12, allow_nan=False, allow_infinity=False),
    st.integers(min_value=0, max_value=10**30),
)


def _arrondi_spec(x: int | float) -> int:
    return x if isinstance(x, int) else math.floor(x + 0.5)


@settings(max_examples=200, deadline=None)
@given(params=_strategie_parametres_bornes(), x=_STRATEGIE_DUREE_VALIDE)
def test_p1_resultat_toujours_dans_plage(params: ParametresSecurite, x: int | float) -> None:
    controle = ControleSecurite(params, ())
    res = controle.borner_duree(x)
    assert params.vert_min_s <= res.duree_appliquee_s <= params.vert_max_s


@settings(max_examples=200, deadline=None)
@given(params=_strategie_parametres_bornes(), x=_STRATEGIE_DUREE_VALIDE)
def test_p2_idempotence(params: ParametresSecurite, x: int | float) -> None:
    controle = ControleSecurite(params, ())
    res1 = controle.borner_duree(x)
    res2 = controle.borner_duree(res1.duree_appliquee_s)
    assert res2.duree_appliquee_s == res1.duree_appliquee_s
    assert res2.borne is False
    assert res2.motif == MotifBornage.AUCUN


@settings(max_examples=200, deadline=None)
@given(
    params=_strategie_parametres_bornes(),
    a=_STRATEGIE_DUREE_VALIDE,
    b=_STRATEGIE_DUREE_VALIDE,
)
def test_p3_monotonie(params: ParametresSecurite, a: int | float, b: int | float) -> None:
    x, y = (a, b) if a <= b else (b, a)
    controle = ControleSecurite(params, ())
    assert controle.borner_duree(x).duree_appliquee_s <= controle.borner_duree(y).duree_appliquee_s


@settings(max_examples=200, deadline=None)
@given(params=_strategie_parametres_bornes(), x=_STRATEGIE_DUREE_VALIDE)
def test_p4_borne_vrai_exactement_si_different_de_arrondi(
    params: ParametresSecurite,
    x: int | float,
) -> None:
    controle = ControleSecurite(params, ())
    res = controle.borner_duree(x)
    arrondi = _arrondi_spec(x)
    assert res.borne is (res.duree_appliquee_s != arrondi)


@settings(max_examples=200, deadline=None)
@given(params=_strategie_parametres_bornes(), x=_STRATEGIE_DUREE_VALIDE)
def test_p5_motif_coherent_avec_arrondi(params: ParametresSecurite, x: int | float) -> None:
    controle = ControleSecurite(params, ())
    res = controle.borner_duree(x)
    arrondi = _arrondi_spec(x)
    if arrondi < params.vert_min_s:
        assert res.motif == MotifBornage.TROP_COURTE
    elif arrondi > params.vert_max_s:
        assert res.motif == MotifBornage.TROP_LONGUE
    else:
        assert res.motif == MotifBornage.AUCUN


# ===========================================================================
# 4d. Conflits et compatibilité de phases
# ===========================================================================


CONFLITS_TEST = (
    ConflitBranches("a", "b"),
    ConflitBranches("c", "b"),
)


@pytest.mark.parametrize(
    ("ids_branches", "attendu"),
    [
        ((), ()),
        (("a",), ()),
        (("a", "b"), (("a", "b"),)),
        (("b", "a"), (("a", "b"),)),
        (("a", "b", "c"), (("a", "b"), ("b", "c"))),
        (("a", "c"), ()),
        (("a", "x"), ()),
    ],
)
def test_paires_en_conflit(
    ids_branches: tuple[str, ...],
    attendu: tuple[tuple[str, str], ...],
) -> None:
    controle = ControleSecurite(PARAMS_TEST, CONFLITS_TEST)
    assert controle.paires_en_conflit(ids_branches) == attendu


@pytest.mark.parametrize(
    "mauvais_ids",
    [
        ["a", "b"],
        ("a", 1),
        ("a", ""),
        ("a", "a"),
    ],
)
def test_paires_en_conflit_entrees_invalides(mauvais_ids: object) -> None:
    controle = ControleSecurite(PARAMS_TEST, CONFLITS_TEST)
    with pytest.raises(ErreurConfigurationRegulation):
        controle.paires_en_conflit(mauvais_ids)  # type: ignore[arg-type]


def test_phases_compatibles() -> None:
    controle = ControleSecurite(PARAMS_TEST, CONFLITS_TEST)
    assert controle.phases_compatibles(("a", "c")) is True
    assert controle.phases_compatibles(("a",)) is True
    assert controle.phases_compatibles(("a", "b")) is False


def test_construction_controle_securite_invalide() -> None:
    with pytest.raises(ErreurConfigurationRegulation):
        ControleSecurite(PARAMS_TEST, (ConflitBranches("a", "a"),))

    with pytest.raises(ErreurConfigurationRegulation):
        ControleSecurite(PARAMS_TEST, [ConflitBranches("a", "b")])  # type: ignore[arg-type]

    with pytest.raises(ErreurConfigurationRegulation):
        ControleSecurite("pas_des_parametres", ())  # type: ignore[arg-type]


# ===========================================================================
# 4e. ResultatBornage
# ===========================================================================


@pytest.mark.parametrize(
    ("duree", "borne", "motif"),
    [
        (20, True, MotifBornage.AUCUN),
        (20, False, MotifBornage.TROP_COURTE),
        (20, False, MotifBornage.TROP_LONGUE),
        (True, False, MotifBornage.AUCUN),
        (False, False, MotifBornage.AUCUN),
    ],
)
def test_resultat_bornage_validation(duree: object, borne: bool, motif: MotifBornage) -> None:
    with pytest.raises(ErreurConfigurationRegulation):
        ResultatBornage(duree_appliquee_s=duree, borne=borne, motif=motif)  # type: ignore[arg-type]


def test_resultat_bornage_est_fige() -> None:
    res = ResultatBornage(duree_appliquee_s=30, borne=False, motif=MotifBornage.AUCUN)
    with pytest.raises(FrozenInstanceError):
        res.duree_appliquee_s = 40  # type: ignore[misc]
