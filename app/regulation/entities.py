"""Entités métier du module regulation (dataclasses figées, Python pur)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from app.regulation.exceptions import ErreurConfigurationRegulation


def _valider_entier_strict(valeur: object, nom_champ: str) -> int:
    """Vérifie qu'une valeur est un entier strict (booléen refusé)."""
    if isinstance(valeur, bool) or not isinstance(valeur, int):
        raise ErreurConfigurationRegulation(
            f"Le champ '{nom_champ}' doit être un entier (reçu: {valeur!r})."
        )
    return valeur


def _valider_chaine_non_vide(valeur: object, nom_champ: str) -> str:
    """Vérifie qu'une valeur est une chaîne de caractères non vide après strip."""
    if not isinstance(valeur, str) or not valeur.strip():
        raise ErreurConfigurationRegulation(
            f"Le champ '{nom_champ}' doit être une chaîne non vide."
        )
    return valeur


class EtatSignal(str, Enum):
    """États réglementaires d'un feu de signalisation."""

    VERT = "VERT"
    JAUNE = "JAUNE"
    TOUT_ROUGE = "TOUT_ROUGE"
    ROUGE = "ROUGE"


_ETAPES_CARREFOUR_VALIDES = frozenset(
    {EtatSignal.VERT, EtatSignal.JAUNE, EtatSignal.TOUT_ROUGE}
)


@dataclass(frozen=True, slots=True)
class ParametresSecurite:
    """Paramètres de temporisation et de sécurité d'un carrefour."""

    vert_min_s: int
    vert_max_s: int
    jaune_s: int
    tout_rouge_s: int

    def __post_init__(self) -> None:
        vert_min = _valider_entier_strict(self.vert_min_s, "vert_min_s")
        vert_max = _valider_entier_strict(self.vert_max_s, "vert_max_s")
        jaune = _valider_entier_strict(self.jaune_s, "jaune_s")
        tout_rouge = _valider_entier_strict(self.tout_rouge_s, "tout_rouge_s")

        if vert_min < 1:
            raise ErreurConfigurationRegulation(
                f"vert_min_s doit être >= 1 (reçu: {vert_min})."
            )
        if vert_max < vert_min:
            raise ErreurConfigurationRegulation(
                f"vert_max_s ({vert_max}) doit être >= vert_min_s ({vert_min})."
            )
        if jaune < 1:
            raise ErreurConfigurationRegulation(
                f"jaune_s doit être >= 1 (reçu: {jaune})."
            )
        if tout_rouge < 0:
            raise ErreurConfigurationRegulation(
                f"tout_rouge_s doit être >= 0 (reçu: {tout_rouge})."
            )


@dataclass(frozen=True, slots=True)
class EtatCarrefour:
    """Instantané immuable de l'état courant du cycle des feux d'un carrefour."""

    id_intersection: str
    id_phase_courante: str
    etape: EtatSignal
    debut_etape_s: int
    fin_etape_s: int

    def __post_init__(self) -> None:
        _valider_chaine_non_vide(self.id_intersection, "id_intersection")
        _valider_chaine_non_vide(self.id_phase_courante, "id_phase_courante")

        if not isinstance(self.etape, EtatSignal) or self.etape not in _ETAPES_CARREFOUR_VALIDES:
            raise ErreurConfigurationRegulation(
                f"L'étape d'un EtatCarrefour doit être VERT, JAUNE ou TOUT_ROUGE (reçu: {self.etape!r})."
            )

        debut = _valider_entier_strict(self.debut_etape_s, "debut_etape_s")
        fin = _valider_entier_strict(self.fin_etape_s, "fin_etape_s")
        if fin <= debut:
            raise ErreurConfigurationRegulation(
                f"fin_etape_s ({fin}) doit être strictement supérieur à debut_etape_s ({debut})."
            )


@dataclass(frozen=True, slots=True)
class SignalBranche:
    """État de signalisation exposé pour une branche donnée."""

    id_branche: str
    etat: EtatSignal

    def __post_init__(self) -> None:
        _valider_chaine_non_vide(self.id_branche, "id_branche")
        if not isinstance(self.etat, EtatSignal):
            raise ErreurConfigurationRegulation(
                f"etat doit être une instance de EtatSignal (reçu: {self.etat!r})."
            )


class MotifBornage(str, Enum):
    """Motif expliquant si et pourquoi une durée proposée a été bornée."""

    AUCUN = "AUCUN"
    TROP_COURTE = "TROP_COURTE"
    TROP_LONGUE = "TROP_LONGUE"


