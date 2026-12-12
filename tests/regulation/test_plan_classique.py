"""Tests unitaires, d'intégration et de propriétés (Hypothesis) pour ExecutionPlanClassique."""

from __future__ import annotations

from hypothesis import given, settings, strategies as st
import pytest

from app.intersection.entities import ConflitBranches, Phase
from app.regulation.entities import (
    DureePlanPhase,
    EtatSignal,
    ParametresSecurite,
    PlanClassique,
)
from app.regulation.exceptions import (
    ErreurConfigurationRegulation,
    ErreurTransitionRegulation,
)
from app.regulation.machine_etats import MachineEtats
from app.regulation.plan_classique import ExecutionPlanClassique

PARAMS_TEST = ParametresSecurite(vert_min_s=10, vert_max_s=60, jaune_s=3, tout_rouge_s=2)
PARAMS_SANS_TR = ParametresSecurite(vert_min_s=10, vert_max_s=60, jaune_s=3, tout_rouge_s=0)

PLAN_TEST = PlanClassique(id_plan="plan_1", id_intersection="int_1", nom="Plan V0")

PHASES_2 = (
    Phase("ph_nord_sud", "int_1", "Nord-Sud", 1, ("br_nord", "br_sud")),
    Phase("ph_est_ouest", "int_1", "Est-Ouest", 2, ("br_est", "br_ouest")),
)

PHASES_4 = (
    Phase("ph_nord", "int_1", "Nord", 1, ("br_nord",)),
    Phase("ph_est", "int_1", "Est", 2, ("br_est",)),
    Phase("ph_sud", "int_1", "Sud", 3, ("br_sud",)),
    Phase("ph_ouest", "int_1", "Ouest", 4, ("br_ouest",)),
)

CONFLITS_2_PHASES = (
    ConflitBranches("br_nord", "br_est"),
    ConflitBranches("br_nord", "br_ouest"),
    ConflitBranches("br_sud", "br_est"),
    ConflitBranches("br_sud", "br_ouest"),
)

CONFLITS_4_PHASES = (
    ConflitBranches("br_nord", "br_est"),
    ConflitBranches("br_nord", "br_sud"),
    ConflitBranches("br_nord", "br_ouest"),
    ConflitBranches("br_est", "br_sud"),
    ConflitBranches("br_est", "br_ouest"),
    ConflitBranches("br_sud", "br_ouest"),
)

DUREES_2_PHASES = (
    DureePlanPhase("plan_1", "ph_nord_sud", 35),
    DureePlanPhase("plan_1", "ph_est_ouest", 25),
)

DUREES_4_PHASES = (
    DureePlanPhase("plan_1", "ph_nord", 20),
    DureePlanPhase("plan_1", "ph_est", 30),
    DureePlanPhase("plan_1", "ph_sud", 20),
    DureePlanPhase("plan_1", "ph_ouest", 40),
)


# ===========================================================================
# 3b. Constructeur et validation de configuration
# ===========================================================================


def test_constructeur_plan_classique_valide() -> None:
    execution = ExecutionPlanClassique(PLAN_TEST, DUREES_2_PHASES, PHASES_2, PARAMS_TEST)
    assert execution.plan == PLAN_TEST
    assert execution.parametres == PARAMS_TEST
    assert execution.phases == PHASES_2
    assert execution.duree_vert_initiale_s() == 35
    assert execution.duree_cycle_s() == 70


