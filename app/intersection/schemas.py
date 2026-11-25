"""
Schémas Pydantic v2 (DTOs) pour l'API publique du module Intersection.

Règles strictes :
- Aucun identifiant technique `id` n'est exposé ou accepté en entrée/sortie.
- Seul `tracking_id` (UUID) est utilisé pour identifier les ressources.
- Les réponses enfants contiennent `intersection_tracking_id` ou `branche_tracking_id`.
- extra="forbid" sur tous les modèles pour rejeter les champs imprévus (dont tracking_id à la création).
"""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.intersection.entities import DirectionVoie
from app.intersection.validator import est_angle_valide, est_position_voie_valide


# ---------------------------------------------------------------------------
# Schémas Intersection
# ---------------------------------------------------------------------------


class IntersectionCreate(BaseModel):
    """Données requises pour créer une intersection."""

    nom: str = Field(..., min_length=1, max_length=255, description="Nom du carrefour")
    description: str = Field(
        default="", max_length=1000, description="Description contextuelle"
    )

    model_config = ConfigDict(extra="forbid")


class IntersectionUpdate(BaseModel):
    """Données modifiables d'une intersection."""

    nom: str | None = Field(
        default=None, min_length=1, max_length=255, description="Nouveau nom"
    )
    description: str | None = Field(
        default=None, max_length=1000, description="Nouvelle description"
    )

    model_config = ConfigDict(extra="forbid")


class IntersectionResponse(BaseModel):
    """Représentation publique d'une intersection (sans id technique)."""

    tracking_id: UUID = Field(..., description="Identifiant unique fonctionnel UUID")
    nom: str
    description: str

    model_config = ConfigDict(from_attributes=True, extra="forbid")


# ---------------------------------------------------------------------------
# Schémas Branche
# ---------------------------------------------------------------------------


class BrancheCreate(BaseModel):
    """Données requises pour créer une branche."""

    nom: str = Field(..., min_length=1, max_length=255, description="Nom de la branche")
    angle_degres: float = Field(
        ...,
        ge=0.0,
        le=360.0,
        allow_inf_nan=False,
        description="Angle en degrés (0 à 360)",
    )

    model_config = ConfigDict(extra="forbid")

    @field_validator("angle_degres", mode="before")
    @classmethod
    def refuser_angle_invalide(cls, valeur: object) -> object:
        if not est_angle_valide(valeur):
            raise ValueError("angle_degres doit être un nombre fini entre 0 et 360 (booléen refusé).")
        return valeur


class BrancheUpdate(BaseModel):
    """Données modifiables d'une branche."""

    nom: str | None = Field(
        default=None, min_length=1, max_length=255, description="Nouveau nom"
    )
    angle_degres: float | None = Field(
        default=None,
        ge=0.0,
        le=360.0,
        allow_inf_nan=False,
        description="Nouvel angle (0 à 360)",
    )

    model_config = ConfigDict(extra="forbid")

    @field_validator("angle_degres", mode="before")
    @classmethod
    def refuser_angle_invalide(cls, valeur: object) -> object:
        if valeur is not None and not est_angle_valide(valeur):
            raise ValueError("angle_degres doit être un nombre fini entre 0 et 360 (booléen refusé).")
        return valeur


class BrancheResponse(BaseModel):
    """Représentation publique d'une branche (sans id technique)."""

    tracking_id: UUID = Field(..., description="Identifiant unique fonctionnel UUID")
    intersection_tracking_id: UUID = Field(
        ..., description="UUID de l'intersection parente"
    )
    nom: str
    angle_degres: float

    model_config = ConfigDict(from_attributes=True, extra="forbid")


# ---------------------------------------------------------------------------
# Schémas Voie
# ---------------------------------------------------------------------------


class VoieCreate(BaseModel):
    """Données requises pour créer une voie."""

    nom: str = Field(..., min_length=1, max_length=255, description="Nom de la voie")
    direction: DirectionVoie = Field(..., description="Sens de circulation (ENTRANTE/SORTANTE)")
    position: int = Field(..., ge=1, description="Indice de position (entier >= 1)")

    model_config = ConfigDict(extra="forbid")

    @field_validator("position", mode="before")
    @classmethod
    def refuser_position_invalide(cls, valeur: object) -> object:
        if not est_position_voie_valide(valeur):
            raise ValueError("position doit être un entier >= 1 (booléen refusé).")
        return valeur


class VoieUpdate(BaseModel):
    """Données modifiables d'une voie."""

    nom: str | None = Field(
        default=None, min_length=1, max_length=255, description="Nouveau nom"
    )
    direction: DirectionVoie | None = Field(
        default=None, description="Nouveau sens de circulation"
    )
    position: int | None = Field(
        default=None, ge=1, description="Nouvel indice de position (entier >= 1)"
    )

    model_config = ConfigDict(extra="forbid")

    @field_validator("position", mode="before")
    @classmethod
    def refuser_position_invalide(cls, valeur: object) -> object:
        if valeur is not None and not est_position_voie_valide(valeur):
            raise ValueError("position doit être un entier >= 1 (booléen refusé).")
        return valeur


class VoieResponse(BaseModel):
    """Représentation publique d'une voie (sans id technique)."""

    tracking_id: UUID = Field(..., description="Identifiant unique fonctionnel UUID")
    branche_tracking_id: UUID = Field(
        ..., description="UUID de la branche parente"
    )
    nom: str
    direction: DirectionVoie
    position: int

    model_config = ConfigDict(from_attributes=True, extra="forbid")


# ---------------------------------------------------------------------------
# Schémas Validation
# ---------------------------------------------------------------------------


class AnomalieValidationSchema(BaseModel):
    """Anomalie relevée lors de la validation topologique."""

    code: str
    message: str
    gravite: str
    champ: str | None = None

    model_config = ConfigDict(extra="forbid")


class ValidationCarrefourResponse(BaseModel):
    """Résultat de la validation topologique d'un carrefour complet."""

    est_valide: bool
    etapes_executees: list[str]
    anomalies: list[AnomalieValidationSchema]

    model_config = ConfigDict(extra="forbid")
