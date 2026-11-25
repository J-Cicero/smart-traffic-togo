"""Tests unitaires de la machine à états (app/regulation/machine_etats.py)."""

from __future__ import annotations

import pytest

from app.intersection.entities import ConflitBranches, Phase
from app.regulation.entities import (
    EtatCarrefour,
    EtatSignal,
    ParametresSecurite,
    SignalBranche,
)
from app.regulation.exceptions import (
    ErreurConfigurationRegulation,
    ErreurTransitionRegulation,
)
from app.regulation.machine_etats import MachineEtats


def _creer_config_2_phases() -> tuple[tuple[Phase, ...], tuple[ConflitBranches, ...]]:
    phases = (
        Phase(
            id_phase="ph_est_ouest",
            id_intersection="int_1",
            nom="Est-Ouest",
            ordre=2,
            ids_branches=("br_est", "br_ouest"),
        ),
        Phase(
            id_phase="ph_nord_sud",
            id_intersection="int_1",
            nom="Nord-Sud",
            ordre=1,
            ids_branches=("br_nord", "br_sud"),
        ),
    )
    conflits = (
        ConflitBranches("br_nord", "br_est"),
        ConflitBranches("br_nord", "br_ouest"),
        ConflitBranches("br_sud", "br_est"),
        ConflitBranches("br_sud", "br_ouest"),
    )
    return phases, conflits


def _creer_config_4_phases() -> tuple[tuple[Phase, ...], tuple[ConflitBranches, ...]]:
    phases = (
        Phase("ph_1", "int_1", "Nord", 1, ("br_nord",)),
        Phase("ph_2", "int_1", "Est", 2, ("br_est",)),
        Phase("ph_3", "int_1", "Sud", 3, ("br_sud",)),
        Phase("ph_4", "int_1", "Ouest", 4, ("br_ouest",)),
    )
    conflits = (
        ConflitBranches("br_nord", "br_est"),
        ConflitBranches("br_nord", "br_sud"),
        ConflitBranches("br_nord", "br_ouest"),
        ConflitBranches("br_est", "br_sud"),
        ConflitBranches("br_est", "br_ouest"),
        ConflitBranches("br_sud", "br_ouest"),
    )
    return phases, conflits


def test_sequence_complete_2_phases_avec_tout_rouge_et_retour_boucle() -> None:
    phases, conflits = _creer_config_2_phases()
    params = ParametresSecurite(vert_min_s=10, vert_max_s=60, jaune_s=3, tout_rouge_s=2)
    machine = MachineEtats("int_1", phases, conflits, params)

    # Démarre sur la phase d'ordre le plus petit (ph_nord_sud) même si passée en second
    e0 = machine.etat_initial(maintenant_s=100, duree_vert_s=15)
    assert e0 == EtatCarrefour("int_1", "ph_nord_sud", EtatSignal.VERT, 100, 115)
    assert machine.signaux(e0) == (
        SignalBranche("br_est", EtatSignal.ROUGE),
        SignalBranche("br_nord", EtatSignal.VERT),
        SignalBranche("br_ouest", EtatSignal.ROUGE),
        SignalBranche("br_sud", EtatSignal.VERT),
    )

    # VERT -> JAUNE à t = 115 (duree_vert_suivante_s ignorée pendant cette transition)
    e1 = machine.avancer(e0, maintenant_s=115, duree_vert_suivante_s=999)
    assert e1 == EtatCarrefour("int_1", "ph_nord_sud", EtatSignal.JAUNE, 115, 118)
    assert machine.signaux(e1) == (
        SignalBranche("br_est", EtatSignal.ROUGE),
        SignalBranche("br_nord", EtatSignal.JAUNE),
        SignalBranche("br_ouest", EtatSignal.ROUGE),
        SignalBranche("br_sud", EtatSignal.JAUNE),
    )

    # JAUNE -> TOUT_ROUGE à t = 118
    e2 = machine.avancer(e1, maintenant_s=118, duree_vert_suivante_s=999)
    assert e2 == EtatCarrefour("int_1", "ph_nord_sud", EtatSignal.TOUT_ROUGE, 118, 120)
    assert all(s.etat == EtatSignal.ROUGE for s in machine.signaux(e2))

    # TOUT_ROUGE -> VERT phase 2 (ph_est_ouest) à t = 120
    e3 = machine.avancer(e2, maintenant_s=120, duree_vert_suivante_s=20)
    assert e3 == EtatCarrefour("int_1", "ph_est_ouest", EtatSignal.VERT, 120, 140)
    assert machine.signaux(e3) == (
        SignalBranche("br_est", EtatSignal.VERT),
        SignalBranche("br_nord", EtatSignal.ROUGE),
        SignalBranche("br_ouest", EtatSignal.VERT),
        SignalBranche("br_sud", EtatSignal.ROUGE),
    )

    # Fin phase 2 -> retour à phase 1 (ph_nord_sud) à t = 145
    e4 = machine.avancer(e3, maintenant_s=140, duree_vert_suivante_s=10)
    assert e4 == EtatCarrefour("int_1", "ph_est_ouest", EtatSignal.JAUNE, 140, 143)
    e5 = machine.avancer(e4, maintenant_s=143, duree_vert_suivante_s=10)
    assert e5 == EtatCarrefour("int_1", "ph_est_ouest", EtatSignal.TOUT_ROUGE, 143, 145)
    e6 = machine.avancer(e5, maintenant_s=145, duree_vert_suivante_s=12)
    assert e6 == EtatCarrefour("int_1", "ph_nord_sud", EtatSignal.VERT, 145, 157)


