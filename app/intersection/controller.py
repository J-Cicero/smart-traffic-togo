"""
Contrôleur HTTP / API REST FastAPI pour le module Intersection.

Règles architecturales strictes :
- Préfixe d'URL : /api/v1
- Aucune logique métier ni code SQL ici.
- Seul tracking_id (UUID) est utilisé dans les URL et les réponses.
- Un identifiant non UUID produit automatiquement une erreur 422.
- Les exceptions métier sont converties en codes HTTP appropriés (404, 409, 422).
"""

from __future__ import annotations

from typing import NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.intersection.entities import (
    Branche,
    DirectionVoie,
    Intersection,
    Voie,
)
from app.intersection.exceptions import (
    ConflitDonneesErreur,
    EntiteNonTrouveeErreur,
    ErreurValidationIntersection,
    SuppressionImpossibleErreur,
)
from app.intersection.repository import (
    BrancheRepository,
    IntersectionRepository,
    VoieRepository,
)
from app.intersection.schemas import (
    AnomalieValidationSchema,
    BrancheCreate,
    BrancheResponse,
    BrancheUpdate,
    IntersectionCreate,
    IntersectionResponse,
    IntersectionUpdate,
    ValidationCarrefourResponse,
    VoieCreate,
    VoieResponse,
    VoieUpdate,
)
from app.intersection.service import IntersectionService
from app.intersection.validator import RapportValidationIntersection

router = APIRouter(prefix="/api/v1", tags=["Intersections"])


def _obtenir_service(session: Session = Depends(get_session)) -> IntersectionService:
    """Injecte le service métier configuré avec ses dépôts."""
    return IntersectionService(
        repo_intersection=IntersectionRepository(session),
        repo_branche=BrancheRepository(session),
        repo_voie=VoieRepository(session),
    )


def _gerer_erreur(err: Exception) -> NoReturn:
    """Traduit les exceptions du domaine en exceptions HTTP."""
    if isinstance(err, EntiteNonTrouveeErreur):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(err))
    if isinstance(err, (ConflitDonneesErreur, SuppressionImpossibleErreur)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(err))
    if isinstance(err, ErreurValidationIntersection):
        code_422 = getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422)
        raise HTTPException(status_code=code_422, detail=str(err))
    raise err


def _vers_intersection_response(entite: Intersection) -> IntersectionResponse:
    return IntersectionResponse(
        tracking_id=UUID(entite.id_intersection),
        nom=entite.nom,
        description=entite.description,
    )


def _vers_branche_response(entite: Branche) -> BrancheResponse:
    return BrancheResponse(
        tracking_id=UUID(entite.id_branche),
        intersection_tracking_id=UUID(entite.id_intersection),
        nom=entite.nom,
        angle_degres=entite.angle_degres,
    )


def _vers_voie_response(entite: Voie) -> VoieResponse:
    return VoieResponse(
        tracking_id=UUID(entite.id_voie),
        branche_tracking_id=UUID(entite.id_branche),
        nom=entite.nom,
        direction=entite.direction,
        position=entite.position,
    )


def _vers_validation_response(
    rapport: RapportValidationIntersection,
) -> ValidationCarrefourResponse:
    return ValidationCarrefourResponse(
        est_valide=rapport.est_valide,
        etapes_executees=list(rapport.etapes_executees),
        anomalies=[
            AnomalieValidationSchema(
                code=a.code,
                message=a.message,
                gravite=a.gravite.value if hasattr(a.gravite, "value") else str(a.gravite),
                champ=a.champ,
            )
            for a in rapport.anomalies
        ],
    )


# ===========================================================================
# Intersections
# ===========================================================================


@router.post(
    "/intersections",
    response_model=IntersectionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Créer une intersection",
)
def creer_intersection(
    payload: IntersectionCreate,
    service: IntersectionService = Depends(_obtenir_service),
) -> IntersectionResponse:
    try:
        entite = service.creer_intersection(
            nom=payload.nom,
            description=payload.description,
        )
        return _vers_intersection_response(entite)
    except Exception as exc:
        _gerer_erreur(exc)


