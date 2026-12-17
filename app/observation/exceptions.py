"""Exceptions métier du module observation."""

from __future__ import annotations


class ErreurObservation(Exception):
    """Exception de base pour toutes les erreurs du module observation."""


class ErreurConfigurationObservation(ErreurObservation):
    """Levée lorsque les paramètres ou données d'observation sont invalides."""
