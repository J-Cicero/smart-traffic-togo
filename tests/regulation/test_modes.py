"""Tests unitaires et tests de propriétés (Hypothesis) pour SuperviseurModes."""

from __future__ import annotations

from dataclasses import FrozenInstanceError

from hypothesis import given, settings, strategies as st
import pytest

from app.regulation.entities import (
    EtatModes,
    ModeFonctionnement,
    ParametresModes,
    RaisonBascule,
    SanteEntrees,
)
from app.regulation.exceptions import ErreurConfigurationRegulation
from app.regulation.modes import SuperviseurModes

PARAMS_MODES_TEST = ParametresModes(age_max_mesure_s=10, cycles_valides_requis=3)
SANTE_SAINE = SanteEntrees(age_mesure_s=2, mesure_valide=True, calcul_operationnel=True)


# ===========================================================================
# 3a. Validation des entités (SanteEntrees, ParametresModes, EtatModes)
# ===========================================================================


def test_sante_entrees_valide_et_figee() -> None:
    s1 = SanteEntrees(age_mesure_s=None, mesure_valide=True, calcul_operationnel=True)
    s2 = SanteEntrees(age_mesure_s=0, mesure_valide=True, calcul_operationnel=True)
    assert s1.age_mesure_s is None
    assert s2.age_mesure_s == 0

    with pytest.raises(FrozenInstanceError):
        s2.age_mesure_s = 1  # type: ignore[misc]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"age_mesure_s": -1, "mesure_valide": True, "calcul_operationnel": True},
        {"age_mesure_s": True, "mesure_valide": True, "calcul_operationnel": True},
        {"age_mesure_s": 1.5, "mesure_valide": True, "calcul_operationnel": True},
        {"age_mesure_s": "3", "mesure_valide": True, "calcul_operationnel": True},
        {"age_mesure_s": 2, "mesure_valide": 1, "calcul_operationnel": True},
        {"age_mesure_s": 2, "mesure_valide": None, "calcul_operationnel": True},
        {"age_mesure_s": 2, "mesure_valide": "oui", "calcul_operationnel": True},
        {"age_mesure_s": 2, "mesure_valide": True, "calcul_operationnel": 1},
        {"age_mesure_s": 2, "mesure_valide": True, "calcul_operationnel": None},
        {"age_mesure_s": 2, "mesure_valide": True, "calcul_operationnel": "oui"},
    ],
)
def test_sante_entrees_invalide(kwargs: dict[str, object]) -> None:
    with pytest.raises(ErreurConfigurationRegulation):
        SanteEntrees(**kwargs)  # type: ignore[arg-type]


def test_parametres_modes_valide_et_fige() -> None:
    p = ParametresModes(age_max_mesure_s=10, cycles_valides_requis=3)
    assert p.age_max_mesure_s == 10
    assert p.cycles_valides_requis == 3

    with pytest.raises(FrozenInstanceError):
        p.cycles_valides_requis = 5  # type: ignore[misc]


@pytest.mark.parametrize(
    ("age_max", "cycles_requis"),
    [
        (0, 3),
        (10, 0),
        (True, 3),
        (10, True),
        (10.0, 3),
    ],
)
def test_parametres_modes_invalide(age_max: object, cycles_requis: object) -> None:
    with pytest.raises(ErreurConfigurationRegulation):
        ParametresModes(age_max_mesure_s=age_max, cycles_valides_requis=cycles_requis)  # type: ignore[arg-type]


def test_etat_modes_valide_et_fige() -> None:
    e1 = EtatModes(ModeFonctionnement.CLASSIQUE, None, 0)
    e2 = EtatModes(ModeFonctionnement.CLASSIQUE, RaisonBascule.PANNE_CALCUL, 2)
    e3 = EtatModes(ModeFonctionnement.ADAPTATIF, None, 0)
    assert e1.cycles_valides == 0
    assert e2.raison == RaisonBascule.PANNE_CALCUL
    assert e3.mode == ModeFonctionnement.ADAPTATIF

    with pytest.raises(FrozenInstanceError):
        e1.cycles_valides = 1  # type: ignore[misc]


