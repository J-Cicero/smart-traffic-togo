"""Exécution déterministe d'un plan classique à temps fixes."""

from __future__ import annotations

from app.intersection.entities import Phase
from app.regulation.entities import (
    DureePlanPhase,
    ParametresSecurite,
    PlanClassique,
)
from app.regulation.exceptions import (
    ErreurConfigurationRegulation,
    ErreurTransitionRegulation,
)


def _est_entier_strict(valeur: object) -> bool:
    """Vérifie que valeur est un int strict (bool refusé)."""
    return isinstance(valeur, int) and not isinstance(valeur, bool)


class ExecutionPlanClassique:
    """
    Représentation validée et exécutable d'un plan classique à temps fixes.

    Fournit pour chaque phase l'ordre de succession cyclique et les durées de vert
    conformes aux paramètres de sécurité du carrefour.
    """

    def __init__(
        self,
        plan: PlanClassique,
        durees: tuple[DureePlanPhase, ...],
        phases: tuple[Phase, ...],
        parametres: ParametresSecurite,
    ) -> None:
        if not isinstance(plan, PlanClassique):
            raise ErreurConfigurationRegulation(
                "plan doit être une instance de PlanClassique."
            )
        if not isinstance(parametres, ParametresSecurite):
            raise ErreurConfigurationRegulation(
                "parametres doit être une instance de ParametresSecurite."
            )
        if not isinstance(phases, tuple):
            raise ErreurConfigurationRegulation(
                "phases doit être un tuple d'instances de Phase."
            )
        if not isinstance(durees, tuple):
            raise ErreurConfigurationRegulation(
                "durees doit être un tuple d'instances de DureePlanPhase."
            )
        if len(phases) == 0:
            raise ErreurConfigurationRegulation("La liste des phases ne peut pas être vide.")

        id_intersection = plan.id_intersection.strip()
        id_plan = plan.id_plan.strip()

        ids_phases_vus: set[str] = set()
        ordres_vus: set[int] = set()
        phases_validees: list[Phase] = []

        for idx, phase in enumerate(phases):
            if not isinstance(phase, Phase):
                raise ErreurConfigurationRegulation(
                    f"phases[{idx}] doit être une instance de Phase."
                )
            if not isinstance(phase.id_phase, str) or not phase.id_phase.strip():
                raise ErreurConfigurationRegulation(
                    f"phases[{idx}].id_phase doit être une chaîne non vide."
                )
            id_phase = phase.id_phase.strip()
            if id_phase in ids_phases_vus:
                raise ErreurConfigurationRegulation(f"id_phase '{id_phase}' est dupliqué.")
            ids_phases_vus.add(id_phase)

            if (
                not isinstance(phase.id_intersection, str)
                or phase.id_intersection.strip() != id_intersection
            ):
                raise ErreurConfigurationRegulation(
                    f"La phase '{id_phase}' appartient à '{phase.id_intersection}' "
                    f"au lieu de '{id_intersection}'."
                )

            if not _est_entier_strict(phase.ordre) or phase.ordre < 1:
                raise ErreurConfigurationRegulation(
                    f"L'ordre de la phase '{id_phase}' doit être un entier >= 1 "
                    f"(reçu: {phase.ordre!r})."
                )
            if phase.ordre in ordres_vus:
                raise ErreurConfigurationRegulation(
                    f"L'ordre de phase {phase.ordre} est dupliqué."
                )
            ordres_vus.add(phase.ordre)
            phases_validees.append(phase)

        phases_triees = tuple(sorted(phases_validees, key=lambda p: p.ordre))

        durees_par_phase: dict[str, int] = {}
        for idx, duree in enumerate(durees):
            if not isinstance(duree, DureePlanPhase):
                raise ErreurConfigurationRegulation(
                    f"durees[{idx}] doit être une instance de DureePlanPhase."
                )
            if duree.id_plan.strip() != id_plan:
                raise ErreurConfigurationRegulation(
                    f"durees[{idx}] appartient au plan '{duree.id_plan}' au lieu de '{id_plan}'."
                )
            id_phase_duree = duree.id_phase.strip()
            if id_phase_duree not in ids_phases_vus:
                raise ErreurConfigurationRegulation(
                    f"durees[{idx}] référence une phase inconnue '{id_phase_duree}'."
                )
            if id_phase_duree in durees_par_phase:
                raise ErreurConfigurationRegulation(
                    f"Durée dupliquée pour la phase '{id_phase_duree}'."
                )
            if not (parametres.vert_min_s <= duree.duree_vert_s <= parametres.vert_max_s):
                raise ErreurConfigurationRegulation(
                    f"La durée de la phase '{id_phase_duree}' ({duree.duree_vert_s} s) "
                    f"est hors plage [{parametres.vert_min_s}, {parametres.vert_max_s}]."
                )
            durees_par_phase[id_phase_duree] = duree.duree_vert_s

        if len(durees_par_phase) != len(phases_triees):
            phases_manquantes = [
                p.id_phase.strip()
                for p in phases_triees
                if p.id_phase.strip() not in durees_par_phase
            ]
            raise ErreurConfigurationRegulation(
                f"Durée manquante pour la/les phase(s) : {', '.join(phases_manquantes)}."
            )

        self._plan = plan
        self._parametres = parametres
        self._phases = phases_triees
        self._ordre_ids_phases = tuple(p.id_phase.strip() for p in phases_triees)
        self._index_par_id_phase = {
            id_p: idx for idx, id_p in enumerate(self._ordre_ids_phases)
        }
        self._durees_par_id_phase = durees_par_phase

    @property
    def plan(self) -> PlanClassique:
        """Retourne l'identité du plan classique."""
        return self._plan

    @property
    def parametres(self) -> ParametresSecurite:
        """Retourne les paramètres de sécurité associés."""
        return self._parametres

    @property
    def phases(self) -> tuple[Phase, ...]:
        """Retourne les phases triées par ordre croissant."""
        return self._phases

    def _index_phase(self, id_phase: str) -> int:
        if not isinstance(id_phase, str) or id_phase not in self._index_par_id_phase:
            raise ErreurTransitionRegulation(
                f"Phase inconnue '{id_phase}' dans le plan '{self._plan.id_plan}'."
            )
        return self._index_par_id_phase[id_phase]

    def duree_vert_s(self, id_phase: str) -> int:
        """Retourne la durée de vert fixe configurée pour `id_phase`."""
        self._index_phase(id_phase)
        return self._durees_par_id_phase[id_phase]

    def id_phase_suivante(self, id_phase: str) -> str:
        """Retourne l'identifiant de la phase suivante dans l'ordre cyclique."""
        idx = self._index_phase(id_phase)
        idx_suivante = (idx + 1) % len(self._ordre_ids_phases)
        return self._ordre_ids_phases[idx_suivante]

    def duree_vert_suivante_s(self, id_phase_courante: str) -> int:
        """Retourne la durée de vert de la phase qui suit `id_phase_courante`."""
        phase_suivante = self.id_phase_suivante(id_phase_courante)
        return self._durees_par_id_phase[phase_suivante]

    def duree_vert_initiale_s(self) -> int:
        """Retourne la durée de vert de la phase d'ordre le plus petit."""
        return self._durees_par_id_phase[self._ordre_ids_phases[0]]

    def id_phase_initiale(self) -> str:
        """Retourne l'identifiant de la phase d'ordre le plus petit."""
        return self._ordre_ids_phases[0]

    def duree_cycle_s(self) -> int:
        """Retourne la durée totale d'un cycle complet en secondes."""
        somme_verts = sum(
            self._durees_par_id_phase[id_phase] for id_phase in self._ordre_ids_phases
        )
        inter_verts = len(self._ordre_ids_phases) * (
            self._parametres.jaune_s + self._parametres.tout_rouge_s
        )
        return somme_verts + inter_verts
