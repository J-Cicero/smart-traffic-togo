"""
Modèles de persistance SQLAlchemy du module Intersection.

Règles de conception :
- 3 tables : intersections, branches, voies.
- Chaque table possède :
  * `id` : entier, clé primaire technique, auto-incrémenté.
  * `tracking_id` : type Uuid portable, unique, non nul, indexé.
- Les clés étrangères pointent exclusivement vers les `id` entiers.
- Contrainte d'unicité sur (branche_id, direction, position) pour les voies.
- Aucune relation ORM ni suppression en chaîne d'entités filles.
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class IntersectionModel(Base):
    """Table de persistance pour l'entité Intersection."""

    __tablename__ = "intersections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tracking_id: Mapped[UUID] = mapped_column(
        Uuid,
        unique=True,
        nullable=False,
        index=True,
        default=uuid4,
    )
    nom: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class BrancheModel(Base):
    """Table de persistance pour l'entité Branche."""

    __tablename__ = "branches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tracking_id: Mapped[UUID] = mapped_column(
        Uuid,
        unique=True,
        nullable=False,
        index=True,
        default=uuid4,
    )
    intersection_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("intersections.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    nom: Mapped[str] = mapped_column(String(255), nullable=False)
    angle_degres: Mapped[float] = mapped_column(Float, nullable=False)
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class VoieModel(Base):
    """Table de persistance pour l'entité Voie."""

    __tablename__ = "voies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tracking_id: Mapped[UUID] = mapped_column(
        Uuid,
        unique=True,
        nullable=False,
        index=True,
        default=uuid4,
    )
    branche_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("branches.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    nom: Mapped[str] = mapped_column(String(255), nullable=False)
    direction: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    __table_args__ = (
        UniqueConstraint(
            "branche_id",
            "direction",
            "position",
            name="uq_voies_branche_direction_position",
        ),
        CheckConstraint("position >= 1", name="ck_voies_position_positive"),
    )