@pytest.mark.parametrize(
    ("plan", "durees", "phases", "parametres"),
    [
        # Mauvais types de paramètres principaux
        ("pas_un_plan", DUREES_2_PHASES, PHASES_2, PARAMS_TEST),
        (PLAN_TEST, DUREES_2_PHASES, PHASES_2, "pas_des_parametres"),
        (PLAN_TEST, list(DUREES_2_PHASES), PHASES_2, PARAMS_TEST),
        (PLAN_TEST, DUREES_2_PHASES, list(PHASES_2), PARAMS_TEST),
        # Mauvais type d'élément dans phases ou durees
        (PLAN_TEST, DUREES_2_PHASES, (PHASES_2[0], "pas_une_phase"), PARAMS_TEST),
        (PLAN_TEST, (DUREES_2_PHASES[0], "pas_une_duree"), PHASES_2, PARAMS_TEST),
        # Phases vide
        (PLAN_TEST, (), (), PARAMS_TEST),
        # id_phase dupliqué parmi les phases
        (
            PLAN_TEST,
            DUREES_2_PHASES,
            (
                Phase("ph_nord_sud", "int_1", "A", 1, ("br_nord",)),
                Phase("ph_nord_sud", "int_1", "B", 2, ("br_est",)),
            ),
            PARAMS_TEST,
        ),
        # ordre dupliqué parmi les phases
        (
            PLAN_TEST,
            DUREES_2_PHASES,
            (
                Phase("ph_nord_sud", "int_1", "A", 1, ("br_nord",)),
                Phase("ph_est_ouest", "int_1", "B", 1, ("br_est",)),
            ),
            PARAMS_TEST,
        ),
        # phase appartenant à une autre intersection
        (
            PLAN_TEST,
            DUREES_2_PHASES,
            (
                PHASES_2[0],
                Phase("ph_est_ouest", "int_autre", "Est-Ouest", 2, ("br_est", "br_ouest")),
            ),
            PARAMS_TEST,
        ),
        # durée appartenant à un autre plan
        (
            PLAN_TEST,
            (
                DUREES_2_PHASES[0],
                DureePlanPhase("plan_autre", "ph_est_ouest", 25),
            ),
            PHASES_2,
            PARAMS_TEST,
        ),
        # deux durées pour la même phase
        (
            PLAN_TEST,
            (
                DureePlanPhase("plan_1", "ph_nord_sud", 35),
                DureePlanPhase("plan_1", "ph_nord_sud", 25),
                DureePlanPhase("plan_1", "ph_est_ouest", 25),
            ),
            PHASES_2,
            PARAMS_TEST,
        ),
        # une phase sans durée
        (
            PLAN_TEST,
            (DureePlanPhase("plan_1", "ph_nord_sud", 35),),
            PHASES_2,
            PARAMS_TEST,
        ),
        # une durée qui référence une phase inconnue
        (
            PLAN_TEST,
            (
                DureePlanPhase("plan_1", "ph_nord_sud", 35),
                DureePlanPhase("plan_1", "ph_est_ouest", 25),
                DureePlanPhase("plan_1", "ph_inconnue", 20),
            ),
            PHASES_2,
            PARAMS_TEST,
        ),
        # durée hors [vert_min_s, vert_max_s]
        (
            PLAN_TEST,
            (
                DureePlanPhase("plan_1", "ph_nord_sud", 9),
                DureePlanPhase("plan_1", "ph_est_ouest", 25),
            ),
            PHASES_2,
            PARAMS_TEST,
        ),
        (
            PLAN_TEST,
            (
                DureePlanPhase("plan_1", "ph_nord_sud", 35),
                DureePlanPhase("plan_1", "ph_est_ouest", 61),
            ),
            PHASES_2,
            PARAMS_TEST,
        ),
    ],
)
def test_constructeur_refuse_configurations_invalides(
    plan: object,
    durees: object,
    phases: object,
    parametres: object,
) -> None:
    with pytest.raises(ErreurConfigurationRegulation):
        ExecutionPlanClassique(plan, durees, phases, parametres)  # type: ignore[arg-type]


def test_constructeur_bornes_exactes_min_et_max_acceptees() -> None:
    durees_bornes = (
        DureePlanPhase("plan_1", "ph_nord_sud", 10),
        DureePlanPhase("plan_1", "ph_est_ouest", 60),
    )
    execution = ExecutionPlanClassique(PLAN_TEST, durees_bornes, PHASES_2, PARAMS_TEST)
    assert execution.duree_vert_s("ph_nord_sud") == 10
    assert execution.duree_vert_s("ph_est_ouest") == 60


