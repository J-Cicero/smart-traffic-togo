"""Tests basés sur les propriétés (Hypothesis) pour le module observation."""

from __future__ import annotations

from hypothesis import given, settings, strategies as st

from app.observation.controle_mesures import ControleMesures
from app.observation.entities import (
    PARAMETRES_CLASSES_PROVISOIRES,
    ClasseVehicule,
    ComptageClasse,
    MesureVoie,
    ResumeMesures,
)
from app.observation.indicateurs import CalculIndicateursFile

_CLASSES = tuple(ClasseVehicule)
_CALCUL = CalculIndicateursFile(PARAMETRES_CLASSES_PROVISOIRES)


@st.composite
def _strategie_comptages(draw: st.DrawFn) -> tuple[ComptageClasse, ...]:
    ordre = draw(st.permutations(_CLASSES))
    return tuple(
        ComptageClasse(
            classe=classe,
            nombre_en_file=draw(st.integers(min_value=0, max_value=50)),
            nombre_arrives=draw(st.integers(min_value=0, max_value=50)),
        )
        for classe in ordre
    )


@settings(max_examples=200, deadline=None)
@given(a=_strategie_comptages(), b=_strategie_comptages())
def test_p1_additivite_file_ponderee(
    a: tuple[ComptageClasse, ...],
    b: tuple[ComptageClasse, ...],
) -> None:
    map_a = {c.classe: c for c in a}
    map_b = {c.classe: c for c in b}
    somme = tuple(
        ComptageClasse(
            classe=c,
            nombre_en_file=map_a[c].nombre_en_file + map_b[c].nombre_en_file,
            nombre_arrives=map_a[c].nombre_arrives + map_b[c].nombre_arrives,
        )
        for c in _CLASSES
    )
    assert _CALCUL.file_ponderee_dixiemes_s(somme) == (
        _CALCUL.file_ponderee_dixiemes_s(a) + _CALCUL.file_ponderee_dixiemes_s(b)
    )


@settings(max_examples=200, deadline=None)
@given(comptages=_strategie_comptages(), data=st.data())
def test_p2_invariance_ordre_comptages(
    comptages: tuple[ComptageClasse, ...],
    data: st.DataObject,
) -> None:
    perm = tuple(data.draw(st.permutations(comptages)))
    assert _CALCUL.file_ponderee_dixiemes_s(perm) == _CALCUL.file_ponderee_dixiemes_s(comptages)
    assert _CALCUL.temps_ecoulement_dixiemes_s(perm) == _CALCUL.temps_ecoulement_dixiemes_s(comptages)


@settings(max_examples=200, deadline=None)
@given(base=_strategie_comptages(), ajout=_strategie_comptages())
def test_p3_monotonie_ajout_vehicules(
    base: tuple[ComptageClasse, ...],
    ajout: tuple[ComptageClasse, ...],
) -> None:
    map_base = {c.classe: c for c in base}
    map_ajout = {c.classe: c for c in ajout}
    augmente = tuple(
        ComptageClasse(
            classe=c,
            nombre_en_file=map_base[c].nombre_en_file + map_ajout[c].nombre_en_file,
            nombre_arrives=map_base[c].nombre_arrives + map_ajout[c].nombre_arrives,
        )
        for c in _CLASSES
    )
    assert _CALCUL.file_ponderee_dixiemes_s(augmente) >= _CALCUL.file_ponderee_dixiemes_s(base)


@settings(max_examples=200, deadline=None)
@given(comptages=_strategie_comptages())
def test_p4_temps_ecoulement_coherence(comptages: tuple[ComptageClasse, ...]) -> None:
    file_p = _CALCUL.file_ponderee_dixiemes_s(comptages)
    ecoulement = _CALCUL.temps_ecoulement_dixiemes_s(comptages)
    aucune_file = all(c.nombre_en_file == 0 for c in comptages)
    if aucune_file:
        assert ecoulement == 0
    else:
        assert ecoulement >= file_p


_COMPTAGES_ZERO = tuple(ComptageClasse(c, 0, 0) for c in _CLASSES)


@st.composite
def _strategie_resume(draw: st.DrawFn) -> tuple[float, int, tuple[str, ...], tuple[MesureVoie, ...]]:
    confiance_min = draw(st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False))
    maintenant_s = draw(st.integers(min_value=0, max_value=500))
    nb_attendues = draw(st.integers(min_value=1, max_value=4))
    voies_attendues = tuple(f"v{i}" for i in range(1, nb_attendues + 1))

    nb_mesures = draw(st.integers(min_value=0, max_value=12))
    mesures: list[MesureVoie] = []
    for idx in range(nb_mesures):
        id_voie = draw(st.sampled_from(("v1", "v2", "v3", "v4", "v_autre")))
        horodatage = draw(st.integers(min_value=0, max_value=600))
        confiance = draw(st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False))
        id_mesure = draw(st.sampled_from(("m0", "m1", "m2", f"m_{idx}")))
        mesures.append(
            MesureVoie(
                id_mesure=id_mesure,
                id_voie=id_voie,
                horodatage_s=horodatage,
                periode_s=5,
                confiance=confiance,
                version_modele="v0.1",
                comptages=_COMPTAGES_ZERO,
            )
        )
    return confiance_min, maintenant_s, voies_attendues, tuple(mesures)


@settings(max_examples=200, deadline=None)
@given(scenario=_strategie_resume(), data=st.data())
def test_p5_p6_resumer_reference_et_ordre(
    scenario: tuple[float, int, tuple[str, ...], tuple[MesureVoie, ...]],
    data: st.DataObject,
) -> None:
    confiance_min, maintenant_s, voies_attendues, mesures = scenario
    controle = ControleMesures(confiance_min)
    resume = controle.resumer(voies_attendues, mesures, maintenant_s)

    # Calcul de référence indépendant
    dernieres: dict[str, MesureVoie] = {}
    for m in mesures:
        if m.id_voie not in voies_attendues:
            continue
        prev = dernieres.get(m.id_voie)
        if prev is None or (m.horodatage_s, m.id_mesure) > (prev.horodatage_s, prev.id_mesure):
            dernieres[m.id_voie] = m

    if len(dernieres) < len(voies_attendues):
        assert resume == ResumeMesures(None, False)
    else:
        ages = [max(0, maintenant_s - dernieres[v].horodatage_s) for v in voies_attendues]
        fiables = [
            (dernieres[v].horodatage_s <= maintenant_s) and (dernieres[v].confiance >= confiance_min)
            for v in voies_attendues
        ]
        assert resume == ResumeMesures(max(ages), all(fiables))

    # P6 : invariance par permutation des mesures
    mesures_permutees = tuple(data.draw(st.permutations(mesures)))
    assert controle.resumer(voies_attendues, mesures_permutees, maintenant_s) == resume
