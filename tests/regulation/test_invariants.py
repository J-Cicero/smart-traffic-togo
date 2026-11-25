"""Tests basés sur les propriétés (Hypothesis) des invariants de sécurité de MachineEtats."""

from __future__ import annotations

from hypothesis import given, settings, strategies as st
import pytest

from app.intersection.entities import ConflitBranches, Phase
from app.regulation.entities import EtatSignal, ParametresSecurite
from app.regulation.machine_etats import MachineEtats


def _construire_topologie(
    nb_phases: int,
    melanger_ordres: bool = False,
) -> tuple[tuple[Phase, ...], tuple[ConflitBranches, ...]]:
    if nb_phases == 2:
        phases = (
            Phase("ph_nord_sud", "int_1", "Nord-Sud", 1, ("br_nord", "br_sud")),
            Phase("ph_est_ouest", "int_1", "Est-Ouest", 2, ("br_est", "br_ouest")),
        )
        conflits = (
            ConflitBranches("br_nord", "br_est"),
            ConflitBranches("br_nord", "br_ouest"),
            ConflitBranches("br_sud", "br_est"),
            ConflitBranches("br_sud", "br_ouest"),
        )
    else:
        phases = (
            Phase("ph_nord", "int_1", "Nord", 1, ("br_nord",)),
            Phase("ph_est", "int_1", "Est", 2, ("br_est",)),
            Phase("ph_sud", "int_1", "Sud", 3, ("br_sud",)),
            Phase("ph_ouest", "int_1", "Ouest", 4, ("br_ouest",)),
        )
        conflits = (
            ConflitBranches("br_nord", "br_est"),
            ConflitBranches("br_nord", "br_sud"),
            ConflitBranches("br_nord", "br_ouest"),
            ConflitBranches("br_est", "br_sud"),
            ConflitBranches("br_est", "br_ouest"),
            ConflitBranches("br_sud", "br_ouest"),
        )

    if melanger_ordres:
        phases = tuple(reversed(phases))
    return phases, conflits


_STRATEGIE_SCENARIO = st.tuples(
    st.integers(min_value=5, max_value=15),   # vert_min_s
    st.integers(min_value=25, max_value=50),  # vert_max_s
    st.integers(min_value=1, max_value=5),    # jaune_s
    st.integers(min_value=0, max_value=3),    # tout_rouge_s
    st.lists(st.integers(min_value=0, max_value=10_000), min_size=40, max_size=80),  # graines durées vert
    st.booleans(),  # mélanger l'ordre d'entrée des phases
)

DUREE_SIMULATION_S = 540


def _preparer_machine(
    nb_phases: int,
    scenario: tuple[int, int, int, int, list[int], bool],
) -> tuple[MachineEtats, list[int], tuple[Phase, ...], tuple[ConflitBranches, ...]]:
    vert_min_s, vert_max_s, jaune_s, tout_rouge_s, graines_verts, melanger = scenario
    params = ParametresSecurite(
        vert_min_s=vert_min_s,
        vert_max_s=vert_max_s,
        jaune_s=jaune_s,
        tout_rouge_s=tout_rouge_s,
    )
    phases, conflits = _construire_topologie(nb_phases, melanger_ordres=melanger)
    machine = MachineEtats("int_1", phases, conflits, params)
    plage = vert_max_s - vert_min_s + 1
    durees_vert = [vert_min_s + (g % plage) for g in graines_verts]
    return machine, durees_vert, phases, conflits


@pytest.mark.parametrize("nb_phases", [2, 4])
@settings(max_examples=200, deadline=None)
@given(scenario=_STRATEGIE_SCENARIO)
def test_propriete_1_branches_vert_ou_jaune_dans_une_seule_phase(
    nb_phases: int,
    scenario: tuple[int, int, int, int, list[int], bool],
) -> None:
    machine, durees_vert, phases, _ = _preparer_machine(nb_phases, scenario)
    groupes_phases = [frozenset(p.ids_branches) for p in phases]

    etat = machine.etat_initial(maintenant_s=0, duree_vert_s=durees_vert[0])
    idx_vert = 1

    for t in range(DUREE_SIMULATION_S):
        while True:
            prochain = machine.avancer(
                etat,
                maintenant_s=t,
                duree_vert_suivante_s=durees_vert[idx_vert % len(durees_vert)],
            )
            if prochain == etat:
                break
            if prochain.etape == EtatSignal.VERT:
                idx_vert += 1
            etat = prochain

        signaux = machine.signaux(etat)
        actives = frozenset(
            s.id_branche for s in signaux if s.etat in (EtatSignal.VERT, EtatSignal.JAUNE)
        )
        if actives:
            assert any(actives <= groupe for groupe in groupes_phases)


@pytest.mark.parametrize("nb_phases", [2, 4])
@settings(max_examples=200, deadline=None)
@given(scenario=_STRATEGIE_SCENARIO)
def test_propriete_2_aucun_conflit_vert_ou_jaune_simultane(
    nb_phases: int,
    scenario: tuple[int, int, int, int, list[int], bool],
) -> None:
    machine, durees_vert, _, conflits = _preparer_machine(nb_phases, scenario)

    etat = machine.etat_initial(maintenant_s=0, duree_vert_s=durees_vert[0])
    idx_vert = 1

    for t in range(DUREE_SIMULATION_S):
        while True:
            prochain = machine.avancer(
                etat,
                maintenant_s=t,
                duree_vert_suivante_s=durees_vert[idx_vert % len(durees_vert)],
            )
            if prochain == etat:
                break
            if prochain.etape == EtatSignal.VERT:
                idx_vert += 1
            etat = prochain

        actives = frozenset(
            s.id_branche
            for s in machine.signaux(etat)
            if s.etat in (EtatSignal.VERT, EtatSignal.JAUNE)
        )
        for c in conflits:
            assert not (c.id_branche_a in actives and c.id_branche_b in actives)