@pytest.mark.parametrize(
    ("mode", "raison", "cycles"),
    [
        (ModeFonctionnement.ADAPTATIF, RaisonBascule.PANNE_CALCUL, 0),
        (ModeFonctionnement.ADAPTATIF, None, 1),
        (ModeFonctionnement.CLASSIQUE, None, -1),
        (ModeFonctionnement.CLASSIQUE, None, True),
        ("CLASSIQUE", None, 0),
    ],
)
def test_etat_modes_invalide(mode: object, raison: object, cycles: object) -> None:
    with pytest.raises(ErreurConfigurationRegulation):
        EtatModes(mode=mode, raison=raison, cycles_valides=cycles)  # type: ignore[arg-type]


# ===========================================================================
# 3b. diagnostiquer
# ===========================================================================


@pytest.mark.parametrize(
    ("age", "valide", "calcul", "demande", "attendu"),
    [
        (2, True, True, False, None),
        (10, True, True, False, None),
        (11, True, True, False, RaisonBascule.MESURE_PERIMEE),
        (None, True, True, False, RaisonBascule.MESURE_ABSENTE),
        (2, False, True, False, RaisonBascule.MESURE_INVALIDE),
        (2, True, False, False, RaisonBascule.PANNE_CALCUL),
        (2, True, True, True, RaisonBascule.DEMANDE_OPERATEUR),
        # Priorités
        (None, False, False, True, RaisonBascule.DEMANDE_OPERATEUR),
        (None, False, False, False, RaisonBascule.PANNE_CALCUL),
        (None, False, True, False, RaisonBascule.MESURE_ABSENTE),
        (11, False, True, False, RaisonBascule.MESURE_INVALIDE),
    ],
)
def test_diagnostiquer_cas_et_priorites(
    age: int | None,
    valide: bool,
    calcul: bool,
    demande: bool,
    attendu: RaisonBascule | None,
) -> None:
    superviseur = SuperviseurModes(PARAMS_MODES_TEST)
    sante = SanteEntrees(age_mesure_s=age, mesure_valide=valide, calcul_operationnel=calcul)
    assert superviseur.diagnostiquer(sante, demande) == attendu


def test_superviseur_types_invalides() -> None:
    with pytest.raises(ErreurConfigurationRegulation):
        SuperviseurModes("invalide")  # type: ignore[arg-type]

    superviseur = SuperviseurModes(PARAMS_MODES_TEST)
    with pytest.raises(ErreurConfigurationRegulation):
        superviseur.diagnostiquer(None, False)  # type: ignore[arg-type]
    with pytest.raises(ErreurConfigurationRegulation):
        superviseur.diagnostiquer(SANTE_SAINE, 1)  # type: ignore[arg-type]
    with pytest.raises(ErreurConfigurationRegulation):
        superviseur.evaluer("pas_un_etat", SANTE_SAINE, False, False)  # type: ignore[arg-type]
    with pytest.raises(ErreurConfigurationRegulation):
        superviseur.evaluer(superviseur.etat_initial(), SANTE_SAINE, False, 1)  # type: ignore[arg-type]


# ===========================================================================
# 3c. evaluer
# ===========================================================================


def test_evaluer_demarrage_et_passage_adaptatif() -> None:
    superviseur = SuperviseurModes(PARAMS_MODES_TEST)
    e0 = superviseur.etat_initial()
    assert e0 == EtatModes(ModeFonctionnement.CLASSIQUE, None, 0)

    # fin_de_cycle=False n'incrémente pas le compteur
    e_sans_fin = superviseur.evaluer(e0, SANTE_SAINE, demande_classique=False, fin_de_cycle=False)
    assert e_sans_fin == EtatModes(ModeFonctionnement.CLASSIQUE, None, 0)

    e1 = superviseur.evaluer(e0, SANTE_SAINE, demande_classique=False, fin_de_cycle=True)
    assert e1 == EtatModes(ModeFonctionnement.CLASSIQUE, None, 1)

    e2 = superviseur.evaluer(e1, SANTE_SAINE, demande_classique=False, fin_de_cycle=True)
    assert e2 == EtatModes(ModeFonctionnement.CLASSIQUE, None, 2)

    e3 = superviseur.evaluer(e2, SANTE_SAINE, demande_classique=False, fin_de_cycle=True)
    assert e3 == EtatModes(ModeFonctionnement.ADAPTATIF, None, 0)