def test_sequence_complete_4_phases_et_retour_boucle() -> None:
    phases, conflits = _creer_config_4_phases()
    params = ParametresSecurite(vert_min_s=5, vert_max_s=30, jaune_s=3, tout_rouge_s=1)
    machine = MachineEtats("int_1", phases, conflits, params)

    etat = machine.etat_initial(maintenant_s=0, duree_vert_s=10)
    phases_vert: list[str] = [etat.id_phase_courante]
    attendus = [
        ("ph_1", EtatSignal.JAUNE, 10, 13),
        ("ph_1", EtatSignal.TOUT_ROUGE, 13, 14),
        ("ph_2", EtatSignal.VERT, 14, 24),
        ("ph_2", EtatSignal.JAUNE, 24, 27),
        ("ph_2", EtatSignal.TOUT_ROUGE, 27, 28),
        ("ph_3", EtatSignal.VERT, 28, 38),
        ("ph_3", EtatSignal.JAUNE, 38, 41),
        ("ph_3", EtatSignal.TOUT_ROUGE, 41, 42),
        ("ph_4", EtatSignal.VERT, 42, 52),
        ("ph_4", EtatSignal.JAUNE, 52, 55),
        ("ph_4", EtatSignal.TOUT_ROUGE, 55, 56),
        ("ph_1", EtatSignal.VERT, 56, 66),
    ]

    for phase_id, etape, debut, fin in attendus:
        etat = machine.avancer(etat, maintenant_s=etat.fin_etape_s, duree_vert_suivante_s=10)
        assert etat == EtatCarrefour("int_1", phase_id, etape, debut, fin)
        if etape == EtatSignal.VERT:
            phases_vert.append(phase_id)

    assert phases_vert == ["ph_1", "ph_2", "ph_3", "ph_4", "ph_1"]


def test_tout_rouge_zero_passage_direct_sans_etape_tout_rouge() -> None:
    phases, conflits = _creer_config_2_phases()
    params = ParametresSecurite(vert_min_s=10, vert_max_s=60, jaune_s=3, tout_rouge_s=0)
    machine = MachineEtats("int_1", phases, conflits, params)

    e0 = machine.etat_initial(maintenant_s=0, duree_vert_s=10)
    e1 = machine.avancer(e0, maintenant_s=10, duree_vert_suivante_s=15)
    assert e1 == EtatCarrefour("int_1", "ph_nord_sud", EtatSignal.JAUNE, 10, 13)

    # À fin_etape_s=13, passage direct au VERT de la phase suivante à l'instant exact 13
    e2 = machine.avancer(e1, maintenant_s=13, duree_vert_suivante_s=15)
    assert e2 == EtatCarrefour("int_1", "ph_est_ouest", EtatSignal.VERT, 13, 28)


def test_maintenant_avant_fin_etape_retourne_meme_etat() -> None:
    phases, conflits = _creer_config_2_phases()
    params = ParametresSecurite(vert_min_s=10, vert_max_s=60, jaune_s=3, tout_rouge_s=2)
    machine = MachineEtats("int_1", phases, conflits, params)

    e0 = machine.etat_initial(maintenant_s=10, duree_vert_s=15)
    for t in (10, 11, 24):
        assert machine.avancer(e0, maintenant_s=t, duree_vert_suivante_s=999) == e0