@dataclass(frozen=True, slots=True)
class ResultatBornage:
    """Résultat immuable et traçable du bornage d'une durée de vert proposée."""

    duree_appliquee_s: int
    borne: bool
    motif: MotifBornage

    def __post_init__(self) -> None:
        _valider_entier_strict(self.duree_appliquee_s, "duree_appliquee_s")
        if not isinstance(self.borne, bool):
            raise ErreurConfigurationRegulation(
                f"Le champ 'borne' doit être un booléen (reçu: {self.borne!r})."
            )
        if not isinstance(self.motif, MotifBornage):
            raise ErreurConfigurationRegulation(
                f"Le champ 'motif' doit être une instance de MotifBornage (reçu: {self.motif!r})."
            )
        attendu_borne = self.motif != MotifBornage.AUCUN
        if self.borne is not attendu_borne:
            raise ErreurConfigurationRegulation(
                f"Incohérence entre borne={self.borne} et motif={self.motif.value}."
            )


@dataclass(frozen=True, slots=True)
class PlanClassique:
    """Identité d'un plan à temps fixes rattaché à une intersection."""

    id_plan: str
    id_intersection: str
    nom: str

    def __post_init__(self) -> None:
        _valider_chaine_non_vide(self.id_plan, "id_plan")
        _valider_chaine_non_vide(self.id_intersection, "id_intersection")
        _valider_chaine_non_vide(self.nom, "nom")


@dataclass(frozen=True, slots=True)
class DureePlanPhase:
    """Durée de vert fixe attribuée à une phase dans un plan classique."""

    id_plan: str
    id_phase: str
    duree_vert_s: int

    def __post_init__(self) -> None:
        _valider_chaine_non_vide(self.id_plan, "id_plan")
        _valider_chaine_non_vide(self.id_phase, "id_phase")
        duree = _valider_entier_strict(self.duree_vert_s, "duree_vert_s")
        if duree < 1:
            raise ErreurConfigurationRegulation(
                f"duree_vert_s doit être >= 1 (reçu: {duree})."
            )


class ModeFonctionnement(str, Enum):
    """Mode de régulation actif d'un carrefour."""

    ADAPTATIF = "ADAPTATIF"
    CLASSIQUE = "CLASSIQUE"


class RaisonBascule(str, Enum):
    """Raison ayant maintenu ou fait basculer le carrefour en mode CLASSIQUE."""

    DEMANDE_OPERATEUR = "DEMANDE_OPERATEUR"
    PANNE_CALCUL = "PANNE_CALCUL"
    MESURE_ABSENTE = "MESURE_ABSENTE"
    MESURE_INVALIDE = "MESURE_INVALIDE"
    MESURE_PERIMEE = "MESURE_PERIMEE"


@dataclass(frozen=True, slots=True)
class SanteEntrees:
    """Résumé de l'état des mesures et du module de calcul fourni à regulation."""

    age_mesure_s: int | None
    mesure_valide: bool
    calcul_operationnel: bool

    def __post_init__(self) -> None:
        if self.age_mesure_s is not None:
            age = _valider_entier_strict(self.age_mesure_s, "age_mesure_s")
            if age < 0:
                raise ErreurConfigurationRegulation(
                    f"age_mesure_s doit être >= 0 ou None (reçu: {age})."
                )
        if not isinstance(self.mesure_valide, bool):
            raise ErreurConfigurationRegulation(
                f"mesure_valide doit être un booléen (reçu: {self.mesure_valide!r})."
            )
        if not isinstance(self.calcul_operationnel, bool):
            raise ErreurConfigurationRegulation(
                f"calcul_operationnel doit être un booléen (reçu: {self.calcul_operationnel!r})."
            )


@dataclass(frozen=True, slots=True)
class ParametresModes:
    """Seuils de surveillance et de retour au mode ADAPTATIF."""

    age_max_mesure_s: int
    cycles_valides_requis: int

    def __post_init__(self) -> None:
        age_max = _valider_entier_strict(self.age_max_mesure_s, "age_max_mesure_s")
        if age_max < 1:
            raise ErreurConfigurationRegulation(
                f"age_max_mesure_s doit être >= 1 (reçu: {age_max})."
            )
        cycles = _valider_entier_strict(self.cycles_valides_requis, "cycles_valides_requis")
        if cycles < 1:
            raise ErreurConfigurationRegulation(
                f"cycles_valides_requis doit être >= 1 (reçu: {cycles})."
            )


