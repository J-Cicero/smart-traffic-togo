"""Contrôle de sécurité déterministe : bornage des durées et détection de conflits."""

from __future__ import annotations

import math

from app.intersection.entities import ConflitBranches
from app.regulation.entities import (
    MotifBornage,
    ParametresSecurite,
    ResultatBornage,
)
from app.regulation.exceptions import (
    ErreurConfigurationRegulation,
    ErreurPropositionInvalide,
)


def _normaliser_conflits(
    conflits: tuple[ConflitBranches, ...],
) -> frozenset[tuple[str, str]]:
    """Valide le tuple de conflits et retourne l'ensemble canonique des paires triées (a, b)."""
    if not isinstance(conflits, tuple):
        raise ErreurConfigurationRegulation(
            "Le paramètre 'conflits' doit être un tuple d'instances de ConflitBranches."
        )

    paires: set[tuple[str, str]] = set()
    for idx, conflit in enumerate(conflits):
        if not isinstance(conflit, ConflitBranches):
            raise ErreurConfigurationRegulation(
                f"conflits[{idx}] doit être une instance de ConflitBranches."
            )
        if not isinstance(conflit.id_branche_a, str) or not conflit.id_branche_a.strip():
            raise ErreurConfigurationRegulation(
                f"conflits[{idx}].id_branche_a doit être une chaîne non vide."
            )
        if not isinstance(conflit.id_branche_b, str) or not conflit.id_branche_b.strip():
            raise ErreurConfigurationRegulation(
                f"conflits[{idx}].id_branche_b doit être une chaîne non vide."
            )
        a = conflit.id_branche_a.strip()
        b = conflit.id_branche_b.strip()
        if a == b:
            raise ErreurConfigurationRegulation(
                f"conflits[{idx}] ne peut pas référencer deux fois la branche '{a}'."
            )
        paire_canonique = (a, b) if a < b else (b, a)
        paires.add(paire_canonique)

    return frozenset(paires)


class ControleSecurite:
    """
    Garde-fou déterministe du module regulation.

    - Borne toute durée de vert proposée dans [vert_min_s, vert_max_s] avec traçabilité.
    - Détecte les paires de branches en conflit dans un ensemble de branches.
    """

    def __init__(
        self,
        parametres: ParametresSecurite,
        conflits: tuple[ConflitBranches, ...],
    ) -> None:
        if not isinstance(parametres, ParametresSecurite):
            raise ErreurConfigurationRegulation(
                "parametres doit être une instance de ParametresSecurite."
            )
        self._parametres = parametres
        self._conflits = _normaliser_conflits(conflits)

    @property
    def parametres(self) -> ParametresSecurite:
        """Retourne les paramètres de sécurité associés."""
        return self._parametres

    def borner_duree(self, duree_proposee_s: object) -> ResultatBornage:
        """
        Valide, arrondit (half-up) et borne une durée de vert proposée dans [vert_min_s, vert_max_s].

        Lève ErreurPropositionInvalide si la proposition n'est pas un int/float fini >= 0 (bool refusé).
        """
        if isinstance(duree_proposee_s, bool) or not isinstance(duree_proposee_s, (int, float)):
            raise ErreurPropositionInvalide(
                f"La durée proposée doit être un entier ou un flottant (reçu: {duree_proposee_s!r})."
            )

        if isinstance(duree_proposee_s, float):
            if not math.isfinite(duree_proposee_s):
                raise ErreurPropositionInvalide(
                    f"La durée proposée doit être un nombre fini (reçu: {duree_proposee_s!r})."
                )
            if duree_proposee_s < 0:
                raise ErreurPropositionInvalide(
                    f"La durée proposée ne peut pas être négative (reçu: {duree_proposee_s!r})."
                )
            arrondi = math.floor(duree_proposee_s + 0.5)
        else:
            if duree_proposee_s < 0:
                raise ErreurPropositionInvalide(
                    f"La durée proposée ne peut pas être négative (reçu: {duree_proposee_s!r})."
                )
            arrondi = duree_proposee_s

        if arrondi < self._parametres.vert_min_s:
            return ResultatBornage(
                duree_appliquee_s=self._parametres.vert_min_s,
                borne=True,
                motif=MotifBornage.TROP_COURTE,
            )

        if arrondi > self._parametres.vert_max_s:
            return ResultatBornage(
                duree_appliquee_s=self._parametres.vert_max_s,
                borne=True,
                motif=MotifBornage.TROP_LONGUE,
            )

        return ResultatBornage(
            duree_appliquee_s=arrondi,
            borne=False,
            motif=MotifBornage.AUCUN,
        )

    def paires_en_conflit(self, ids_branches: tuple[str, ...]) -> tuple[tuple[str, str], ...]:
        """
        Retourne les paires de branches en conflit présentes dans `ids_branches`,
        chacune normalisée (a, b) avec a < b, sans doublon et triée.
        """
        if not isinstance(ids_branches, tuple):
            raise ErreurConfigurationRegulation(
                "ids_branches doit être un tuple de chaînes non vides."
            )

        branches_propres: list[str] = []
        branches_vues: set[str] = set()
        for idx, bid in enumerate(ids_branches):
            if not isinstance(bid, str) or not bid.strip():
                raise ErreurConfigurationRegulation(
                    f"ids_branches[{idx}] doit être une chaîne non vide."
                )
            b = bid.strip()
            if b in branches_vues:
                raise ErreurConfigurationRegulation(
                    f"La branche '{b}' est dupliquée dans ids_branches."
                )
            branches_vues.add(b)
            branches_propres.append(b)

        paires_trouvees: list[tuple[str, str]] = []
        for i in range(len(branches_propres)):
            for j in range(i + 1, len(branches_propres)):
                a, b = branches_propres[i], branches_propres[j]
                paire = (a, b) if a < b else (b, a)
                if paire in self._conflits:
                    paires_trouvees.append(paire)

        paires_trouvees.sort()
        return tuple(paires_trouvees)

    def phases_compatibles(self, ids_branches: tuple[str, ...]) -> bool:
        """Retourne True si aucune paire de branches dans `ids_branches` n'est en conflit."""
        return len(self.paires_en_conflit(ids_branches)) == 0