def test_constructeur_trie_phases_dans_le_desordre() -> None:
    plan_ordonne = ExecutionPlanClassique(PLAN_TEST, DUREES_2_PHASES, PHASES_2, PARAMS_TEST)
    plan_desordre = ExecutionPlanClassique(
        PLAN_TEST,
        tuple(reversed(DUREES_2_PHASES)),
        (PHASES_2[1], PHASES_2[0]),
        PARAMS_TEST,
    )

    assert plan_desordre.phases == plan_ordonne.phases
    assert plan_desordre.duree_vert_initiale_s() == plan_ordonne.duree_vert_initiale_s() == 35
    assert plan_desordre.id_phase_suivante("ph_nord_sud") == plan_ordonne.id_phase_suivante("ph_nord_sud")
    assert plan_desordre.id_phase_suivante("ph_est_ouest") == plan_ordonne.id_phase_suivante("ph_est_ouest")
    assert plan_desordre.duree_vert_suivante_s("ph_nord_sud") == plan_ordonne.duree_vert_suivante_s("ph_nord_sud")
    assert plan_desordre.duree_cycle_s() == plan_ordonne.duree_cycle_s()


# ===========================================================================
# 3c. Méthodes d'ExecutionPlanClassique
# ===========================================================================


def test_methodes_plan_2_phases() -> None:
    plan = ExecutionPlanClassique(PLAN_TEST, DUREES_2_PHASES, PHASES_2, PARAMS_TEST)
    assert plan.duree_vert_s("ph_nord_sud") == 35
    assert plan.duree_vert_s("ph_est_ouest") == 25
    assert plan.id_phase_suivante("ph_nord_sud") == "ph_est_ouest"
    assert plan.id_phase_suivante("ph_est_ouest") == "ph_nord_sud"
    assert plan.duree_vert_suivante_s("ph_nord_sud") == 25
    assert plan.duree_vert_suivante_s("ph_est_ouest") == 35
    assert plan.duree_vert_initiale_s() == 35
    assert plan.duree_cycle_s() == 70

    plan_sans_tr = ExecutionPlanClassique(PLAN_TEST, DUREES_2_PHASES, PHASES_2, PARAMS_SANS_TR)
    assert plan_sans_tr.duree_cycle_s() == 66

    with pytest.raises(ErreurTransitionRegulation):
        plan.duree_vert_s("inconnue")
    with pytest.raises(ErreurTransitionRegulation):
        plan.id_phase_suivante("inconnue")
    with pytest.raises(ErreurTransitionRegulation):
        plan.duree_vert_suivante_s("inconnue")


def test_duree_cycle_4_phases() -> None:
    plan_tr = ExecutionPlanClassique(PLAN_TEST, DUREES_4_PHASES, PHASES_4, PARAMS_TEST)
    assert plan_tr.duree_cycle_s() == 130

    plan_sans_tr = ExecutionPlanClassique(PLAN_TEST, DUREES_4_PHASES, PHASES_4, PARAMS_SANS_TR)
    assert plan_sans_tr.duree_cycle_s() == 122


# ===========================================================================
# 3d. Intégration avec MachineEtats
# ===========================================================================


def _simuler_seconde_par_seconde(
    machine: MachineEtats,
    plan: ExecutionPlanClassique,
    nb_cycles: int,
) -> list[tuple[str, EtatSignal]]:
    cycle_s = plan.duree_cycle_s()
    horizon_s = nb_cycles * cycle_s
    etat = machine.etat_initial(0, plan.duree_vert_initiale_s())
    trace: list[tuple[str, EtatSignal]] = []

    for t in range(horizon_s):
        while t >= etat.fin_etape_s:
            etat = machine.avancer(etat, t, plan.duree_vert_suivante_s(etat.id_phase_courante))
        trace.append((etat.id_phase_courante, etat.etape))
    return trace


def test_integration_2_phases_avec_tout_rouge() -> None:
    machine = MachineEtats("int_1", PHASES_2, CONFLITS_2_PHASES, PARAMS_TEST)
    plan = ExecutionPlanClassique(PLAN_TEST, DUREES_2_PHASES, PHASES_2, PARAMS_TEST)
    trace = _simuler_seconde_par_seconde(machine, plan, nb_cycles=3)
    cycle_s = plan.duree_cycle_s()
    assert cycle_s == 70

    for t in range(0, 35):
        assert trace[t] == ("ph_nord_sud", EtatSignal.VERT)
    for t in range(35, 38):
        assert trace[t] == ("ph_nord_sud", EtatSignal.JAUNE)
    for t in range(38, 40):
        assert trace[t] == ("ph_nord_sud", EtatSignal.TOUT_ROUGE)
    for t in range(40, 65):
        assert trace[t] == ("ph_est_ouest", EtatSignal.VERT)
    for t in range(65, 68):
        assert trace[t] == ("ph_est_ouest", EtatSignal.JAUNE)
    for t in range(68, 70):
        assert trace[t] == ("ph_est_ouest", EtatSignal.TOUT_ROUGE)
    assert trace[70] == ("ph_nord_sud", EtatSignal.VERT)

    for t in range(cycle_s):
        assert trace[t] == trace[t + cycle_s] == trace[t + 2 * cycle_s]


