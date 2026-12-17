"""Entités métier du module observation (dataclasses figées, Python pur)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import math

from app.observation.exceptions import ErreurConfigurationObservation


def _valider_entier_strict(valeur: object, nom_champ: str) -> int:
    """Vérifie qu'une valeur est un entier strict (booléen refusé)."""
    if isinstance(valeur, bool) or not isinstance(valeur, int):
        raise ErreurConfigurationObservation(
            f"Le champ '{nom_champ}' doit être un entier (reçu: {valeur!r})."
        )
    return valeur


def _valider_nombre_fini(valeur: object, nom_champ: str) -> float:
    """Vérifie qu'une valeur est un int ou float fini (bool, NaN et infinis refusés)."""
    if isinstance(valeur, bool) or not isinstance(valeur, (int, float)):
        raise ErreurConfigurationObservation(
            f"Le champ '{nom_champ}' doit être un nombre fini (reçu: {valeur!r})."
        )
    flottant = float(valeur)
    if not math.isfinite(flottant):
        raise ErreurConfigurationObservation(
            f"Le champ '{nom_champ}' doit être un nombre fini (reçu: {valeur!r})."
        )
    return flottant


def _valider_chaine_non_vide(valeur: object, nom_champ: str) -> str:
    """Vérifie qu'une valeur est une chaîne de caractères non vide après strip."""
    if not isinstance(valeur, str) or not valeur.strip():
        raise ErreurConfigurationObservation(
            f"Le champ '{nom_champ}' doit être une chaîne non vide."
        )
    return valeur


class ClasseVehicule(str, Enum):
    """Classes visuelles de véhicules observées à l'approche d'un carrefour."""

    MOTO = "MOTO"
    TRICYCLE = "TRICYCLE"
    VOITURE = "VOITURE"
    MINIBUS = "MINIBUS"
    BUS = "BUS"
    CAMION = "CAMION"


_TOUTES_CLASSES_VEHICULE = frozenset(ClasseVehicule)


@dataclass(frozen=True, slots=True)
class ParametresClasse:
    """Paramètres d'écoulement associés à une classe de véhicule."""

    classe: ClasseVehicule
    temps_passage_dixiemes_s: int
    delai_demarrage_dixiemes_s: int
    calibre: bool

    def __post_init__(self) -> None:
        if not isinstance(self.classe, ClasseVehicule):
            raise ErreurConfigurationObservation(
                f"classe doit être une instance de ClasseVehicule (reçu: {self.classe!r})."
            )
        temps_passage = _valider_entier_strict(
            self.temps_passage_dixiemes_s,
            "temps_passage_dixiemes_s",
        )
        if temps_passage < 1:
            raise ErreurConfigurationObservation(
                f"temps_passage_dixiemes_s doit être >= 1 (reçu: {temps_passage})."
            )
        delai = _valider_entier_strict(
            self.delai_demarrage_dixiemes_s,
            "delai_demarrage_dixiemes_s",
        )
        if delai < 0:
            raise ErreurConfigurationObservation(
                f"delai_demarrage_dixiemes_s doit être >= 0 (reçu: {delai})."
            )
        if not isinstance(self.calibre, bool):
            raise ErreurConfigurationObservation(
                f"calibre doit être un booléen (reçu: {self.calibre!r})."
            )


# VALEURS INVENTÉES, NON MESURÉES : à remplacer par des mesures de terrain.
PARAMETRES_CLASSES_PROVISOIRES: tuple[ParametresClasse, ...] = (
    ParametresClasse(ClasseVehicule.MOTO, 10, 10, False),
    ParametresClasse(ClasseVehicule.TRICYCLE, 18, 20, False),
    ParametresClasse(ClasseVehicule.VOITURE, 20, 20, False),
    ParametresClasse(ClasseVehicule.MINIBUS, 25, 30, False),
    ParametresClasse(ClasseVehicule.BUS, 30, 40, False),
    ParametresClasse(ClasseVehicule.CAMION, 35, 50, False),
)


