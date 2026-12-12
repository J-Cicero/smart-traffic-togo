"""Tests unitaires et scénarios bout-en-bout pour ControleurCarrefour et ses entités."""

from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

from app.intersection.entities import ConflitBranches, Phase
from app.regulation.entities import (
    DecisionRegulation,
    DureePlanPhase,
    EtatControleur,
    EtatSignal,
    ModeFonctionnement,
    MotifBornage,
    ParametresModes,
    ParametresSecurite,
    PlanClassique,
    RaisonBascule,
    SanteEntrees,
    SourceDuree,
)
from app.regulation.exceptions import (
    ErreurConfigurationRegulation,
    ErreurTransitionRegulation,
)
from app.regulation.service import ControleurCarrefour

PHASES_2 = (
    Phase("ph_nord_sud", "int_1", "Nord-Sud", 1, ("br_nord", "br_sud")),
    Phase("ph_est_ouest", "int_1", "Est-Ouest", 2, ("br_est", "br_ouest")),
)

CONFLITS_2 = (
    ConflitBranches("br_nord", "br_est"),
    ConflitBranches("br_nord", "br_ouest"),
    ConflitBranches("br_sud", "br_est"),
    ConflitBranches("br_sud", "br_ouest"),
)

PARAMS_SECU = ParametresSecurite(vert_min_s=10, vert_max_s=60, jaune_s=3, tout_rouge_s=2)
PARAMS_MODES = ParametresModes(age_max_mesure_s=10, cycles_valides_requis=2)
PLAN_1 = PlanClassique(id_plan="plan_1", id_intersection="int_1", nom="Plan principal")
DUREES_2 = (
    DureePlanPhase("plan_1", "ph_nord_sud", 35),
    DureePlanPhase("plan_1", "ph_est_ouest", 25),
)

SANTE_SAINE = SanteEntrees(age_mesure_s=2, mesure_valide=True, calcul_operationnel=True)


def _creer_controleur() -> ControleurCarrefour:
    return ControleurCarrefour(
        id_intersection="int_1",
        phases=PHASES_2,
        conflits=CONFLITS_2,
        parametres_securite=PARAMS_SECU,
        plan=PLAN_1,
        durees=DUREES_2,
        parametres_modes=PARAMS_MODES,
    )


# ===========================================================================
# 3b. Entités et constructeur du contrôleur
# ===========================================================================


def test_decision_regulation_et_etat_controleur_valides_et_figes() -> None:
    dec_classique = DecisionRegulation(
        id_intersection="int_1",
        id_phase="ph_nord_sud",
        instant_s=0,
        mode=ModeFonctionnement.CLASSIQUE,
        source=SourceDuree.PLAN_CLASSIQUE,
        duree_appliquee_s=35,
        motif_bornage=MotifBornage.AUCUN,
        raison_classique=RaisonBascule.PANNE_CALCUL,
    )
    dec_adaptatif = DecisionRegulation(
        id_intersection="int_1",
        id_phase="ph_est_ouest",
        instant_s=140,
        mode=ModeFonctionnement.ADAPTATIF,
        source=SourceDuree.PROPOSITION,
        duree_appliquee_s=45,
        motif_bornage=MotifBornage.TROP_LONGUE,
        raison_classique=None,
    )
    assert dec_classique.source == SourceDuree.PLAN_CLASSIQUE
    assert dec_adaptatif.source == SourceDuree.PROPOSITION

    with pytest.raises(FrozenInstanceError):
        dec_classique.duree_appliquee_s = 20  # type: ignore[misc]

    ctrl = _creer_controleur()
    etat, _ = ctrl.demarrer(0)
    with pytest.raises(FrozenInstanceError):
        etat.etat_modes = etat.etat_modes  # type: ignore[misc]