def test_integration_2_phases_sans_tout_rouge() -> None:
    machine = MachineEtats("int_1", PHASES_2, CONFLITS_2_PHASES, PARAMS_SANS_TR)
    plan = ExecutionPlanClassique(PLAN_TEST, DUREES_2_PHASES, PHASES_2, PARAMS_SANS_TR)
    trace = _simuler_seconde_par_seconde(machine, plan, nb_cycles=3)
    cycle_s = plan.duree_cycle_s()
    assert cycle_s == 66

    for t in range(0, 35):
        assert trace[t] == ("ph_nord_sud", EtatSignal.VERT)
    for t in range(35, 38):
        assert trace[t] == ("ph_nord_sud", EtatSignal.JAUNE)
    for t in range(38, 63):
        assert trace[t] == ("ph_est_ouest", EtatSignal.VERT)
    for t in range(63, 66):
        assert trace[t] == ("ph_est_ouest", EtatSignal.JAUNE)
    assert trace[66] == ("ph_nord_sud", EtatSignal.VERT)

    for t in range(cycle_s):
        assert trace[t] == trace[t + cycle_s] == trace[t + 2 * cycle_s]


def test_integration_4_phases_avec_tout_rouge() -> None:
    machine = MachineEtats("int_1", PHASES_4, CONFLITS_4_PHASES, PARAMS_TEST)
    plan = ExecutionPlanClassique(PLAN_TEST, DUREES_4_PHASES, PHASES_4, PARAMS_TEST)
    trace = _simuler_seconde_par_seconde(machine, plan, nb_cycles=3)
    cycle_s = plan.duree_cycle_s()
    assert cycle_s == 130

    attendus = [
        (0, 20, "ph_nord", EtatSignal.VERT),
        (20, 23, "ph_nord", EtatSignal.JAUNE),
        (23, 25, "ph_nord", EtatSignal.TOUT_ROUGE),
        (25, 55, "ph_est", EtatSignal.VERT),
        (55, 58, "ph_est", EtatSignal.JAUNE),
        (58, 60, "ph_est", EtatSignal.TOUT_ROUGE),
        (60, 80, "ph_sud", EtatSignal.VERT),
        (80, 83, "ph_sud", EtatSignal.JAUNE),
        (83, 85, "ph_sud", EtatSignal.TOUT_ROUGE),
        (85, 125, "ph_ouest", EtatSignal.VERT),
        (125, 128, "ph_ouest", EtatSignal.JAUNE),
        (128, 130, "ph_ouest", EtatSignal.TOUT_ROUGE),
    ]
    for debut, fin, id_phase, etape in attendus:
        for t in range(debut, fin):
            assert trace[t] == (id_phase, etape)
    assert trace[130] == ("ph_nord", EtatSignal.VERT)

    for t in range(cycle_s):
        assert trace[t] == trace[t + cycle_s] == trace[t + 2 * cycle_s]


# ===========================================================================
# 3e. Propriétés Hypothesis (P1 à P4)
# ===========================================================================