@dataclass(frozen=True, slots=True)
class ComptageClasse:
    """Comptage de véhicules observés pour une classe sur une voie."""

    classe: ClasseVehicule
    nombre_en_file: int
    nombre_arrives: int

    def __post_init__(self) -> None:
        if not isinstance(self.classe, ClasseVehicule):
            raise ErreurConfigurationObservation(
                f"classe doit être une instance de ClasseVehicule (reçu: {self.classe!r})."
            )
        en_file = _valider_entier_strict(self.nombre_en_file, "nombre_en_file")
        if en_file < 0:
            raise ErreurConfigurationObservation(
                f"nombre_en_file doit être >= 0 (reçu: {en_file})."
            )
        arrives = _valider_entier_strict(self.nombre_arrives, "nombre_arrives")
        if arrives < 0:
            raise ErreurConfigurationObservation(
                f"nombre_arrives doit être >= 0 (reçu: {arrives})."
            )


@dataclass(frozen=True, slots=True)
class MesureVoie:
    """Mesure complète et datée des comptages par classe sur une voie entrante."""

    id_mesure: str
    id_voie: str
    horodatage_s: int
    periode_s: int
    confiance: float
    version_modele: str
    comptages: tuple[ComptageClasse, ...]

    def __post_init__(self) -> None:
        _valider_chaine_non_vide(self.id_mesure, "id_mesure")
        _valider_chaine_non_vide(self.id_voie, "id_voie")
        _valider_chaine_non_vide(self.version_modele, "version_modele")

        horodatage = _valider_entier_strict(self.horodatage_s, "horodatage_s")
        if horodatage < 0:
            raise ErreurConfigurationObservation(
                f"horodatage_s doit être >= 0 (reçu: {horodatage})."
            )
        periode = _valider_entier_strict(self.periode_s, "periode_s")
        if periode < 1:
            raise ErreurConfigurationObservation(
                f"periode_s doit être >= 1 (reçu: {periode})."
            )
        confiance = _valider_nombre_fini(self.confiance, "confiance")
        if not (0.0 <= confiance <= 1.0):
            raise ErreurConfigurationObservation(
                f"confiance doit être comprise dans [0, 1] (reçu: {confiance})."
            )

        if not isinstance(self.comptages, tuple):
            raise ErreurConfigurationObservation(
                "comptages doit être un tuple de ComptageClasse."
            )
        if len(self.comptages) != len(_TOUTES_CLASSES_VEHICULE):
            raise ErreurConfigurationObservation(
                f"comptages doit contenir exactement {len(_TOUTES_CLASSES_VEHICULE)} éléments "
                f"(reçu: {len(self.comptages)})."
            )
        classes_vues: set[ClasseVehicule] = set()
        for idx, comptage in enumerate(self.comptages):
            if not isinstance(comptage, ComptageClasse):
                raise ErreurConfigurationObservation(
                    f"comptages[{idx}] doit être une instance de ComptageClasse."
                )
            if comptage.classe in classes_vues:
                raise ErreurConfigurationObservation(
                    f"Classe dupliquée dans comptages : {comptage.classe.value}."
                )
            classes_vues.add(comptage.classe)


@dataclass(frozen=True, slots=True)
class EvaluationMesure:
    """Résultat d'évaluation de fraîcheur et fiabilité d'une mesure."""

    age_s: int
    fiable: bool

    def __post_init__(self) -> None:
        age = _valider_entier_strict(self.age_s, "age_s")
        if age < 0:
            raise ErreurConfigurationObservation(
                f"age_s doit être >= 0 (reçu: {age})."
            )
        if not isinstance(self.fiable, bool):
            raise ErreurConfigurationObservation(
                f"fiable doit être un booléen (reçu: {self.fiable!r})."
            )


@dataclass(frozen=True, slots=True)
class ResumeMesures:
    """Résumé agrégé de la santé des mesures sur l'ensemble des voies attendues."""

    age_max_s: int | None
    toutes_fiables: bool

    def __post_init__(self) -> None:
        if self.age_max_s is not None:
            age_max = _valider_entier_strict(self.age_max_s, "age_max_s")
            if age_max < 0:
                raise ErreurConfigurationObservation(
                    f"age_max_s doit être >= 0 ou None (reçu: {age_max})."
                )
        if not isinstance(self.toutes_fiables, bool):
            raise ErreurConfigurationObservation(
                f"toutes_fiables doit être un booléen (reçu: {self.toutes_fiables!r})."
            )