@pytest.mark.parametrize(
    "kwargs",
    [
        # ADAPTATIF avec PLAN_CLASSIQUE
        {
            "id_intersection": "int_1",
            "id_phase": "ph_nord_sud",
            "instant_s": 0,
            "mode": ModeFonctionnement.ADAPTATIF,
            "source": SourceDuree.PLAN_CLASSIQUE,
            "duree_appliquee_s": 35,
            "motif_bornage": MotifBornage.AUCUN,
            "raison_classique": None,
        },
        # ADAPTATIF avec raison PANNE_CALCUL
        {
            "id_intersection": "int_1",
            "id_phase": "ph_nord_sud",
            "instant_s": 0,
            "mode": ModeFonctionnement.ADAPTATIF,
            "source": SourceDuree.PROPOSITION,
            "duree_appliquee_s": 35,
            "motif_bornage": MotifBornage.AUCUN,
            "raison_classique": RaisonBascule.PANNE_CALCUL,
        },
        # CLASSIQUE avec PROPOSITION
        {
            "id_intersection": "int_1",
            "id_phase": "ph_nord_sud",
            "instant_s": 0,
            "mode": ModeFonctionnement.CLASSIQUE,
            "source": SourceDuree.PROPOSITION,
            "duree_appliquee_s": 35,
            "motif_bornage": MotifBornage.AUCUN,
            "raison_classique": None,
        },
        # CLASSIQUE avec motif TROP_LONGUE
        {
            "id_intersection": "int_1",
            "id_phase": "ph_nord_sud",
            "instant_s": 0,
            "mode": ModeFonctionnement.CLASSIQUE,
            "source": SourceDuree.PLAN_CLASSIQUE,
            "duree_appliquee_s": 35,
            "motif_bornage": MotifBornage.TROP_LONGUE,
            "raison_classique": None,
        },
        # instant_s négatif ou bool
        {
            "id_intersection": "int_1",
            "id_phase": "ph_nord_sud",
            "instant_s": -1,
            "mode": ModeFonctionnement.CLASSIQUE,
            "source": SourceDuree.PLAN_CLASSIQUE,
            "duree_appliquee_s": 35,
            "motif_bornage": MotifBornage.AUCUN,
            "raison_classique": None,
        },
        {
            "id_intersection": "int_1",
            "id_phase": "ph_nord_sud",
            "instant_s": True,
            "mode": ModeFonctionnement.CLASSIQUE,
            "source": SourceDuree.PLAN_CLASSIQUE,
            "duree_appliquee_s": 35,
            "motif_bornage": MotifBornage.AUCUN,
            "raison_classique": None,
        },
        # duree_appliquee_s 0 ou bool
        {
            "id_intersection": "int_1",
            "id_phase": "ph_nord_sud",
            "instant_s": 0,
            "mode": ModeFonctionnement.CLASSIQUE,
            "source": SourceDuree.PLAN_CLASSIQUE,
            "duree_appliquee_s": 0,
            "motif_bornage": MotifBornage.AUCUN,
            "raison_classique": None,
        },
        {
            "id_intersection": "int_1",
            "id_phase": "ph_nord_sud",
            "instant_s": 0,
            "mode": ModeFonctionnement.CLASSIQUE,
            "source": SourceDuree.PLAN_CLASSIQUE,
            "duree_appliquee_s": True,
            "motif_bornage": MotifBornage.AUCUN,
            "raison_classique": None,
        },
    ],
)
def test_decision_regulation_invalide(kwargs: dict[str, object]) -> None:
    with pytest.raises(ErreurConfigurationRegulation):
        DecisionRegulation(**kwargs)  # type: ignore[arg-type]