@router.get(
    "/intersections",
    response_model=list[IntersectionResponse],
    summary="Lister les intersections",
)
def lister_intersections(
    nom: str | None = Query(default=None, description="Filtre insensible à la casse"),
    limit: int = Query(default=50, ge=1, le=200, description="Nombre max d'éléments"),
    offset: int = Query(default=0, ge=0, description="Décalage pour pagination"),
    service: IntersectionService = Depends(_obtenir_service),
) -> list[IntersectionResponse]:
    try:
        entites = service.lister_intersections(nom=nom, limit=limit, offset=offset)
        return [_vers_intersection_response(e) for e in entites]
    except Exception as exc:
        _gerer_erreur(exc)


@router.get(
    "/intersections/{tracking_id}",
    response_model=IntersectionResponse,
    summary="Obtenir une intersection par son tracking_id",
)
def obtenir_intersection(
    tracking_id: UUID,
    service: IntersectionService = Depends(_obtenir_service),
) -> IntersectionResponse:
    try:
        entite = service.obtenir_intersection(tracking_id)
        return _vers_intersection_response(entite)
    except Exception as exc:
        _gerer_erreur(exc)


@router.patch(
    "/intersections/{tracking_id}",
    response_model=IntersectionResponse,
    summary="Modifier partiellement une intersection",
)
def modifier_intersection(
    tracking_id: UUID,
    payload: IntersectionUpdate,
    service: IntersectionService = Depends(_obtenir_service),
) -> IntersectionResponse:
    try:
        entite = service.modifier_intersection(
            tracking_id=tracking_id,
            nom=payload.nom,
            description=payload.description,
        )
        return _vers_intersection_response(entite)
    except Exception as exc:
        _gerer_erreur(exc)


