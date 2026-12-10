"""Exceptions métier du module regulation."""

from __future__ import annotations


class ErreurRegulation(Exception):
    """Exception de base pour toutes les erreurs du module regulation."""


class ErreurConfigurationRegulation(ErreurRegulation):
    """Levée lorsque les paramètres ou la configuration de la machine à états sont invalides."""


class ErreurTransitionRegulation(ErreurRegulation):
    """Levée lorsqu'une transition demandée sur l'état du carrefour est invalide."""


class ErreurPropositionInvalide(ErreurRegulation):
    """Levée lorsqu'une durée proposée est invalide (type, NaN, infini ou négative)."""
