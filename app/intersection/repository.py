"""
Dépôts de persistance pour les entités du module Intersection.

Règles architecturales strictes :
- Reçoit une session SQLAlchemy.
- Reçoit et retourne des entités du domaine (entities.py) avec des identifiants str valant str(tracking_id).
- La conversion tracking_id vers id entier se fait ici et nulle part ailleurs. L'id entier n'en sort jamais.
- Le tracking_id est généré à la création (uuid4) ; un client ne peut pas le fournir.
- Les erreurs d'intégrité de la base sont interceptées et converties en exceptions métier (jamais d'erreur SQL brute).
- Ne doit pas importer FastAPI.
"""

from __future__ import annotations

from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.intersection.entities import (
    Branche,
    DirectionVoie,
    Intersection,
    Voie,
)
from app.intersection.exceptions import (
    ConflitDonneesErreur,
    EntiteNonTrouveeErreur,
)
from app.intersection.models import (
    BrancheModel,
    IntersectionModel,
    VoieModel,
)


class IntersectionRepository:
    """Accès aux données persistées pour l'entité Intersection."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def creer(self, nom: str, description: str = "") -> Intersection:
        """Enregistre une nouvelle intersection."""
        modele = IntersectionModel(
            tracking_id=uuid4(),
            nom=nom,
            description=description,
        )
        self._session.add(modele)
        try:
            self._session.flush()
        except IntegrityError as err:
            raise ConflitDonneesErreur(f"Erreur d'intégrité lors de la création de l'intersection: {err}") from err
        return Intersection(
            id_intersection=str(modele.tracking_id),
            nom=modele.nom,
            description=modele.description,
        )

    def trouver_par_tracking_id(self, tracking_id: UUID) -> Intersection | None:
        """Recherche une intersection par son tracking_id UUID."""
        stmt = select(IntersectionModel).where(IntersectionModel.tracking_id == tracking_id)
        modele = self._session.execute(stmt).scalar_one_or_none()
        if not modele:
            return None
        return Intersection(
            id_intersection=str(modele.tracking_id),
            nom=modele.nom,
            description=modele.description,
        )

    def lister(
        self,
        nom: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Intersection]:
        """Retourne les intersections avec filtrage optionnel par nom et pagination stable."""
        stmt = select(IntersectionModel)
        if nom is not None and nom.strip():
            motif = f"%{nom.strip().lower()}%"
            stmt = stmt.where(func.lower(IntersectionModel.nom).like(motif))
        stmt = stmt.order_by(IntersectionModel.nom.asc(), IntersectionModel.id.asc()).limit(limit).offset(offset)
        modeles = self._session.execute(stmt).scalars().all()
        return [
            Intersection(
                id_intersection=str(m.tracking_id),
                nom=m.nom,
                description=m.description,
            )
            for m in modeles
        ]

    def mettre_a_jour(
        self,
        tracking_id: UUID,
        nom: str | None = None,
        description: str | None = None,
    ) -> Intersection | None:
        """Met à jour les attributs d'une intersection."""
        stmt = select(IntersectionModel).where(IntersectionModel.tracking_id == tracking_id)
        modele = self._session.execute(stmt).scalar_one_or_none()
        if not modele:
            return None
        if nom is not None:
            modele.nom = nom
        if description is not None:
            modele.description = description
        try:
            self._session.flush()
        except IntegrityError as err:
            raise ConflitDonneesErreur(f"Erreur d'intégrité lors de la mise à jour: {err}") from err
        return Intersection(
            id_intersection=str(modele.tracking_id),
            nom=modele.nom,
            description=modele.description,
        )

    def supprimer(self, tracking_id: UUID) -> bool:
        """Supprime une intersection par son tracking_id."""
        stmt = select(IntersectionModel).where(IntersectionModel.tracking_id == tracking_id)
        modele = self._session.execute(stmt).scalar_one_or_none()
        if not modele:
            return False
        self._session.delete(modele)
        try:
            self._session.flush()
        except IntegrityError as err:
            raise ConflitDonneesErreur(f"Impossible de supprimer l'intersection: contrainte d'intégrité violée ({err})") from err
        return True

    def compter_branches(self, tracking_id: UUID) -> int:
        """Compte le nombre de branches rattachées à une intersection."""
        inter_id = self._obtenir_id_interne(tracking_id)
        if inter_id is None:
            return 0
        stmt = select(func.count(BrancheModel.id)).where(BrancheModel.intersection_id == inter_id)
        return self._session.execute(stmt).scalar() or 0

    def _obtenir_id_interne(self, tracking_id: UUID) -> int | None:
        """Résout l'id technique interne à partir du tracking_id."""
        stmt = select(IntersectionModel.id).where(IntersectionModel.tracking_id == tracking_id)
        return self._session.execute(stmt).scalar_one_or_none()