@router.delete(
    "/intersections/{tracking_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer une intersection",
)
def supprimer_intersection(
    tracking_id: UUID,
    service: IntersectionService = Depends(_obtenir_service),
) -> Response:
    try:
        service.supprimer_intersection(tracking_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except Exception as exc:
        _gerer_erreur(exc)


# ===========================================================================
# Branches
# ===========================================================================


@router.post(
    "/intersections/{tracking_id}/branches",
    response_model=BrancheResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Créer une branche rattachée à une intersection",
)
def creer_branche(
    tracking_id: UUID,
    payload: BrancheCreate,
    service: IntersectionService = Depends(_obtenir_service),
) -> BrancheResponse:
    try:
        entite = service.creer_branche(
            intersection_tracking_id=tracking_id,
            nom=payload.nom,
            angle_degres=payload.angle_degres,
        )
        return _vers_branche_response(entite)
    except Exception as exc:
        _gerer_erreur(exc)


@router.get(
    "/intersections/{tracking_id}/branches",
    response_model=list[BrancheResponse],
    summary="Lister les branches d'une intersection",
)
def lister_branches(
    tracking_id: UUID,
    limit: int = Query(default=50, ge=1, le=200, description="Nombre max d'éléments"),
    offset: int = Query(default=0, ge=0, description="Décalage"),
    service: IntersectionService = Depends(_obtenir_service),
) -> list[BrancheResponse]:
    try:
        entites = service.lister_branches_par_intersection(
            intersection_tracking_id=tracking_id,
            limit=limit,
            offset=offset,
        )
        return [_vers_branche_response(e) for e in entites]
    except Exception as exc:
        _gerer_erreur(exc)


@router.get(
    "/branches/{tracking_id}",
    response_model=BrancheResponse,
    summary="Obtenir une branche par son tracking_id",
)
def obtenir_branche(
    tracking_id: UUID,
    service: IntersectionService = Depends(_obtenir_service),
) -> BrancheResponse:
    try:
        entite = service.obtenir_branche(tracking_id)
        return _vers_branche_response(entite)
    except Exception as exc:
        _gerer_erreur(exc)


@router.patch(
    "/branches/{tracking_id}",
    response_model=BrancheResponse,
    summary="Modifier partiellement une branche",
)
def modifier_branche(
    tracking_id: UUID,
    payload: BrancheUpdate,
    service: IntersectionService = Depends(_obtenir_service),
) -> BrancheResponse:
    try:
        entite = service.modifier_branche(
            tracking_id=tracking_id,
            nom=payload.nom,
            angle_degres=payload.angle_degres,
        )
        return _vers_branche_response(entite)
    except Exception as exc:
        _gerer_erreur(exc)


@router.delete(
    "/branches/{tracking_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer une branche",
)
def supprimer_branche(
    tracking_id: UUID,
    service: IntersectionService = Depends(_obtenir_service),
) -> Response:
    try:
        service.supprimer_branche(tracking_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except Exception as exc:
        _gerer_erreur(exc)


# ===========================================================================
# Voies
# ===========================================================================


@router.post(
    "/branches/{tracking_id}/voies",
    response_model=VoieResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Créer une voie rattachée à une branche",
)
def creer_voie(
    tracking_id: UUID,
    payload: VoieCreate,
    service: IntersectionService = Depends(_obtenir_service),
) -> VoieResponse:
    try:
        entite = service.creer_voie(
            branche_tracking_id=tracking_id,
            nom=payload.nom,
            direction=payload.direction,
            position=payload.position,
        )
        return _vers_voie_response(entite)
    except Exception as exc:
        _gerer_erreur(exc)


@router.get(
    "/branches/{tracking_id}/voies",
    response_model=list[VoieResponse],
    summary="Lister les voies d'une branche",
)
def lister_voies_branche(
    tracking_id: UUID,
    direction: DirectionVoie | None = Query(default=None, description="Filtre par sens de circulation"),
    limit: int = Query(default=50, ge=1, le=200, description="Nombre max d'éléments"),
    offset: int = Query(default=0, ge=0, description="Décalage"),
    service: IntersectionService = Depends(_obtenir_service),
) -> list[VoieResponse]:
    try:
        entites = service.lister_voies_par_branche(
            branche_tracking_id=tracking_id,
            direction=direction,
            limit=limit,
            offset=offset,
        )
        return [_vers_voie_response(e) for e in entites]
    except Exception as exc:
        _gerer_erreur(exc)


@router.get(
    "/intersections/{tracking_id}/voies",
    response_model=list[VoieResponse],
    summary="Lister toutes les voies de toutes les branches d'une intersection",
)
def lister_voies_intersection(
    tracking_id: UUID,
    direction: DirectionVoie | None = Query(default=None, description="Filtre par sens de circulation"),
    limit: int = Query(default=50, ge=1, le=200, description="Nombre max d'éléments"),
    offset: int = Query(default=0, ge=0, description="Décalage"),
    service: IntersectionService = Depends(_obtenir_service),
) -> list[VoieResponse]:
    try:
        entites = service.lister_voies_par_intersection(
            intersection_tracking_id=tracking_id,
            direction=direction,
            limit=limit,
            offset=offset,
        )
        return [_vers_voie_response(e) for e in entites]
    except Exception as exc:
        _gerer_erreur(exc)


@router.get(
    "/voies/{tracking_id}",
    response_model=VoieResponse,
    summary="Obtenir une voie par son tracking_id",
)
def obtenir_voie(
    tracking_id: UUID,
    service: IntersectionService = Depends(_obtenir_service),
) -> VoieResponse:
    try:
        entite = service.obtenir_voie(tracking_id)
        return _vers_voie_response(entite)
    except Exception as exc:
        _gerer_erreur(exc)


@router.patch(
    "/voies/{tracking_id}",
    response_model=VoieResponse,
    summary="Modifier partiellement une voie",
)
def modifier_voie(
    tracking_id: UUID,
    payload: VoieUpdate,
    service: IntersectionService = Depends(_obtenir_service),
) -> VoieResponse:
    try:
        entite = service.modifier_voie(
            tracking_id=tracking_id,
            nom=payload.nom,
            direction=payload.direction,
            position=payload.position,
        )
        return _vers_voie_response(entite)
    except Exception as exc:
        _gerer_erreur(exc)


@router.delete(
    "/voies/{tracking_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer une voie",
)
def supprimer_voie(
    tracking_id: UUID,
    service: IntersectionService = Depends(_obtenir_service),
) -> Response:
    try:
        service.supprimer_voie(tracking_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except Exception as exc:
        _gerer_erreur(exc)


# ===========================================================================
# Validation
# ===========================================================================


@router.get(
    "/intersections/{tracking_id}/validation",
    response_model=ValidationCarrefourResponse,
    summary="Valider la topologie complète d'une intersection",
)
def valider_carrefour(
    tracking_id: UUID,
    service: IntersectionService = Depends(_obtenir_service),
) -> ValidationCarrefourResponse:
    try:
        rapport = service.valider_carrefour(tracking_id)
        return _vers_validation_response(rapport)
    except Exception as exc:
        _gerer_erreur(exc)