def test_etat_controleur_et_constructeur_invalides() -> None:
    ctrl = _creer_controleur()
    etat, _ = ctrl.demarrer(0)

    with pytest.raises(ErreurConfigurationRegulation):
        EtatControleur("invalide", etat.etat_modes)  # type: ignore[arg-type]
    with pytest.raises(ErreurConfigurationRegulation):
        EtatControleur(etat.etat_carrefour, "invalide")  # type: ignore[arg-type]

    with pytest.raises(ErreurConfigurationRegulation):
        ControleurCarrefour(
            id_intersection="",
            phases=PHASES_2,
            conflits=CONFLITS_2,
            parametres_securite=PARAMS_SECU,
            plan=PLAN_1,
            durees=DUREES_2,
            parametres_modes=PARAMS_MODES,
        )

    plan_autre_inter = PlanClassique("plan_1", "autre_int", "Plan autre")
    with pytest.raises(ErreurConfigurationRegulation):
        ControleurCarrefour(
            id_intersection="int_1",
            phases=PHASES_2,
            conflits=CONFLITS_2,
            parametres_securite=PARAMS_SECU,
            plan=plan_autre_inter,
            durees=DUREES_2,
            parametres_modes=PARAMS_MODES,
        )


# ===========================================================================
# 3c - 3i. Scénarios déterministes du contrôleur
# ===========================================================================


def _executer_boucle(
    ctrl: ControleurCarrefour,
    fin_s: int,
    fn_sante=None,
    fn_proposition=None,
    fn_demande=None,
) -> tuple[dict[int, EtatControleur], list[DecisionRegulation]]:
    etat, dec_init = ctrl.demarrer(0)
    etats: dict[int, EtatControleur] = {0: etat}
    decisions: list[DecisionRegulation] = [dec_init]

    for t in range(1, fin_s + 1):
        sante = SANTE_SAINE if fn_sante is None else fn_sante(t)
        prop = None if fn_proposition is None else fn_proposition(t)
        demande = False if fn_demande is None else fn_demande(t)
        etat, decision = ctrl.avancer(etat, t, sante, proposition_s=prop, demande_classique=demande)
        etats[t] = etat
        if decision is not None:
            decisions.append(decision)
    return etats, decisions


def test_scenario_a_demarrage_passage_adaptatif_et_bornage() -> None:
    ctrl = _creer_controleur()
    etats, decisions = _executer_boucle(
        ctrl,
        fin_s=260,
        fn_proposition=lambda t: 45 if t < 190 else 70,
    )

    attendues = [
        DecisionRegulation("int_1", "ph_nord_sud", 0, ModeFonctionnement.CLASSIQUE, SourceDuree.PLAN_CLASSIQUE, 35, MotifBornage.AUCUN, None),
        DecisionRegulation("int_1", "ph_est_ouest", 40, ModeFonctionnement.CLASSIQUE, SourceDuree.PLAN_CLASSIQUE, 25, MotifBornage.AUCUN, None),
        DecisionRegulation("int_1", "ph_nord_sud", 70, ModeFonctionnement.CLASSIQUE, SourceDuree.PLAN_CLASSIQUE, 35, MotifBornage.AUCUN, None),
        DecisionRegulation("int_1", "ph_est_ouest", 110, ModeFonctionnement.CLASSIQUE, SourceDuree.PLAN_CLASSIQUE, 25, MotifBornage.AUCUN, None),
        DecisionRegulation("int_1", "ph_nord_sud", 140, ModeFonctionnement.ADAPTATIF, SourceDuree.PROPOSITION, 45, MotifBornage.AUCUN, None),
        DecisionRegulation("int_1", "ph_est_ouest", 190, ModeFonctionnement.ADAPTATIF, SourceDuree.PROPOSITION, 60, MotifBornage.TROP_LONGUE, None),
        DecisionRegulation("int_1", "ph_nord_sud", 255, ModeFonctionnement.ADAPTATIF, SourceDuree.PROPOSITION, 60, MotifBornage.TROP_LONGUE, None),
    ]
    assert decisions == attendues

    assert etats[34].etat_carrefour.etape == EtatSignal.VERT
    assert etats[35].etat_carrefour.etape == EtatSignal.JAUNE
    assert etats[37].etat_carrefour.etape == EtatSignal.JAUNE
    assert etats[38].etat_carrefour.etape == EtatSignal.TOUT_ROUGE
    assert etats[39].etat_carrefour.etape == EtatSignal.TOUT_ROUGE
    assert etats[40].etat_carrefour.etape == EtatSignal.VERT

    assert etats[69].etat_modes.mode == ModeFonctionnement.CLASSIQUE
    assert etats[139].etat_modes.mode == ModeFonctionnement.CLASSIQUE
    assert etats[140].etat_modes.mode == ModeFonctionnement.ADAPTATIF