def test_appel_en_retard_de_100s_retourne_une_seule_transition_calee_sur_fin_etape() -> None:
    phases, conflits = _creer_config_2_phases()
    params = ParametresSecurite(vert_min_s=10, vert_max_s=60, jaune_s=3, tout_rouge_s=2)
    machine = MachineEtats("int_1", phases, conflits, params)

    e0 = machine.etat_initial(maintenant_s=0, duree_vert_s=10)
    e1 = machine.avancer(e0, maintenant_s=110, duree_vert_suivante_s=10)
    assert e1 == EtatCarrefour("int_1", "ph_nord_sud", EtatSignal.JAUNE, 10, 13)

    e2 = machine.avancer(e1, maintenant_s=110, duree_vert_suivante_s=10)
    assert e2 == EtatCarrefour("int_1", "ph_nord_sud", EtatSignal.TOUT_ROUGE, 13, 15)

    e3 = machine.avancer(e2, maintenant_s=110, duree_vert_suivante_s=12)
    assert e3 == EtatCarrefour("int_1", "ph_est_ouest", EtatSignal.VERT, 15, 27)


def test_durees_vert_hors_plage_et_bool_refuses() -> None:
    phases, conflits = _creer_config_2_phases()
    params = ParametresSecurite(vert_min_s=10, vert_max_s=60, jaune_s=3, tout_rouge_s=0)
    machine = MachineEtats("int_1", phases, conflits, params)

    for mauvais in (9, 61, True, False, 12.5):
        with pytest.raises(ErreurConfigurationRegulation):
            machine.etat_initial(maintenant_s=0, duree_vert_s=mauvais)  # type: ignore[arg-type]

    e0 = machine.etat_initial(maintenant_s=0, duree_vert_s=10)
    e1 = machine.avancer(e0, maintenant_s=10, duree_vert_suivante_s=10)
    assert e1.etape == EtatSignal.JAUNE

    # Hors plage refusé uniquement au démarrage du nouveau VERT
    for mauvais in (9, 61, True):
        with pytest.raises(ErreurConfigurationRegulation):
            machine.avancer(e1, maintenant_s=13, duree_vert_suivante_s=mauvais)  # type: ignore[arg-type]


def test_maintenant_dans_le_passe_et_phase_inconnue_refuses() -> None:
    phases, conflits = _creer_config_2_phases()
    params = ParametresSecurite(vert_min_s=10, vert_max_s=60, jaune_s=3, tout_rouge_s=2)
    machine = MachineEtats("int_1", phases, conflits, params)

    e0 = machine.etat_initial(maintenant_s=50, duree_vert_s=10)
    with pytest.raises(ErreurTransitionRegulation):
        machine.avancer(e0, maintenant_s=49, duree_vert_suivante_s=10)

    etat_phase_inconnue = EtatCarrefour(
        id_intersection="int_1",
        id_phase_courante="ph_inexistante",
        etape=EtatSignal.VERT,
        debut_etape_s=0,
        fin_etape_s=10,
    )
    with pytest.raises(ErreurTransitionRegulation):
        machine.avancer(etat_phase_inconnue, maintenant_s=10, duree_vert_suivante_s=10)

    with pytest.raises(ErreurTransitionRegulation):
        machine.signaux(etat_phase_inconnue)


def test_construction_refuse_configurations_invalides() -> None:
    phases, conflits = _creer_config_2_phases()
    params = ParametresSecurite(vert_min_s=10, vert_max_s=60, jaune_s=3, tout_rouge_s=2)

    # Phases vides
    with pytest.raises(ErreurConfigurationRegulation):
        MachineEtats("int_1", (), conflits, params)

    # Ordres dupliqués
    phases_ordres_dupliques = (
        Phase("p1", "int_1", "P1", 1, ("br_nord",)),
        Phase("p2", "int_1", "P2", 1, ("br_est",)),
    )
    with pytest.raises(ErreurConfigurationRegulation):
        MachineEtats("int_1", phases_ordres_dupliques, conflits, params)

    # Phase contenant deux branches en conflit (défense en profondeur)
    phases_en_conflit = (
        Phase("p1", "int_1", "P1", 1, ("br_nord", "br_est")),
        Phase("p2", "int_1", "P2", 2, ("br_sud", "br_ouest")),
    )
    with pytest.raises(ErreurConfigurationRegulation):
        MachineEtats("int_1", phases_en_conflit, conflits, params)

    # ids_branches de mauvais type (str au lieu d'une séquence de str, ou contient un int)
    phase_str = (
        Phase("p1", "int_1", "P1", 1, "br_nord"),  # type: ignore[arg-type]
    )
    with pytest.raises(ErreurConfigurationRegulation):
        MachineEtats("int_1", phase_str, (), params)

    phase_int = (
        Phase("p1", "int_1", "P1", 1, (123,)),  # type: ignore[arg-type]
    )
    with pytest.raises(ErreurConfigurationRegulation):
        MachineEtats("int_1", phase_int, (), params)