def test_evaluer_interruption_avant_retour_et_conservation_raison() -> None:
    superviseur = SuperviseurModes(PARAMS_MODES_TEST)
    e2 = EtatModes(ModeFonctionnement.CLASSIQUE, None, 2)

    sante_perimee = SanteEntrees(age_mesure_s=11, mesure_valide=True, calcul_operationnel=True)
    e_ko = superviseur.evaluer(e2, sante_perimee, demande_classique=False, fin_de_cycle=False)
    assert e_ko == EtatModes(ModeFonctionnement.CLASSIQUE, RaisonBascule.MESURE_PERIMEE, 0)

    # La raison est conservée pendant le rétablissement
    e_rec1 = superviseur.evaluer(e_ko, SANTE_SAINE, demande_classique=False, fin_de_cycle=True)
    assert e_rec1 == EtatModes(ModeFonctionnement.CLASSIQUE, RaisonBascule.MESURE_PERIMEE, 1)

    e_rec2 = superviseur.evaluer(e_rec1, SANTE_SAINE, demande_classique=False, fin_de_cycle=True)
    assert e_rec2 == EtatModes(ModeFonctionnement.CLASSIQUE, RaisonBascule.MESURE_PERIMEE, 2)

    e_rec3 = superviseur.evaluer(e_rec2, SANTE_SAINE, demande_classique=False, fin_de_cycle=True)
    assert e_rec3 == EtatModes(ModeFonctionnement.ADAPTATIF, None, 0)


def test_evaluer_stabilite_et_repli_immediat_depuis_adaptatif() -> None:
    superviseur = SuperviseurModes(PARAMS_MODES_TEST)
    e_adapt = EtatModes(ModeFonctionnement.ADAPTATIF, None, 0)

    assert superviseur.evaluer(e_adapt, SANTE_SAINE, False, False) == e_adapt
    assert superviseur.evaluer(e_adapt, SANTE_SAINE, False, True) == e_adapt

    sante_panne = SanteEntrees(age_mesure_s=2, mesure_valide=True, calcul_operationnel=False)
    e_panne = superviseur.evaluer(e_adapt, sante_panne, demande_classique=False, fin_de_cycle=False)
    assert e_panne == EtatModes(ModeFonctionnement.CLASSIQUE, RaisonBascule.PANNE_CALCUL, 0)

    e_op = superviseur.evaluer(e_adapt, SANTE_SAINE, demande_classique=True, fin_de_cycle=False)
    assert e_op == EtatModes(ModeFonctionnement.CLASSIQUE, RaisonBascule.DEMANDE_OPERATEUR, 0)


def test_evaluer_compteur_reste_zero_si_probleme_et_demande_operateur() -> None:
    superviseur = SuperviseurModes(PARAMS_MODES_TEST)
    etat = EtatModes(ModeFonctionnement.CLASSIQUE, RaisonBascule.MESURE_INVALIDE, 2)
    sante_absente = SanteEntrees(age_mesure_s=None, mesure_valide=True, calcul_operationnel=True)

    etat = superviseur.evaluer(etat, sante_absente, demande_classique=False, fin_de_cycle=True)
    assert etat == EtatModes(ModeFonctionnement.CLASSIQUE, RaisonBascule.MESURE_ABSENTE, 0)

    # Demande opérateur maintenue pendant 10 fins de cycle
    for _ in range(10):
        etat = superviseur.evaluer(etat, SANTE_SAINE, demande_classique=True, fin_de_cycle=True)
        assert etat == EtatModes(ModeFonctionnement.CLASSIQUE, RaisonBascule.DEMANDE_OPERATEUR, 0)

    # Après arrêt de la demande opérateur, il faut encore 3 fins de cycle saines
    etat = superviseur.evaluer(etat, SANTE_SAINE, demande_classique=False, fin_de_cycle=True)
    assert etat == EtatModes(ModeFonctionnement.CLASSIQUE, RaisonBascule.DEMANDE_OPERATEUR, 1)
    etat = superviseur.evaluer(etat, SANTE_SAINE, demande_classique=False, fin_de_cycle=True)
    assert etat == EtatModes(ModeFonctionnement.CLASSIQUE, RaisonBascule.DEMANDE_OPERATEUR, 2)
    etat = superviseur.evaluer(etat, SANTE_SAINE, demande_classique=False, fin_de_cycle=True)
    assert etat == EtatModes(ModeFonctionnement.ADAPTATIF, None, 0)