def test_scenario_b_panne_en_cours_de_vert_appliquee_au_prochain_vert() -> None:
    ctrl = _creer_controleur()
    sante_panne = SanteEntrees(age_mesure_s=2, mesure_valide=True, calcul_operationnel=False)
    etats, decisions = _executer_boucle(
        ctrl,
        fin_s=200,
        fn_sante=lambda t: sante_panne if t == 150 else SANTE_SAINE,
        fn_proposition=lambda t: 45 if t < 190 else 70,
    )

    assert etats[150].etat_modes.mode == ModeFonctionnement.CLASSIQUE
    assert etats[150].etat_modes.raison == RaisonBascule.PANNE_CALCUL
    # Le VERT en cours (jusqu'à 185) n'est pas écourté
    assert etats[184].etat_carrefour.etape == EtatSignal.VERT
    assert etats[184].etat_carrefour.id_phase_courante == "ph_nord_sud"
    assert etats[185].etat_carrefour.etape == EtatSignal.JAUNE

    dec_190 = next(d for d in decisions if d.instant_s == 190)
    assert dec_190 == DecisionRegulation(
        id_intersection="int_1",
        id_phase="ph_est_ouest",
        instant_s=190,
        mode=ModeFonctionnement.CLASSIQUE,
        source=SourceDuree.PLAN_CLASSIQUE,
        duree_appliquee_s=25,
        motif_bornage=MotifBornage.AUCUN,
        raison_classique=RaisonBascule.PANNE_CALCUL,
    )


@pytest.mark.parametrize(
    "mauvaise_proposition",
    [None, "abc", float("nan"), float("inf"), -5, True, []],
)
def test_scenario_c_proposition_invalide_en_adaptatif_bascule_classique(
    mauvaise_proposition: object,
) -> None:
    ctrl = _creer_controleur()
    etats, decisions = _executer_boucle(
        ctrl,
        fin_s=145,
        fn_proposition=lambda t: mauvaise_proposition if t == 140 else 45,
    )

    dec_140 = next(d for d in decisions if d.instant_s == 140)
    assert dec_140 == DecisionRegulation(
        id_intersection="int_1",
        id_phase="ph_nord_sud",
        instant_s=140,
        mode=ModeFonctionnement.CLASSIQUE,
        source=SourceDuree.PLAN_CLASSIQUE,
        duree_appliquee_s=35,
        motif_bornage=MotifBornage.AUCUN,
        raison_classique=RaisonBascule.PANNE_CALCUL,
    )
    assert etats[140].etat_modes.mode == ModeFonctionnement.CLASSIQUE
    assert etats[140].etat_modes.raison == RaisonBascule.PANNE_CALCUL


def test_scenario_d_bornage_trop_courte_et_arrondi() -> None:
    ctrl_0 = _creer_controleur()
    _, decs_0 = _executer_boucle(
        ctrl_0,
        fin_s=145,
        fn_proposition=lambda t: 0 if t == 140 else 45,
    )
    dec_140_0 = next(d for d in decs_0 if d.instant_s == 140)
    assert dec_140_0.mode == ModeFonctionnement.ADAPTATIF
    assert dec_140_0.source == SourceDuree.PROPOSITION
    assert dec_140_0.duree_appliquee_s == 10
    assert dec_140_0.motif_bornage == MotifBornage.TROP_COURTE

    ctrl_arr = _creer_controleur()
    _, decs_arr = _executer_boucle(
        ctrl_arr,
        fin_s=145,
        fn_proposition=lambda t: 39.5 if t == 140 else 45,
    )
    dec_140_arr = next(d for d in decs_arr if d.instant_s == 140)
    assert dec_140_arr.mode == ModeFonctionnement.ADAPTATIF
    assert dec_140_arr.source == SourceDuree.PROPOSITION
    assert dec_140_arr.duree_appliquee_s == 40
    assert dec_140_arr.motif_bornage == MotifBornage.AUCUN