class BrancheRepository:
    """Accès aux données persistées pour l'entité Branche."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def creer(
        self,
        intersection_tracking_id: UUID,
        nom: str,
        angle_degres: float,
    ) -> Branche:
        """Enregistre une nouvelle branche rattachée à une intersection."""
        stmt_inter = select(IntersectionModel.id).where(IntersectionModel.tracking_id == intersection_tracking_id)
        inter_id = self._session.execute(stmt_inter).scalar_one_or_none()
        if inter_id is None:
            raise EntiteNonTrouveeErreur(f"Intersection parente '{intersection_tracking_id}' introuvable.")

        modele = BrancheModel(
            tracking_id=uuid4(),
            intersection_id=inter_id,
            nom=nom,
            angle_degres=angle_degres,
        )
        self._session.add(modele)
        try:
            self._session.flush()
        except IntegrityError as err:
            raise ConflitDonneesErreur(f"Erreur d'intégrité lors de la création de la branche: {err}") from err
        return Branche(
            id_branche=str(modele.tracking_id),
            id_intersection=str(intersection_tracking_id),
            nom=modele.nom,
            angle_degres=modele.angle_degres,
        )

    def trouver_par_tracking_id(self, tracking_id: UUID) -> Branche | None:
        """Recherche une branche par son tracking_id UUID."""
        stmt = (
            select(BrancheModel, IntersectionModel.tracking_id.label("inter_tid"))
            .join(IntersectionModel, BrancheModel.intersection_id == IntersectionModel.id)
            .where(BrancheModel.tracking_id == tracking_id)
        )
        ligne = self._session.execute(stmt).first()
        if not ligne:
            return None
        branche_m, inter_tid = ligne
        return Branche(
            id_branche=str(branche_m.tracking_id),
            id_intersection=str(inter_tid),
            nom=branche_m.nom,
            angle_degres=branche_m.angle_degres,
        )

    def lister_par_intersection(
        self,
        intersection_tracking_id: UUID,
        limit: int | None = 50,
        offset: int = 0,
    ) -> list[Branche]:
        """Retourne toutes les branches rattachées à une intersection."""
        stmt_inter = select(IntersectionModel.id).where(IntersectionModel.tracking_id == intersection_tracking_id)
        inter_id = self._session.execute(stmt_inter).scalar_one_or_none()
        if inter_id is None:
            raise EntiteNonTrouveeErreur(f"Intersection '{intersection_tracking_id}' introuvable.")

        stmt = (
            select(BrancheModel)
            .where(BrancheModel.intersection_id == inter_id)
            .order_by(BrancheModel.nom.asc(), BrancheModel.id.asc())
            .offset(offset)
        )
        if limit is not None:
            stmt = stmt.limit(limit)
        modeles = self._session.execute(stmt).scalars().all()
        return [
            Branche(
                id_branche=str(m.tracking_id),
                id_intersection=str(intersection_tracking_id),
                nom=m.nom,
                angle_degres=m.angle_degres,
            )
            for m in modeles
        ]

    def mettre_a_jour(
        self,
        tracking_id: UUID,
        nom: str | None = None,
        angle_degres: float | None = None,
    ) -> Branche | None:
        """Met à jour les attributs d'une branche (le parent ne change jamais)."""
        stmt = (
            select(BrancheModel, IntersectionModel.tracking_id.label("inter_tid"))
            .join(IntersectionModel, BrancheModel.intersection_id == IntersectionModel.id)
            .where(BrancheModel.tracking_id == tracking_id)
        )
        ligne = self._session.execute(stmt).first()
        if not ligne:
            return None
        branche_m, inter_tid = ligne
        if nom is not None:
            branche_m.nom = nom
        if angle_degres is not None:
            branche_m.angle_degres = angle_degres
        try:
            self._session.flush()
        except IntegrityError as err:
            raise ConflitDonneesErreur(f"Erreur d'intégrité lors de la mise à jour: {err}") from err
        return Branche(
            id_branche=str(branche_m.tracking_id),
            id_intersection=str(inter_tid),
            nom=branche_m.nom,
            angle_degres=branche_m.angle_degres,
        )

    def supprimer(self, tracking_id: UUID) -> bool:
        """Supprime une branche par son tracking_id."""
        stmt = select(BrancheModel).where(BrancheModel.tracking_id == tracking_id)
        modele = self._session.execute(stmt).scalar_one_or_none()
        if not modele:
            return False
        self._session.delete(modele)
        try:
            self._session.flush()
        except IntegrityError as err:
            raise ConflitDonneesErreur(f"Impossible de supprimer la branche: contrainte d'intégrité violée ({err})") from err
        return True

    def compter_voies(self, tracking_id: UUID) -> int:
        """Compte le nombre de voies rattachées à une branche."""
        b_id = self._obtenir_id_interne(tracking_id)
        if b_id is None:
            return 0
        stmt = select(func.count(VoieModel.id)).where(VoieModel.branche_id == b_id)
        return self._session.execute(stmt).scalar() or 0

    def _obtenir_id_interne(self, tracking_id: UUID) -> int | None:
        stmt = select(BrancheModel.id).where(BrancheModel.tracking_id == tracking_id)
        return self._session.execute(stmt).scalar_one_or_none()