def test_evaluer_un_seul_cycle_requis() -> None:
    superviseur = SuperviseurModes(ParametresModes(age_max_mesure_s=10, cycles_valides_requis=1))
    e0 = superviseur.etat_initial()
    e1 = superviseur.evaluer(e0, SANTE_SAINE, demande_classique=False, fin_de_cycle=True)
    assert e1 == EtatModes(ModeFonctionnement.ADAPTATIF, None, 0)


# ===========================================================================
# 3d. Propriétés Hypothesis (P1 à P4) avec modèle de référence indépendant
# ===========================================================================


_STRATEGIE_SANTE = st.builds(
    SanteEntrees,
    age_mesure_s=st.one_of(st.none(), st.integers(min_value=0, max_value=30)),
    mesure_valide=st.booleans(),
    calcul_operationnel=st.booleans(),
)

_STRATEGIE_EVENEMENTS = st.lists(
    st.tuples(_STRATEGIE_SANTE, st.booleans(), st.booleans()),
    min_size=1,
    max_size=60,
)


@settings(max_examples=200, deadline=None)
@given(
    age_max=st.integers(min_value=1, max_value=20),
    cycles_requis=st.integers(min_value=1, max_value=5),
    evenements=_STRATEGIE_EVENEMENTS,
)
def test_proprietes_superviseur_modes(
    age_max: int,
    cycles_requis: int,
    evenements: list[tuple[SanteEntrees, bool, bool]],
) -> None:
    params = ParametresModes(age_max_mesure_s=age_max, cycles_valides_requis=cycles_requis)
    superviseur = SuperviseurModes(params)
    etat = superviseur.etat_initial()

    # Modèle de référence indépendant (compteur simple de fins de cycle saines consécutives)
    ref_adaptatif = False
    ref_compteur = 0

    for sante, demande, fin_cycle in evenements:
        diag = superviseur.diagnostiquer(sante, demande)
        etat_suiv = superviseur.evaluer(etat, sante, demande, fin_cycle)

        # P3 : tout état produit est valide (vérifié en plus explicitement)
        assert isinstance(etat_suiv, EtatModes)
        if etat_suiv.mode == ModeFonctionnement.ADAPTATIF:
            assert etat_suiv.raison is None
            assert etat_suiv.cycles_valides == 0

        # P1 : si diagnostiquer() n'est pas None, résultat = (CLASSIQUE, cette raison, 0)
        if diag is not None:
            assert etat_suiv == EtatModes(ModeFonctionnement.CLASSIQUE, diag, 0)
            ref_adaptatif = False
            ref_compteur = 0
        else:
            if ref_adaptatif:
                # P4 : depuis ADAPTATIF, une évaluation saine reste ADAPTATIF
                assert etat_suiv.mode == ModeFonctionnement.ADAPTATIF
            else:
                if fin_cycle:
                    ref_compteur += 1
                    if ref_compteur >= cycles_requis:
                        ref_adaptatif = True
                        ref_compteur = 0
                # P2 : passage CLASSIQUE -> ADAPTATIF exactement après cycles_requis fins de cycle saines consécutives
                if ref_adaptatif:
                    assert etat_suiv == EtatModes(ModeFonctionnement.ADAPTATIF, None, 0)
                else:
                    assert etat_suiv.mode == ModeFonctionnement.CLASSIQUE
                    assert etat_suiv.cycles_valides == ref_compteur

        etat = etat_suiv