def test_scenario_e_demande_operateur_puis_retour_adaptatif() -> None:
    ctrl = _creer_controleur()
    etats, decisions = _executer_boucle(
        ctrl,
        fin_s=550,
        fn_proposition=lambda _: 45,
        fn_demande=lambda t: 145 <= t <= 300,
    )

    assert etats[144].etat_modes.mode == ModeFonctionnement.ADAPTATIF
    assert etats[145].etat_modes.mode == ModeFonctionnement.CLASSIQUE
    assert etats[145].etat_modes.raison == RaisonBascule.DEMANDE_OPERATEUR

    # Fin de la demande à t=301 ; le 1er nouveau cycle après t=300 démarre à t=360 (1re fin de cycle)
    # puis 2e fin de cycle à t=430 => retour ADAPTATIF à t=430
    assert etats[301].etat_modes.mode == ModeFonctionnement.CLASSIQUE
    assert etats[359].etat_modes.cycles_valides == 0
    assert etats[360].etat_modes.mode == ModeFonctionnement.CLASSIQUE
    assert etats[360].etat_modes.cycles_valides == 1
    assert etats[429].etat_modes.mode == ModeFonctionnement.CLASSIQUE
    assert etats[430].etat_modes.mode == ModeFonctionnement.ADAPTATIF
    assert next(d for d in decisions if d.instant_s == 430).mode == ModeFonctionnement.ADAPTATIF


def test_scenario_f_erreurs_temps_passe_et_types() -> None:
    ctrl = _creer_controleur()
    etat0, _ = ctrl.demarrer(100)
    etat0_copie = etat0

    with pytest.raises(ErreurTransitionRegulation):
        ctrl.avancer(etat0, maintenant_s=99, sante=SANTE_SAINE)
    assert etat0 == etat0_copie

    with pytest.raises(ErreurConfigurationRegulation):
        ctrl.avancer(etat0, maintenant_s=101, sante="pas_sante")  # type: ignore[arg-type]
    with pytest.raises(ErreurConfigurationRegulation):
        ctrl.avancer("pas_etat", maintenant_s=101, sante=SANTE_SAINE)  # type: ignore[arg-type]
    with pytest.raises(ErreurConfigurationRegulation):
        ctrl.avancer(etat0, maintenant_s=101, sante=SANTE_SAINE, demande_classique=1)  # type: ignore[arg-type]
    with pytest.raises(ErreurConfigurationRegulation):
        ctrl.signaux("pas_etat")  # type: ignore[arg-type]


def test_decisions_uniquement_au_demarrage_du_vert_et_proposition_ignoree_en_classique() -> None:
    ctrl = _creer_controleur()
    etat, dec0 = ctrl.demarrer(0)
    nb_verts_demarres = 1
    decisions = [dec0]

    for t in range(1, 601):
        # En mode CLASSIQUE (ex: demande_classique=True), proposition invalide ignorée sans erreur ni panne
        demande = t <= 120
        prop: object = "PROPOSITION_INVALIDE_IGNOREE" if demande else 40
        etape_avant = etat.etat_carrefour.etape
        etat, dec = ctrl.avancer(etat, t, SANTE_SAINE, proposition_s=prop, demande_classique=demande)
        etape_apres = etat.etat_carrefour.etape
        if etape_avant != EtatSignal.VERT and etape_apres == EtatSignal.VERT:
            nb_verts_demarres += 1
            assert dec is not None
            decisions.append(dec)
        else:
            assert dec is None

    assert len(decisions) == nb_verts_demarres
    assert decisions[0].instant_s == 0
    assert ctrl.signaux(etat) is not None
