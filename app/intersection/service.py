"""Service de chargement et de validation de carrefours depuis des fichiers JSON."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from uuid import UUID

from app.intersection.entities import (
    Branche,
    ConflitBranches,
    DirectionVoie,
    Intersection,
    Phase,
    Voie,
)
from app.intersection.exceptions import (
    ConflitDonneesErreur,
    EntiteNonTrouveeErreur,
    ErreurChargementCarrefour,
    ErreurValidationIntersection,
    SuppressionImpossibleErreur,
)
from app.intersection.repository import (
    BrancheRepository,
    IntersectionRepository,
    VoieRepository,
)
from app.intersection.validator import (
    RapportValidationIntersection,
    ValidateurIntersection,
    est_angle_valide,
    est_position_voie_valide,
    normaliser_chaine,
    valider_intersection,
)


@dataclass(frozen=True, slots=True)
class CarrefourCharge:
    """Carrefour validé et chargé en mémoire."""

    intersection: Intersection
    branches: tuple[Branche, ...]
    voies: tuple[Voie, ...]
    phases: tuple[Phase, ...]
    conflits: tuple[ConflitBranches, ...]


def charger_carrefour(chemin: Path) -> CarrefourCharge:
    """
    Lit un carrefour depuis un fichier JSON, instancie les entités,
    exécute le validateur et retourne un CarrefourCharge.

    Lève:
        ErreurChargementCarrefour: si le fichier est introuvable, le JSON invalide,
                                  une clé manquante, un type incorrect ou une direction inconnue.
        ErreurValidationIntersection: si la topologie du carrefour est invalide.
    """
    chemin_path = Path(chemin)
    if not chemin_path.is_file():
        raise ErreurChargementCarrefour(f"Fichier de carrefour introuvable: {chemin_path}")

    try:
        contenu = chemin_path.read_text(encoding="utf-8")
    except OSError as err:
        raise ErreurChargementCarrefour(f"Impossible de lire le fichier {chemin_path}: {err}") from err

    try:
        donnees = json.loads(contenu)
    except json.JSONDecodeError as err:
        raise ErreurChargementCarrefour(f"JSON invalide dans {chemin_path}: {err}") from err

    if not isinstance(donnees, dict):
        raise ErreurChargementCarrefour("Le contenu JSON racine doit être un objet/dictionnaire.")

    for cle_racine in ("intersection", "branches", "voies", "phases", "conflits"):
        if cle_racine not in donnees:
            raise ErreurChargementCarrefour(f"Clé manquante à la racine du JSON: '{cle_racine}'.")

    donnees_inter = donnees["intersection"]
    if not isinstance(donnees_inter, dict):
        raise ErreurChargementCarrefour("La section 'intersection' doit être un dictionnaire.")

    for cle_inter in ("id_intersection", "nom"):
        if cle_inter not in donnees_inter:
            raise ErreurChargementCarrefour(f"Clé manquante dans 'intersection': '{cle_inter}'.")

    id_intersection = donnees_inter["id_intersection"]
    nom_intersection = donnees_inter["nom"]
    description_intersection = donnees_inter.get("description", "")

    if (
        not isinstance(id_intersection, str)
        or not isinstance(nom_intersection, str)
        or not isinstance(description_intersection, str)
    ):
        raise ErreurChargementCarrefour(
            "Les champs 'id_intersection', 'nom' et 'description' de l'intersection doivent être des chaînes."
        )

    intersection = Intersection(
        id_intersection=id_intersection,
        nom=nom_intersection,
        description=description_intersection,
    )

    donnees_branches = donnees["branches"]
    if not isinstance(donnees_branches, list):
        raise ErreurChargementCarrefour("La section 'branches' doit être une liste.")

    branches_list: list[Branche] = []
    for idx_b, b_item in enumerate(donnees_branches):
        if not isinstance(b_item, dict):
            raise ErreurChargementCarrefour(f"branches[{idx_b}] doit être un dictionnaire.")
        for cle_b in ("id_branche", "id_intersection", "nom", "angle_degres"):
            if cle_b not in b_item:
                raise ErreurChargementCarrefour(f"Clé manquante dans branches[{idx_b}]: '{cle_b}'.")

        id_b = b_item["id_branche"]
        id_inter_b = b_item["id_intersection"]
        nom_b = b_item["nom"]
        angle_b = b_item["angle_degres"]

        if not isinstance(id_b, str) or not isinstance(id_inter_b, str) or not isinstance(nom_b, str):
            raise ErreurChargementCarrefour(f"Identifiants et nom dans branches[{idx_b}] doivent être des chaînes.")
        if isinstance(angle_b, bool) or not isinstance(angle_b, (int, float)):
            raise ErreurChargementCarrefour(f"'angle_degres' dans branches[{idx_b}] doit être un nombre.")

        branches_list.append(
            Branche(
                id_branche=id_b,
                id_intersection=id_inter_b,
                nom=nom_b,
                angle_degres=float(angle_b),
            )
        )

    donnees_voies = donnees["voies"]
    if not isinstance(donnees_voies, list):
        raise ErreurChargementCarrefour("La section 'voies' doit être une liste.")

    voies_list: list[Voie] = []
    for idx_v, v_item in enumerate(donnees_voies):
        if not isinstance(v_item, dict):
            raise ErreurChargementCarrefour(f"voies[{idx_v}] doit être un dictionnaire.")
        for cle_v in ("id_voie", "id_branche", "nom", "direction", "position"):
            if cle_v not in v_item:
                raise ErreurChargementCarrefour(f"Clé manquante dans voies[{idx_v}]: '{cle_v}'.")

        id_v = v_item["id_voie"]
        id_branche_v = v_item["id_branche"]
        nom_v = v_item["nom"]
        dir_v = v_item["direction"]
        pos_v = v_item["position"]

        if not isinstance(id_v, str) or not isinstance(id_branche_v, str) or not isinstance(nom_v, str):
            raise ErreurChargementCarrefour(f"Identifiants et nom dans voies[{idx_v}] doivent être des chaînes.")

        if not isinstance(dir_v, str):
            raise ErreurChargementCarrefour(f"'direction' dans voies[{idx_v}] doit être une chaîne.")

        try:
            direction_enum = DirectionVoie(dir_v)
        except ValueError as err:
            raise ErreurChargementCarrefour(
                f"Direction inconnue dans voies[{idx_v}]: '{dir_v}'."
            ) from err

        if isinstance(pos_v, bool) or not isinstance(pos_v, int):
            raise ErreurChargementCarrefour(f"'position' dans voies[{idx_v}] doit être un entier.")

        voies_list.append(
            Voie(
                id_voie=id_v,
                id_branche=id_branche_v,
                nom=nom_v,
                direction=direction_enum,
                position=pos_v,
            )
        )

    donnees_phases = donnees["phases"]
    if not isinstance(donnees_phases, list):
        raise ErreurChargementCarrefour("La section 'phases' doit être une liste.")

    phases_list: list[Phase] = []
    for idx_p, p_item in enumerate(donnees_phases):
        if not isinstance(p_item, dict):
            raise ErreurChargementCarrefour(f"phases[{idx_p}] doit être un dictionnaire.")
        for cle_p in ("id_phase", "id_intersection", "nom", "ordre", "ids_branches"):
            if cle_p not in p_item:
                raise ErreurChargementCarrefour(f"Clé manquante dans phases[{idx_p}]: '{cle_p}'.")

        id_p = p_item["id_phase"]
        id_inter_p = p_item["id_intersection"]
        nom_p = p_item["nom"]
        ordre_p = p_item["ordre"]
        ids_branches_p = p_item["ids_branches"]

        if not isinstance(id_p, str) or not isinstance(id_inter_p, str) or not isinstance(nom_p, str):
            raise ErreurChargementCarrefour(f"Identifiants et nom dans phases[{idx_p}] doivent être des chaînes.")

        if isinstance(ordre_p, bool) or not isinstance(ordre_p, int):
            raise ErreurChargementCarrefour(f"'ordre' dans phases[{idx_p}] doit être un entier.")

        if not isinstance(ids_branches_p, list):
            raise ErreurChargementCarrefour(f"'ids_branches' dans phases[{idx_p}] doit être une liste.")

        for idx_bp, b_id in enumerate(ids_branches_p):
            if not isinstance(b_id, str):
                raise ErreurChargementCarrefour(
                    f"Élément ids_branches[{idx_bp}] dans phases[{idx_p}] doit être une chaîne."
                )

        phases_list.append(
            Phase(
                id_phase=id_p,
                id_intersection=id_inter_p,
                nom=nom_p,
                ordre=ordre_p,
                ids_branches=tuple(ids_branches_p),
            )
        )

    donnees_conflits = donnees["conflits"]
    if not isinstance(donnees_conflits, list):
        raise ErreurChargementCarrefour("La section 'conflits' doit être une liste.")

    conflits_list: list[ConflitBranches] = []
    for idx_c, c_item in enumerate(donnees_conflits):
        if not isinstance(c_item, dict):
            raise ErreurChargementCarrefour(f"conflits[{idx_c}] doit être un dictionnaire.")
        for cle_c in ("id_branche_a", "id_branche_b"):
            if cle_c not in c_item:
                raise ErreurChargementCarrefour(f"Clé manquante dans conflits[{idx_c}]: '{cle_c}'.")

        id_ba = c_item["id_branche_a"]
        id_bb = c_item["id_branche_b"]

        if not isinstance(id_ba, str) or not isinstance(id_bb, str):
            raise ErreurChargementCarrefour(f"Identifiants dans conflits[{idx_c}] doivent être des chaînes.")

        conflits_list.append(
            ConflitBranches(
                id_branche_a=id_ba,
                id_branche_b=id_bb,
            )
        )

    branches_tuple = tuple(branches_list)
    voies_tuple = tuple(voies_list)
    phases_tuple = tuple(phases_list)
    conflits_tuple = tuple(conflits_list)

    rapport = valider_intersection(
        intersection=intersection,
        branches=branches_tuple,
        voies=voies_tuple,
        phases=phases_tuple,
        conflits=conflits_tuple,
    )
    rapport.lever_si_invalide()

    return CarrefourCharge(
        intersection=intersection,
        branches=branches_tuple,
        voies=voies_tuple,
        phases=phases_tuple,
        conflits=conflits_tuple,
    )


class IntersectionService:
    """Service métier pour la gestion CRUD et la validation des intersections, branches et voies."""

    def __init__(
        self,
        repo_intersection: IntersectionRepository,
        repo_branche: BrancheRepository,
        repo_voie: VoieRepository,
    ) -> None:
        self._repo_intersection = repo_intersection
        self._repo_branche = repo_branche
        self._repo_voie = repo_voie

    # -------------------------------------------------------------------------
    # Intersections
    # -------------------------------------------------------------------------

    def creer_intersection(self, nom: str, description: str = "") -> Intersection:
        nom_nettoye = normaliser_chaine(nom)
        if not nom_nettoye:
            raise ErreurValidationIntersection("Le nom de l'intersection ne peut pas être vide.")
        return self._repo_intersection.creer(nom=nom_nettoye, description=description or "")

    def obtenir_intersection(self, tracking_id: UUID) -> Intersection:
        inter = self._repo_intersection.trouver_par_tracking_id(tracking_id)
        if inter is None:
            raise EntiteNonTrouveeErreur(f"Intersection '{tracking_id}' introuvable.")
        return inter

    def lister_intersections(
        self,
        nom: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Intersection]:
        return self._repo_intersection.lister(nom=nom, limit=limit, offset=offset)

    def modifier_intersection(
        self,
        tracking_id: UUID,
        nom: str | None = None,
        description: str | None = None,
    ) -> Intersection:
        self.obtenir_intersection(tracking_id)
        nom_nettoye = None
        if nom is not None:
            nom_nettoye = normaliser_chaine(nom)
            if not nom_nettoye:
                raise ErreurValidationIntersection("Le nom de l'intersection ne peut pas être vide.")
        maj = self._repo_intersection.mettre_a_jour(
            tracking_id=tracking_id,
            nom=nom_nettoye,
            description=description,
        )
        if maj is None:
            raise EntiteNonTrouveeErreur(f"Intersection '{tracking_id}' introuvable.")
        return maj

    def supprimer_intersection(self, tracking_id: UUID) -> None:
        self.obtenir_intersection(tracking_id)
        nb_branches = self._repo_intersection.compter_branches(tracking_id)
        if nb_branches > 0:
            raise SuppressionImpossibleErreur(
                f"Impossible de supprimer l'intersection '{tracking_id}': {nb_branches} branche(s) rattachée(s)."
            )
        self._repo_intersection.supprimer(tracking_id)

    # -------------------------------------------------------------------------
    # Branches
    # -------------------------------------------------------------------------

    def creer_branche(
        self,
        intersection_tracking_id: UUID,
        nom: str,
        angle_degres: float,
    ) -> Branche:
        self.obtenir_intersection(intersection_tracking_id)
        nom_nettoye = normaliser_chaine(nom)
        if not nom_nettoye:
            raise ErreurValidationIntersection("Le nom de la branche ne peut pas être vide.")
        if not est_angle_valide(angle_degres):
            raise ErreurValidationIntersection("L'angle de la branche doit être un nombre fini compris entre 0 et 360 degrés.")
        return self._repo_branche.creer(
            intersection_tracking_id=intersection_tracking_id,
            nom=nom_nettoye,
            angle_degres=float(angle_degres),
        )

    def obtenir_branche(self, tracking_id: UUID) -> Branche:
        branche = self._repo_branche.trouver_par_tracking_id(tracking_id)
        if branche is None:
            raise EntiteNonTrouveeErreur(f"Branche '{tracking_id}' introuvable.")
        return branche

    def lister_branches_par_intersection(
        self,
        intersection_tracking_id: UUID,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Branche]:
        self.obtenir_intersection(intersection_tracking_id)
        return self._repo_branche.lister_par_intersection(
            intersection_tracking_id=intersection_tracking_id,
            limit=limit,
            offset=offset,
        )

    def modifier_branche(
        self,
        tracking_id: UUID,
        nom: str | None = None,
        angle_degres: float | None = None,
    ) -> Branche:
        self.obtenir_branche(tracking_id)
        nom_nettoye = None
        if nom is not None:
            nom_nettoye = normaliser_chaine(nom)
            if not nom_nettoye:
                raise ErreurValidationIntersection("Le nom de la branche ne peut pas être vide.")
        if angle_degres is not None:
            if not est_angle_valide(angle_degres):
                raise ErreurValidationIntersection("L'angle de la branche doit être un nombre fini compris entre 0 et 360 degrés.")
            angle_degres = float(angle_degres)

        maj = self._repo_branche.mettre_a_jour(
            tracking_id=tracking_id,
            nom=nom_nettoye,
            angle_degres=angle_degres,
        )
        if maj is None:
            raise EntiteNonTrouveeErreur(f"Branche '{tracking_id}' introuvable.")
        return maj

    def supprimer_branche(self, tracking_id: UUID) -> None:
        self.obtenir_branche(tracking_id)
        nb_voies = self._repo_branche.compter_voies(tracking_id)
        if nb_voies > 0:
            raise SuppressionImpossibleErreur(
                f"Impossible de supprimer la branche '{tracking_id}': {nb_voies} voie(s) rattachée(s)."
            )
        self._repo_branche.supprimer(tracking_id)

    # -------------------------------------------------------------------------
    # Voies
    # -------------------------------------------------------------------------

    def creer_voie(
        self,
        branche_tracking_id: UUID,
        nom: str,
        direction: DirectionVoie,
        position: int,
    ) -> Voie:
        self.obtenir_branche(branche_tracking_id)
        nom_nettoye = normaliser_chaine(nom)
        if not nom_nettoye:
            raise ErreurValidationIntersection("Le nom de la voie ne peut pas être vide.")
        if not isinstance(direction, DirectionVoie):
            raise ErreurValidationIntersection(f"Direction de voie invalide: {direction}")
        if not est_position_voie_valide(position):
            raise ErreurValidationIntersection("La position de la voie doit être un entier >= 1.")
        return self._repo_voie.creer(
            branche_tracking_id=branche_tracking_id,
            nom=nom_nettoye,
            direction=direction,
            position=position,
        )

    def obtenir_voie(self, tracking_id: UUID) -> Voie:
        voie = self._repo_voie.trouver_par_tracking_id(tracking_id)
        if voie is None:
            raise EntiteNonTrouveeErreur(f"Voie '{tracking_id}' introuvable.")
        return voie

    def lister_voies_par_branche(
        self,
        branche_tracking_id: UUID,
        direction: DirectionVoie | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Voie]:
        self.obtenir_branche(branche_tracking_id)
        return self._repo_voie.lister_par_branche(
            branche_tracking_id=branche_tracking_id,
            direction=direction,
            limit=limit,
            offset=offset,
        )

    def lister_voies_par_intersection(
        self,
        intersection_tracking_id: UUID,
        direction: DirectionVoie | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Voie]:
        self.obtenir_intersection(intersection_tracking_id)
        return self._repo_voie.lister_par_intersection(
            intersection_tracking_id=intersection_tracking_id,
            direction=direction,
            limit=limit,
            offset=offset,
        )

    def modifier_voie(
        self,
        tracking_id: UUID,
        nom: str | None = None,
        direction: DirectionVoie | None = None,
        position: int | None = None,
    ) -> Voie:
        self.obtenir_voie(tracking_id)
        nom_nettoye = None
        if nom is not None:
            nom_nettoye = normaliser_chaine(nom)
            if not nom_nettoye:
                raise ErreurValidationIntersection("Le nom de la voie ne peut pas être vide.")
        if direction is not None and not isinstance(direction, DirectionVoie):
            raise ErreurValidationIntersection(f"Direction de voie invalide: {direction}")
        if position is not None and not est_position_voie_valide(position):
            raise ErreurValidationIntersection("La position de la voie doit être un entier >= 1.")

        maj = self._repo_voie.mettre_a_jour(
            tracking_id=tracking_id,
            nom=nom_nettoye,
            direction=direction,
            position=position,
        )
        if maj is None:
            raise EntiteNonTrouveeErreur(f"Voie '{tracking_id}' introuvable.")
        return maj

    def supprimer_voie(self, tracking_id: UUID) -> None:
        self.obtenir_voie(tracking_id)
        self._repo_voie.supprimer(tracking_id)

    # -------------------------------------------------------------------------
    # Validation
    # -------------------------------------------------------------------------

    def valider_carrefour(
        self,
        intersection_tracking_id: UUID,
    ) -> RapportValidationIntersection:
        inter = self.obtenir_intersection(intersection_tracking_id)
        branches = self._repo_branche.lister_par_intersection(
            intersection_tracking_id=intersection_tracking_id,
            limit=None,
            offset=0,
        )
        voies = self._repo_voie.lister_par_intersection(
            intersection_tracking_id=intersection_tracking_id,
            limit=None,
            offset=0,
        )
        return ValidateurIntersection().valider(
            intersection=inter,
            branches=branches,
            voies=voies,
            phases=None,
            conflits=None,
        )
