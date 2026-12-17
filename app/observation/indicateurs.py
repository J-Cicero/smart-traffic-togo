"""Calcul des indicateurs de file d'attente à partir des comptages par classe."""

from __future__ import annotations

from app.observation.entities import (
    ClasseVehicule,
    ComptageClasse,
    ParametresClasse,
)
from app.observation.exceptions import ErreurConfigurationObservation

_NOMBRE_CLASSES = len(ClasseVehicule)


def _valider_comptages_complets(comptages: tuple[ComptageClasse, ...]) -> tuple[ComptageClasse, ...]:
    if not isinstance(comptages, tuple):
        raise ErreurConfigurationObservation(
            "comptages doit être un tuple de 6 instances de ComptageClasse."
        )
    if len(comptages) != _NOMBRE_CLASSES:
        raise ErreurConfigurationObservation(
            f"comptages doit contenir exactement {_NOMBRE_CLASSES} éléments (reçu: {len(comptages)})."
        )
    classes_vues: set[ClasseVehicule] = set()
    for idx, comptage in enumerate(comptages):
        if not isinstance(comptage, ComptageClasse):
            raise ErreurConfigurationObservation(
                f"comptages[{idx}] doit être une instance de ComptageClasse."
            )
        if comptage.classe in classes_vues:
            raise ErreurConfigurationObservation(
                f"Classe dupliquée dans comptages : {comptage.classe.value}."
            )
        classes_vues.add(comptage.classe)
    return comptages


class CalculIndicateursFile:
    """Calcule la file pondérée et le temps d'écoulement estimé en dixièmes de seconde."""

    def __init__(self, parametres: tuple[ParametresClasse, ...]) -> None:
        if not isinstance(parametres, tuple):
            raise ErreurConfigurationObservation(
                "parametres doit être un tuple de ParametresClasse."
            )
        par_classe: dict[ClasseVehicule, ParametresClasse] = {}
        for idx, param in enumerate(parametres):
            if not isinstance(param, ParametresClasse):
                raise ErreurConfigurationObservation(
                    f"parametres[{idx}] doit être une instance de ParametresClasse."
                )
            if param.classe in par_classe:
                raise ErreurConfigurationObservation(
                    f"Classe dupliquée dans parametres : {param.classe.value}."
                )
            par_classe[param.classe] = param

        if len(par_classe) != _NOMBRE_CLASSES:
            manquantes = sorted(
                c.value for c in ClasseVehicule if c not in par_classe
            )
            raise ErreurConfigurationObservation(
                f"Classes manquantes dans parametres : {', '.join(manquantes)}."
            )

        self._par_classe = par_classe

    def file_ponderee_dixiemes_s(self, comptages: tuple[ComptageClasse, ...]) -> int:
        """Retourne la somme des véhicules en file pondérée par le temps de passage."""
        comptages_valides = _valider_comptages_complets(comptages)
        return sum(
            comptage.nombre_en_file * self._par_classe[comptage.classe].temps_passage_dixiemes_s
            for comptage in comptages_valides
        )

    def temps_ecoulement_dixiemes_s(self, comptages: tuple[ComptageClasse, ...]) -> int:
        """
        Retourne 0 si aucune file n'est présente, sinon le plus grand délai de démarrage
        parmi les classes ayant au moins un véhicule en file plus la file pondérée.
        """
        comptages_valides = _valider_comptages_complets(comptages)
        delais_presents = [
            self._par_classe[comptage.classe].delai_demarrage_dixiemes_s
            for comptage in comptages_valides
            if comptage.nombre_en_file > 0
        ]
        if not delais_presents:
            return 0
        return max(delais_presents) + self.file_ponderee_dixiemes_s(comptages_valides)