@pytest.mark.parametrize("nb_phases", [2, 4])
@settings(max_examples=200, deadline=None)
@given(scenario=_STRATEGIE_SCENARIO)
def test_propriete_3_transitions_par_branche_sans_saut_interdit(
    nb_phases: int,
    scenario: tuple[int, int, int, int, list[int], bool],
) -> None:
    machine, durees_vert, _, _ = _preparer_machine(nb_phases, scenario)
    transitions_interdites = {
        (EtatSignal.VERT, EtatSignal.ROUGE),
        (EtatSignal.ROUGE, EtatSignal.JAUNE),
        (EtatSignal.JAUNE, EtatSignal.VERT),
    }

    etat = machine.etat_initial(maintenant_s=0, duree_vert_s=durees_vert[0])
    idx_vert = 1
    etats_precedents: dict[str, EtatSignal] | None = None

    for t in range(DUREE_SIMULATION_S):
        while True:
            prochain = machine.avancer(
                etat,
                maintenant_s=t,
                duree_vert_suivante_s=durees_vert[idx_vert % len(durees_vert)],
            )
            if prochain == etat:
                break
            if prochain.etape == EtatSignal.VERT:
                idx_vert += 1
            etat = prochain

        courants = {s.id_branche: s.etat for s in machine.signaux(etat)}
        if etats_precedents is not None:
            for id_b, etat_courant in courants.items():
                transition = (etats_precedents[id_b], etat_courant)
                assert transition not in transitions_interdites
        etats_precedents = courants


@pytest.mark.parametrize("nb_phases", [2, 4])
@settings(max_examples=200, deadline=None)
@given(scenario=_STRATEGIE_SCENARIO)
def test_propriete_4_durees_exactes_jaune_tout_rouge_vert(
    nb_phases: int,
    scenario: tuple[int, int, int, int, list[int], bool],
) -> None:
    machine, durees_vert, _, _ = _preparer_machine(nb_phases, scenario)
    params = machine.parametres

    duree_demandee_courante = durees_vert[0]
    etat = machine.etat_initial(maintenant_s=0, duree_vert_s=duree_demandee_courante)
    idx_vert = 1
    secondes_dans_etape = 0
    etape_cle_courante = (etat.id_phase_courante, etat.etape, etat.debut_etape_s)
    attendu_courant = duree_demandee_courante

    segments_completes = 0
    for t in range(DUREE_SIMULATION_S):
        while True:
            duree_next = durees_vert[idx_vert % len(durees_vert)]
            prochain = machine.avancer(
                etat,
                maintenant_s=t,
                duree_vert_suivante_s=duree_next,
            )
            if prochain == etat:
                break

            cle_nouvelle = (
                prochain.id_phase_courante,
                prochain.etape,
                prochain.debut_etape_s,
            )
            if cle_nouvelle != etape_cle_courante:
                assert secondes_dans_etape == attendu_courant
                segments_completes += 1
                etape_cle_courante = cle_nouvelle
                secondes_dans_etape = 0
                if prochain.etape == EtatSignal.VERT:
                    attendu_courant = duree_next
                    idx_vert += 1
                elif prochain.etape == EtatSignal.JAUNE:
                    attendu_courant = params.jaune_s
                else:
                    assert params.tout_rouge_s > 0
                    attendu_courant = params.tout_rouge_s

            etat = prochain

        secondes_dans_etape += 1

    assert segments_completes >= nb_phases * 2


@pytest.mark.parametrize("nb_phases", [2, 4])
@settings(max_examples=200, deadline=None)
@given(scenario=_STRATEGIE_SCENARIO)
def test_propriete_5_phases_servies_dans_l_ordre_en_boucle(
    nb_phases: int,
    scenario: tuple[int, int, int, int, list[int], bool],
) -> None:
    machine, durees_vert, phases, _ = _preparer_machine(nb_phases, scenario)
    ordre_attendu = [p.id_phase for p in sorted(phases, key=lambda p: p.ordre)]

    etat = machine.etat_initial(maintenant_s=0, duree_vert_s=durees_vert[0])
    idx_vert = 1
    phases_vert_servies: list[str] = [etat.id_phase_courante]

    for t in range(DUREE_SIMULATION_S):
        while True:
            prochain = machine.avancer(
                etat,
                maintenant_s=t,
                duree_vert_suivante_s=durees_vert[idx_vert % len(durees_vert)],
            )
            if prochain == etat:
                break
            if prochain.etape == EtatSignal.VERT:
                phases_vert_servies.append(prochain.id_phase_courante)
                idx_vert += 1
            etat = prochain

    assert len(phases_vert_servies) >= nb_phases + 1
    for i, id_phase in enumerate(phases_vert_servies):
        assert id_phase == ordre_attendu[i % len(ordre_attendu)]