@dataclass(frozen=True, slots=True)
class EtatModes:
    """Instantané immuable du mode de fonctionnement courant et de sa progression."""

    mode: ModeFonctionnement
    raison: RaisonBascule | None
    cycles_valides: int

    def __post_init__(self) -> None:
        if not isinstance(self.mode, ModeFonctionnement):
            raise ErreurConfigurationRegulation(
                f"mode doit être une instance de ModeFonctionnement (reçu: {self.mode!r})."
            )
        if self.raison is not None and not isinstance(self.raison, RaisonBascule):
            raise ErreurConfigurationRegulation(
                f"raison doit être une instance de RaisonBascule ou None (reçu: {self.raison!r})."
            )
        cycles = _valider_entier_strict(self.cycles_valides, "cycles_valides")
        if cycles < 0:
            raise ErreurConfigurationRegulation(
                f"cycles_valides doit être >= 0 (reçu: {cycles})."
            )
        if self.mode == ModeFonctionnement.ADAPTATIF:
            if self.raison is not None or cycles != 0:
                raise ErreurConfigurationRegulation(
                    "En mode ADAPTATIF, raison doit valoir None et cycles_valides doit valoir 0."
                )


class SourceDuree(str, Enum):
    """Origine de la durée de vert appliquée lors d'une décision de régulation."""

    PLAN_CLASSIQUE = "PLAN_CLASSIQUE"
    PROPOSITION = "PROPOSITION"


@dataclass(frozen=True, slots=True)
class DecisionRegulation:
    """Journal immuable d'une décision de durée prise au démarrage d'un VERT."""

    id_intersection: str
    id_phase: str
    instant_s: int
    mode: ModeFonctionnement
    source: SourceDuree
    duree_appliquee_s: int
    motif_bornage: MotifBornage
    raison_classique: RaisonBascule | None

    def __post_init__(self) -> None:
        _valider_chaine_non_vide(self.id_intersection, "id_intersection")
        _valider_chaine_non_vide(self.id_phase, "id_phase")
        instant = _valider_entier_strict(self.instant_s, "instant_s")
        if instant < 0:
            raise ErreurConfigurationRegulation(
                f"instant_s doit être >= 0 (reçu: {instant})."
            )
        if not isinstance(self.mode, ModeFonctionnement):
            raise ErreurConfigurationRegulation(
                f"mode doit être une instance de ModeFonctionnement (reçu: {self.mode!r})."
            )
        if not isinstance(self.source, SourceDuree):
            raise ErreurConfigurationRegulation(
                f"source doit être une instance de SourceDuree (reçu: {self.source!r})."
            )
        duree = _valider_entier_strict(self.duree_appliquee_s, "duree_appliquee_s")
        if duree < 1:
            raise ErreurConfigurationRegulation(
                f"duree_appliquee_s doit être >= 1 (reçu: {duree})."
            )
        if not isinstance(self.motif_bornage, MotifBornage):
            raise ErreurConfigurationRegulation(
                f"motif_bornage doit être une instance de MotifBornage (reçu: {self.motif_bornage!r})."
            )
        if self.raison_classique is not None and not isinstance(self.raison_classique, RaisonBascule):
            raise ErreurConfigurationRegulation(
                f"raison_classique doit être une instance de RaisonBascule ou None (reçu: {self.raison_classique!r})."
            )
        if self.mode == ModeFonctionnement.ADAPTATIF:
            if self.source != SourceDuree.PROPOSITION or self.raison_classique is not None:
                raise ErreurConfigurationRegulation(
                    "En mode ADAPTATIF, source doit valoir PROPOSITION et raison_classique doit valoir None."
                )
        else:
            if self.source != SourceDuree.PLAN_CLASSIQUE or self.motif_bornage != MotifBornage.AUCUN:
                raise ErreurConfigurationRegulation(
                    "En mode CLASSIQUE, source doit valoir PLAN_CLASSIQUE et motif_bornage doit valoir AUCUN."
                )


@dataclass(frozen=True, slots=True)
class EtatControleur:
    """État composite immuable du contrôleur de carrefour."""

    etat_carrefour: EtatCarrefour
    etat_modes: EtatModes

    def __post_init__(self) -> None:
        if not isinstance(self.etat_carrefour, EtatCarrefour):
            raise ErreurConfigurationRegulation(
                "etat_carrefour doit être une instance de EtatCarrefour."
            )
        if not isinstance(self.etat_modes, EtatModes):
            raise ErreurConfigurationRegulation(
                "etat_modes doit être une instance de EtatModes."
            )