@st.composite
def _strategie_configuration_plan(
    draw: st.DrawFn,
) -> tuple[ParametresSecurite, tuple[Phase, ...], tuple[ConflitBranches, ...], tuple[DureePlanPhase, ...], bool]:
    vert_min = draw(st.integers(min_value=5, max_value=15))
    vert_max = draw(st.integers(min_value=30, max_value=90))
    jaune = draw(st.integers(min_value=1, max_value=5))
    tout_rouge = draw(st.integers(min_value=0, max_value=3))
    params = ParametresSecurite(
        vert_min_s=vert_min,
        vert_max_s=vert_max,
        jaune_s=jaune,
        tout_rouge_s=tout_rouge,
    )

    nb_phases = draw(st.sampled_from((2, 4)))
    if nb_phases == 2:
        phases_base = PHASES_2
        conflits = CONFLITS_2_PHASES
    else:
        phases_base = PHASES_4
        conflits = CONFLITS_4_PHASES

    durees_valeurs = draw(
        st.lists(
            st.integers(min_value=vert_min, max_value=vert_max),
            min_size=nb_phases,
            max_size=nb_phases,
        )
    )
    durees = tuple(
        DureePlanPhase("plan_1", phase.id_phase, val)
        for phase, val in zip(phases_base, durees_valeurs, strict=True)
    )
    inverser = draw(st.booleans())
    phases = tuple(reversed(phases_base)) if inverser else phases_base
    return params, phases, conflits, durees, inverser


@settings(max_examples=200, deadline=None)
@given(config=_strategie_configuration_plan())
def test_proprietes_plan_classique_en_simulation(
    config: tuple[
        ParametresSecurite,
        tuple[Phase, ...],
        tuple[ConflitBranches, ...],
        tuple[DureePlanPhase, ...],
        bool,
    ],
) -> None:
    params, phases, conflits, durees, _ = config
    machine = MachineEtats("int_1", phases, conflits, params)
    plan = ExecutionPlanClassique(PLAN_TEST, durees, phases, params)
    cycle_s = plan.duree_cycle_s()

    # P3 : durée du cycle
    somme_durees = sum(d.duree_vert_s for d in durees)
    assert cycle_s == somme_durees + len(phases) * (params.jaune_s + params.tout_rouge_s)

    # P1 : périodicité exacte sur 3 cycles
    trace = _simuler_seconde_par_seconde(machine, plan, nb_cycles=3)
    assert len(trace) == 3 * cycle_s
    for t in range(cycle_s):
        assert trace[t] == trace[t + cycle_s] == trace[t + 2 * cycle_s]

    # P2 & P4 : exactement un VERT par phase et par cycle, de la durée prévue, en ordre croissant
    phases_triees = tuple(sorted(phases, key=lambda p: p.ordre))
    premier_cycle = trace[:cycle_s]
    episodes_vert: list[tuple[str, int]] = []
    i = 0
    while i < len(premier_cycle):
        id_p, etape = premier_cycle[i]
        j = i + 1
        while j < len(premier_cycle) and premier_cycle[j] == (id_p, etape):
            j += 1
        if etape == EtatSignal.VERT:
            episodes_vert.append((id_p, j - i))
        i = j

    attendus_episodes = [(p.id_phase, plan.duree_vert_s(p.id_phase)) for p in phases_triees]
    assert episodes_vert == attendus_episodes

    # P4 : retour à la première phase au début du cycle suivant
    assert trace[cycle_s] == (phases_triees[0].id_phase, EtatSignal.VERT)
    assert plan.id_phase_suivante(phases_triees[-1].id_phase) == phases_triees[0].id_phase


def test_id_phase_initiale_2_phases() -> None:
    plan_ordre = ExecutionPlanClassique(PLAN_TEST, DUREES_2_PHASES, PHASES_2, PARAMS_TEST)
    plan_desordre = ExecutionPlanClassique(
        PLAN_TEST,
        tuple(reversed(DUREES_2_PHASES)),
        (PHASES_2[1], PHASES_2[0]),
        PARAMS_TEST,
    )
    assert plan_ordre.id_phase_initiale() == "ph_nord_sud"
    assert plan_desordre.id_phase_initiale() == "ph_nord_sud"


def test_id_phase_initiale_4_phases() -> None:
    plan_ordre = ExecutionPlanClassique(PLAN_TEST, DUREES_4_PHASES, PHASES_4, PARAMS_TEST)
    plan_desordre = ExecutionPlanClassique(
        PLAN_TEST,
        tuple(reversed(DUREES_4_PHASES)),
        tuple(reversed(PHASES_4)),
        PARAMS_TEST,
    )
    assert plan_ordre.id_phase_initiale() == "ph_nord"
    assert plan_desordre.id_phase_initiale() == "ph_nord"
