"""Tests basés sur les propriétés (Hypothesis) des invariants de ControleurCarrefour."""

from __future__ import annotations

from hypothesis import given, settings, strategies as st

from app.intersection.entities import ConflitBranches, Phase
from app.regulation.entities import (
    DureePlanPhase,
    EtatSignal,
    ModeFonctionnement,
    ParametresModes,
    ParametresSecurite,
    PlanClassique,
    SanteEntrees,
    SourceDuree,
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

PHASES_4 = (
    Phase("ph_nord", "int_1", "Nord", 1, ("br_nord",)),
    Phase("ph_est", "int_1", "Est", 2, ("br_est",)),
    Phase("ph_sud", "int_1", "Sud", 3, ("br_sud",)),
    Phase("ph_ouest", "int_1", "Ouest", 4, ("br_ouest",)),
)
CONFLITS_4 = (
    ConflitBranches("br_nord", "br_est"),
    ConflitBranches("br_nord", "br_sud"),
    ConflitBranches("br_nord", "br_ouest"),
    ConflitBranches("br_est", "br_sud"),
    ConflitBranches("br_est", "br_ouest"),
    ConflitBranches("br_sud", "br_ouest"),
)

PLAN_1 = PlanClassique(id_plan="plan_1", id_intersection="int_1", nom="Plan V0")
TRANSITIONS_INTERDITES_BRANCHE = {
    (EtatSignal.VERT, EtatSignal.ROUGE),
    (EtatSignal.ROUGE, EtatSignal.JAUNE),
    (EtatSignal.JAUNE, EtatSignal.VERT),
}


_STRATEGIE_PROPOSITION = st.one_of(
    st.none(),
    st.integers(min_value=-5, max_value=10**6),
    st.floats(allow_nan=True, allow_infinity=True),
    st.text(max_size=5),
    st.booleans(),
    st.lists(st.integers(), max_size=3),
)

_STRATEGIE_SANTE = st.builds(
    SanteEntrees,
    age_mesure_s=st.one_of(st.none(), st.integers(min_value=0, max_value=30)),
    mesure_valide=st.booleans(),
    calcul_operationnel=st.booleans(),
)


@st.composite
def _strategie_scenario_controleur(draw: st.DrawFn) -> dict[str, object]:
    nb_phases = draw(st.sampled_from((2, 4)))
    phases = PHASES_2 if nb_phases == 2 else PHASES_4
    conflits = CONFLITS_2 if nb_phases == 2 else CONFLITS_4

    vert_min = draw(st.integers(min_value=5, max_value=15))
    vert_max = draw(st.integers(min_value=30, max_value=90))
    jaune = draw(st.integers(min_value=1, max_value=5))
    tout_rouge = draw(st.integers(min_value=0, max_value=3))
    params_secu = ParametresSecurite(vert_min, vert_max, jaune, tout_rouge)

    durees_vals = draw(
        st.lists(st.integers(min_value=vert_min, max_value=vert_max), min_size=nb_phases, max_size=nb_phases)
    )
    durees = tuple(
        DureePlanPhase("plan_1", p.id_phase, val) for p, val in zip(phases, durees_vals, strict=True)
    )

    params_modes = ParametresModes(
        age_max_mesure_s=draw(st.integers(min_value=1, max_value=20)),
        cycles_valides_requis=draw(st.integers(min_value=1, max_value=4)),
    )

    # 30 étapes de 20 s couvrant 600 s pour garder le tirage Hypothesis rapide
    # tout en simulant seconde par seconde de t=0 à t=600
    santes = draw(st.lists(_STRATEGIE_SANTE, min_size=60, max_size=60))
    demandes = draw(st.lists(st.booleans(), min_size=60, max_size=60))
    propositions = draw(st.lists(_STRATEGIE_PROPOSITION, min_size=60, max_size=60))

    return {
        "phases": phases,
        "conflits": conflits,
        "params_secu": params_secu,
        "durees": durees,
        "params_modes": params_modes,
        "santes": santes,
        "demandes": demandes,
        "propositions": propositions,
    }


@settings(max_examples=200, deadline=None)
@given(scenario=_strategie_scenario_controleur())
def test_invariants_controleur_carrefour(scenario: dict[str, object]) -> None:
    phases: tuple[Phase, ...] = scenario["phases"]  # type: ignore[assignment]
    conflits: tuple[ConflitBranches, ...] = scenario["conflits"]  # type: ignore[assignment]
    params_secu: ParametresSecurite = scenario["params_secu"]  # type: ignore[assignment]
    durees: tuple[DureePlanPhase, ...] = scenario["durees"]  # type: ignore[assignment]
    params_modes: ParametresModes = scenario["params_modes"]  # type: ignore[assignment]
    santes: list[SanteEntrees] = scenario["santes"]  # type: ignore[assignment]
    demandes: list[bool] = scenario["demandes"]  # type: ignore[assignment]
    propositions: list[object] = scenario["propositions"]  # type: ignore[assignment]

    durees_plan_map = {d.id_phase: d.duree_vert_s for d in durees}
    paires_conflit = [(c.id_branche_a, c.id_branche_b) for c in conflits]

    ctrl = ControleurCarrefour(
        id_intersection="int_1",
        phases=phases,
        conflits=conflits,
        parametres_securite=params_secu,
        plan=PLAN_1,
        durees=durees,
        parametres_modes=params_modes,
    )

    # P4 : aucune exception levée sur l'ensemble de la simulation
    etat, dec_init = ctrl.demarrer(0)
    decisions = [dec_init]
    nb_verts_demarres = 1

    signaux_init = {s.id_branche: s.etat for s in ctrl.signaux(etat)}
    etats_precedents_branches = dict(signaux_init)

    # P1 à t=0
    for a, b in paires_conflit:
        assert not (
            signaux_init[a] in (EtatSignal.VERT, EtatSignal.JAUNE)
            and signaux_init[b] in (EtatSignal.VERT, EtatSignal.JAUNE)
        )

    for t in range(1, 601):
        idx = (t - 1) // 10
        etape_avant = etat.etat_carrefour.etape
        etat, dec = ctrl.avancer(
            etat,
            t,
            santes[idx],
            proposition_s=propositions[idx],
            demande_classique=demandes[idx],
        )
        etape_apres = etat.etat_carrefour.etape
        if etape_avant != EtatSignal.VERT and etape_apres == EtatSignal.VERT:
            nb_verts_demarres += 1
            assert dec is not None
            decisions.append(dec)
        else:
            assert dec is None

        signaux_t = {s.id_branche: s.etat for s in ctrl.signaux(etat)}
        # P1 : aucune paire en conflit en VERT ou JAUNE simultanément
        for a, b in paires_conflit:
            assert not (
                signaux_t[a] in (EtatSignal.VERT, EtatSignal.JAUNE)
                and signaux_t[b] in (EtatSignal.VERT, EtatSignal.JAUNE)
            )
        # P5 : transitions par branche sûres
        for br, nouvel_etat in signaux_t.items():
            ancien_etat = etats_precedents_branches[br]
            assert (ancien_etat, nouvel_etat) not in TRANSITIONS_INTERDITES_BRANCHE
            etats_precedents_branches[br] = nouvel_etat

    # P6 : exactement une décision par VERT démarré
    assert len(decisions) == nb_verts_demarres

    for dec in decisions:
        # P2 : durée dans [vert_min_s, vert_max_s]
        assert params_secu.vert_min_s <= dec.duree_appliquee_s <= params_secu.vert_max_s
        # P7 & P3 : source cohérente et durée du plan en CLASSIQUE
        if dec.mode == ModeFonctionnement.ADAPTATIF:
            assert dec.source == SourceDuree.PROPOSITION
        else:
            assert dec.source == SourceDuree.PLAN_CLASSIQUE
            assert dec.duree_appliquee_s == durees_plan_map[dec.id_phase]