class VoieRepository:
    """Accès aux données persistées pour l'entité Voie."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def creer(
        self,
        branche_tracking_id: UUID,
        nom: str,
        direction: DirectionVoie,
        position: int,
    ) -> Voie:
        """Enregistre une nouvelle voie rattachée à une branche."""
        stmt_branche = select(BrancheModel.id).where(BrancheModel.tracking_id == branche_tracking_id)
        branche_id = self._session.execute(stmt_branche).scalar_one_or_none()
        if branche_id is None:
            raise EntiteNonTrouveeErreur(f"Branche parente '{branche_tracking_id}' introuvable.")

        # Vérification préventive d'unicité (branche_id, direction, position)
        if self._existe_doublon_position(branche_id, direction.value, position):
            raise ConflitDonneesErreur(
                f"La position {position} pour la direction {direction.value} existe déjà sur cette branche."
            )

        modele = VoieModel(
            tracking_id=uuid4(),
            branche_id=branche_id,
            nom=nom,
            direction=direction.value,
            position=position,
        )
        self._session.add(modele)
        try:
            self._session.flush()
        except IntegrityError as err:
            raise ConflitDonneesErreur(f"Erreur d'intégrité lors de la création de la voie: {err}") from err
        return Voie(
            id_voie=str(modele.tracking_id),
            id_branche=str(branche_tracking_id),
            nom=modele.nom,
            direction=DirectionVoie(modele.direction),
            position=modele.position,
        )

    def trouver_par_tracking_id(self, tracking_id: UUID) -> Voie | None:
        """Recherche une voie par son tracking_id UUID."""
        stmt = (
            select(VoieModel, BrancheModel.tracking_id.label("b_tid"))
            .join(BrancheModel, VoieModel.branche_id == BrancheModel.id)
            .where(VoieModel.tracking_id == tracking_id)
        )
        ligne = self._session.execute(stmt).first()
        if not ligne:
            return None
        voie_m, b_tid = ligne
        return Voie(
            id_voie=str(voie_m.tracking_id),
            id_branche=str(b_tid),
            nom=voie_m.nom,
            direction=DirectionVoie(voie_m.direction),
            position=voie_m.position,
        )

    def lister_par_branche(
        self,
        branche_tracking_id: UUID,
        direction: DirectionVoie | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Voie]:
        """Retourne les voies d'une branche, filtrées optionnellement par direction."""
        stmt_branche = select(BrancheModel.id).where(BrancheModel.tracking_id == branche_tracking_id)
        branche_id = self._session.execute(stmt_branche).scalar_one_or_none()
        if branche_id is None:
            raise EntiteNonTrouveeErreur(f"Branche '{branche_tracking_id}' introuvable.")

        stmt = select(VoieModel).where(VoieModel.branche_id == branche_id)
        if direction is not None:
            stmt = stmt.where(VoieModel.direction == direction.value)
        stmt = stmt.order_by(VoieModel.position.asc(), VoieModel.id.asc()).limit(limit).offset(offset)
        modeles = self._session.execute(stmt).scalars().all()
        return [
            Voie(
                id_voie=str(m.tracking_id),
                id_branche=str(branche_tracking_id),
                nom=m.nom,
                direction=DirectionVoie(m.direction),
                position=m.position,
            )
            for m in modeles
        ]

    def lister_par_intersection(
        self,
        intersection_tracking_id: UUID,
        direction: DirectionVoie | None = None,
        limit: int | None = 50,
        offset: int = 0,
    ) -> list[Voie]:
        """Retourne toutes les voies rattachées aux branches d'une intersection."""
        stmt_inter = select(IntersectionModel.id).where(IntersectionModel.tracking_id == intersection_tracking_id)
        inter_id = self._session.execute(stmt_inter).scalar_one_or_none()
        if inter_id is None:
            raise EntiteNonTrouveeErreur(f"Intersection '{intersection_tracking_id}' introuvable.")

        stmt = (
            select(VoieModel, BrancheModel.tracking_id.label("b_tid"))
            .join(BrancheModel, VoieModel.branche_id == BrancheModel.id)
            .where(BrancheModel.intersection_id == inter_id)
        )
        if direction is not None:
            stmt = stmt.where(VoieModel.direction == direction.value)
        stmt = stmt.order_by(VoieModel.position.asc(), VoieModel.id.asc()).offset(offset)
        if limit is not None:
            stmt = stmt.limit(limit)
        lignes = self._session.execute(stmt).all()
        return [
            Voie(
                id_voie=str(voie_m.tracking_id),
                id_branche=str(b_tid),
                nom=voie_m.nom,
                direction=DirectionVoie(voie_m.direction),
                position=voie_m.position,
            )
            for voie_m, b_tid in lignes
        ]

    def mettre_a_jour(
        self,
        tracking_id: UUID,
        nom: str | None = None,
        direction: DirectionVoie | None = None,
        position: int | None = None,
    ) -> Voie | None:
        """Met à jour une voie (le parent ne change jamais)."""
        stmt = (
            select(VoieModel, BrancheModel.tracking_id.label("b_tid"))
            .join(BrancheModel, VoieModel.branche_id == BrancheModel.id)
            .where(VoieModel.tracking_id == tracking_id)
        )
        ligne = self._session.execute(stmt).first()
        if not ligne:
            return None
        voie_m, b_tid = ligne

        nouvelle_direction = direction.value if direction is not None else voie_m.direction
        nouvelle_position = position if position is not None else voie_m.position

        if (direction is not None or position is not None) and (
            nouvelle_direction != voie_m.direction or nouvelle_position != voie_m.position
        ):
            if self._existe_doublon_position(
                voie_m.branche_id, nouvelle_direction, nouvelle_position, exclure_id=voie_m.id
            ):
                raise ConflitDonneesErreur(
                    f"La position {nouvelle_position} ({nouvelle_direction}) existe déjà sur cette branche."
                )

        if nom is not None:
            voie_m.nom = nom
        if direction is not None:
            voie_m.direction = direction.value
        if position is not None:
            voie_m.position = position

        try:
            self._session.flush()
        except IntegrityError as err:
            raise ConflitDonneesErreur(f"Erreur d'intégrité lors de la mise à jour: {err}") from err

        return Voie(
            id_voie=str(voie_m.tracking_id),
            id_branche=str(b_tid),
            nom=voie_m.nom,
            direction=DirectionVoie(voie_m.direction),
            position=voie_m.position,
        )

    def supprimer(self, tracking_id: UUID) -> bool:
        """Supprime une voie par son tracking_id."""
        stmt = select(VoieModel).where(VoieModel.tracking_id == tracking_id)
        modele = self._session.execute(stmt).scalar_one_or_none()
        if not modele:
            return False
        self._session.delete(modele)
        try:
            self._session.flush()
        except IntegrityError as err:
            raise ConflitDonneesErreur(f"Impossible de supprimer la voie: contrainte violée ({err})") from err
        return True

    def _existe_doublon_position(
        self,
        branche_id: int,
        direction: str,
        position: int,
        exclure_id: int | None = None,
    ) -> bool:
        stmt = select(func.count(VoieModel.id)).where(
            VoieModel.branche_id == branche_id,
            VoieModel.direction == direction,
            VoieModel.position == position,
        )
        if exclure_id is not None:
            stmt = stmt.where(VoieModel.id != exclure_id)
        compte = self._session.execute(stmt).scalar() or 0
        return compte > 0
