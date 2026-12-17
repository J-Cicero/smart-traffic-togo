"""Évaluation et agrégation de la fraîcheur et fiabilité des mesures par voie."""

from __future__ import annotations

import math

from app.observation.entities import (
    EvaluationMesure,
    MesureVoie,
    ResumeMesures,
)
from app.observation.exceptions import ErreurConfigurationObservation


def _valider_entier_non_negatif(valeur: object, nom_champ: str) -> int:
    if isinstance(valeur, bool) or not isinstance(valeur, int) or valeur < 0:
        raise ErreurConfigurationObservation(
            f"{nom_champ} doit être un entier >= 0 (reçu: {valeur!r})."
        )
    return valeur


class ControleMesures:
    """Évalue la validité temporelle et de confiance des mesures d'un carrefour."""

    def __init__(self, confiance_min: float) -> None:
        if (
            isinstance(confiance_min, bool)
            or not isinstance(confiance_min, (int, float))
            or not math.isfinite(float(confiance_min))
            or not (0.0 <= float(confiance_min) <= 1.0)
        ):
            raise ErreurConfigurationObservation(
                f"confiance_min doit être un nombre fini dans [0, 1] (reçu: {confiance_min!r})."
            )
        self._confiance_min = float(confiance_min)

    @property
    def confiance_min(self) -> float:
        """Retourne le seuil minimal inclusif de confiance."""
        return self._confiance_min

    def evaluer(self, mesure: MesureVoie, maintenant_s: int) -> EvaluationMesure:
        """Évalue une mesure unique à l'instant `maintenant_s`."""
        if not isinstance(mesure, MesureVoie):
            raise ErreurConfigurationObservation(
                "mesure doit être une instance de MesureVoie."
            )
        maintenant = _valider_entier_non_negatif(maintenant_s, "maintenant_s")

        age_s = max(0, maintenant - mesure.horodatage_s)
        fiable = (mesure.horodatage_s <= maintenant) and (
            mesure.confiance >= self._confiance_min
        )
        return EvaluationMesure(age_s=age_s, fiable=fiable)

    def resumer(
        self,
        ids_voies_attendues: tuple[str, ...],
        mesures: tuple[MesureVoie, ...],
        maintenant_s: int,
    ) -> ResumeMesures:
        """
        Agrège les dernières mesures de chaque voie attendue à l'instant `maintenant_s`.

        Si au moins une voie attendue n'a aucune mesure, retourne `ResumeMesures(None, False)`.
        """
        if not isinstance(ids_voies_attendues, tuple) or len(ids_voies_attendues) == 0:
            raise ErreurConfigurationObservation(
                "ids_voies_attendues doit être un tuple non vide de chaînes non vides."
            )
        voies_attendues: list[str] = []
        voies_vues: set[str] = set()
        for idx, id_voie in enumerate(ids_voies_attendues):
            if not isinstance(id_voie, str) or not id_voie.strip():
                raise ErreurConfigurationObservation(
                    f"ids_voies_attendues[{idx}] doit être une chaîne non vide."
                )
            voie_propre = id_voie.strip()
            if voie_propre in voies_vues:
                raise ErreurConfigurationObservation(
                    f"Voie dupliquée dans ids_voies_attendues : '{voie_propre}'."
                )
            voies_vues.add(voie_propre)
            voies_attendues.append(voie_propre)

        if not isinstance(mesures, tuple):
            raise ErreurConfigurationObservation(
                "mesures doit être un tuple d'instances de MesureVoie."
            )
        for idx, mesure in enumerate(mesures):
            if not isinstance(mesure, MesureVoie):
                raise ErreurConfigurationObservation(
                    f"mesures[{idx}] doit être une instance de MesureVoie."
                )

        maintenant = _valider_entier_non_negatif(maintenant_s, "maintenant_s")

        dernieres_par_voie: dict[str, MesureVoie] = {}
        for mesure in mesures:
            id_voie = mesure.id_voie.strip()
            if id_voie not in voies_vues:
                continue
            precedente = dernieres_par_voie.get(id_voie)
            if precedente is None or (
                mesure.horodatage_s,
                mesure.id_mesure,
            ) > (precedente.horodatage_s, precedente.id_mesure):
                dernieres_par_voie[id_voie] = mesure

        if len(dernieres_par_voie) != len(voies_attendues):
            return ResumeMesures(age_max_s=None, toutes_fiables=False)

        evaluations = [
            self.evaluer(dernieres_par_voie[id_voie], maintenant)
            for id_voie in voies_attendues
        ]
        return ResumeMesures(
            age_max_s=max(e.age_s for e in evaluations),
            toutes_fiables=all(e.fiable for e in evaluations),
        )
