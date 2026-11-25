"""Machine à états déterministe des feux d'un carrefour."""

from __future__ import annotations

from collections.abc import Sequence

from app.intersection.entities import ConflitBranches, Phase
from app.regulation.entities import (
    EtatCarrefour,
    EtatSignal,
    ParametresSecurite,
    SignalBranche,
)
from app.regulation.exceptions import (
    ErreurConfigurationRegulation,
    ErreurTransitionRegulation,
)


def _est_sequence_objets(valeur: object) -> bool:
    """Vérifie que valeur est une séquence itérable d'objets (hors str/bytes)."""
    return isinstance(valeur, Sequence) and not isinstance(valeur, (str, bytes, bytearray))


def _est_entier_strict(valeur: object) -> bool:
    """Vérifie que valeur est un int strict (bool refusé)."""
    return isinstance(valeur, int) and not isinstance(valeur, bool)


def _normaliser_conflits(conflits: Sequence[ConflitBranches]) -> frozenset[tuple[str, str]]:
    """Valide les conflits et retourne l'ensemble symétrique des paires en conflit."""
    if not _est_sequence_objets(conflits):
        raise ErreurConfigurationRegulation(
            "Le paramètre 'conflits' doit être une séquence d'instances de ConflitBranches."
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
        paires.add((a, b))
        paires.add((b, a))

    return frozenset(paires)


def _valider_et_trier_phases(
    id_intersection: str,
    phases: Sequence[Phase],
    paires_en_conflit: frozenset[tuple[str, str]],
) -> tuple[Phase, ...]:
    """Valide les phases (dont la défense en profondeur contre les conflits) et les trie par ordre."""
    if not _est_sequence_objets(phases):
        raise ErreurConfigurationRegulation(
            "Le paramètre 'phases' doit être une séquence d'instances de Phase."
        )
    if len(phases) == 0:
        raise ErreurConfigurationRegulation("La liste des phases ne peut pas être vide.")

    ids_phases_vus: set[str] = set()
    ordres_vus: set[int] = set()
    phases_normalisees: list[Phase] = []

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

        if not isinstance(phase.id_intersection, str) or phase.id_intersection.strip() != id_intersection:
            raise ErreurConfigurationRegulation(
                f"La phase '{id_phase}' appartient à '{phase.id_intersection}' au lieu de '{id_intersection}'."
            )

        if not _est_entier_strict(phase.ordre) or phase.ordre < 1:
            raise ErreurConfigurationRegulation(
                f"L'ordre de la phase '{id_phase}' doit être un entier >= 1 (reçu: {phase.ordre!r})."
            )
        if phase.ordre in ordres_vus:
            raise ErreurConfigurationRegulation(f"L'ordre de phase {phase.ordre} est dupliqué.")
        ordres_vus.add(phase.ordre)

        if not _est_sequence_objets(phase.ids_branches):
            raise ErreurConfigurationRegulation(
                f"ids_branches de la phase '{id_phase}' doit être une séquence de chaînes."
            )
        if len(phase.ids_branches) == 0:
            raise ErreurConfigurationRegulation(
                f"La phase '{id_phase}' doit contenir au moins une branche."
            )

        branches_propres: list[str] = []
        branches_vues: set[str] = set()
        for idx_b, bid in enumerate(phase.ids_branches):
            if not isinstance(bid, str) or not bid.strip():
                raise ErreurConfigurationRegulation(
                    f"phases[{idx}].ids_branches[{idx_b}] doit être une chaîne non vide."
                )
            b_propre = bid.strip()
            if b_propre in branches_vues:
                raise ErreurConfigurationRegulation(
                    f"La branche '{b_propre}' est dupliquée dans la phase '{id_phase}'."
                )
            branches_vues.add(b_propre)
            branches_propres.append(b_propre)

        for i in range(len(branches_propres)):
            for j in range(i + 1, len(branches_propres)):
                paire = (branches_propres[i], branches_propres[j])
                if paire in paires_en_conflit:
                    raise ErreurConfigurationRegulation(
                        f"La phase '{id_phase}' contient deux branches en conflit : '{paire[0]}' et '{paire[1]}'."
                    )

        phases_normalisees.append(
            Phase(
                id_phase=id_phase,
                id_intersection=id_intersection,
                nom=phase.nom if isinstance(phase.nom, str) else "",
                ordre=phase.ordre,
                ids_branches=tuple(branches_propres),
            )
        )

    return tuple(sorted(phases_normalisees, key=lambda p: p.ordre))


class MachineEtats:
    """
    Machine à états réglementaire gérant les transitions d'un carrefour.

    Cycle strict par phase : VERT -> JAUNE -> (TOUT_ROUGE si tout_rouge_s > 0) -> VERT phase suivante.
    """

    def __init__(
        self,
        id_intersection: str,
        phases: Sequence[Phase],
        conflits: Sequence[ConflitBranches],
        parametres: ParametresSecurite,
    ) -> None:
        if not isinstance(id_intersection, str) or not id_intersection.strip():
            raise ErreurConfigurationRegulation(
                "id_intersection doit être une chaîne de caractères non vide."
            )
        if not isinstance(parametres, ParametresSecurite):
            raise ErreurConfigurationRegulation(
                "parametres doit être une instance de ParametresSecurite."
            )

        self._id_intersection = id_intersection.strip()
        self._parametres = parametres
        paires_en_conflit = _normaliser_conflits(conflits)
        self._phases = _valider_et_trier_phases(
            id_intersection=self._id_intersection,
            phases=phases,
            paires_en_conflit=paires_en_conflit,
        )
        self._index_par_id_phase = {
            phase.id_phase: idx for idx, phase in enumerate(self._phases)
        }
        self._branches_par_phase = {
            phase.id_phase: frozenset(phase.ids_branches) for phase in self._phases
        }
        self._toutes_branches = tuple(
            sorted({b for phase in self._phases for b in phase.ids_branches})
        )

    @property
    def phases(self) -> tuple[Phase, ...]:
        """Retourne les phases ordonnées par `ordre` croissant."""
        return self._phases

    @property
    def parametres(self) -> ParametresSecurite:
        """Retourne les paramètres de sécurité associés à la machine."""
        return self._parametres

    def _valider_duree_vert(self, duree_vert_s: int, nom_param: str) -> int:
        if not _est_entier_strict(duree_vert_s):
            raise ErreurConfigurationRegulation(
                f"{nom_param} doit être un entier (reçu: {duree_vert_s!r})."
            )
        if not (self._parametres.vert_min_s <= duree_vert_s <= self._parametres.vert_max_s):
            raise ErreurConfigurationRegulation(
                f"{nom_param} ({duree_vert_s} s) hors plage autorisée "
                f"[{self._parametres.vert_min_s}, {self._parametres.vert_max_s}]."
            )
        return duree_vert_s

    def _verifier_etat_courant(self, etat: EtatCarrefour) -> int:
        if not isinstance(etat, EtatCarrefour):
            raise ErreurTransitionRegulation(
                "etat doit être une instance de EtatCarrefour."
            )
        if etat.id_intersection != self._id_intersection:
            raise ErreurTransitionRegulation(
                f"État pour l'intersection '{etat.id_intersection}' reçu au lieu de '{self._id_intersection}'."
            )
        idx = self._index_par_id_phase.get(etat.id_phase_courante)
        if idx is None:
            raise ErreurTransitionRegulation(
                f"Phase inconnue '{etat.id_phase_courante}' pour l'intersection '{self._id_intersection}'."
            )
        return idx

    def etat_initial(self, maintenant_s: int, duree_vert_s: int) -> EtatCarrefour:
        """Démarre la phase d'ordre le plus petit en VERT à l'instant `maintenant_s`."""
        if not _est_entier_strict(maintenant_s):
            raise ErreurConfigurationRegulation(
                f"maintenant_s doit être un entier (reçu: {maintenant_s!r})."
            )
        duree = self._valider_duree_vert(duree_vert_s, "duree_vert_s")
        premiere_phase = self._phases[0]
        return EtatCarrefour(
            id_intersection=self._id_intersection,
            id_phase_courante=premiere_phase.id_phase,
            etape=EtatSignal.VERT,
            debut_etape_s=maintenant_s,
            fin_etape_s=maintenant_s + duree,
        )

    def avancer(
        self,
        etat: EtatCarrefour,
        maintenant_s: int,
        duree_vert_suivante_s: int,
    ) -> EtatCarrefour:
        """
        Avance la machine d'au plus une transition si `maintenant_s >= etat.fin_etape_s`.

        `duree_vert_suivante_s` n'est utilisée et validée que lorsqu'un nouveau VERT commence.
        """
        idx_phase = self._verifier_etat_courant(etat)

        if not _est_entier_strict(maintenant_s):
            raise ErreurTransitionRegulation(
                f"maintenant_s doit être un entier (reçu: {maintenant_s!r})."
            )
        if maintenant_s < etat.debut_etape_s:
            raise ErreurTransitionRegulation(
                f"maintenant_s ({maintenant_s}) est antérieur au début de l'étape courante ({etat.debut_etape_s})."
            )

        if maintenant_s < etat.fin_etape_s:
            return etat

        debut_suivant = etat.fin_etape_s

        if etat.etape == EtatSignal.VERT:
            return EtatCarrefour(
                id_intersection=self._id_intersection,
                id_phase_courante=etat.id_phase_courante,
                etape=EtatSignal.JAUNE,
                debut_etape_s=debut_suivant,
                fin_etape_s=debut_suivant + self._parametres.jaune_s,
            )

        if etat.etape == EtatSignal.JAUNE and self._parametres.tout_rouge_s > 0:
            return EtatCarrefour(
                id_intersection=self._id_intersection,
                id_phase_courante=etat.id_phase_courante,
                etape=EtatSignal.TOUT_ROUGE,
                debut_etape_s=debut_suivant,
                fin_etape_s=debut_suivant + self._parametres.tout_rouge_s,
            )

        duree_vert = self._valider_duree_vert(duree_vert_suivante_s, "duree_vert_suivante_s")
        idx_suivante = (idx_phase + 1) % len(self._phases)
        phase_suivante = self._phases[idx_suivante]
        return EtatCarrefour(
            id_intersection=self._id_intersection,
            id_phase_courante=phase_suivante.id_phase,
            etape=EtatSignal.VERT,
            debut_etape_s=debut_suivant,
            fin_etape_s=debut_suivant + duree_vert,
        )

    def signaux(self, etat: EtatCarrefour) -> tuple[SignalBranche, ...]:
        """Retourne l'état réglementaire trié par id_branche de toutes les branches du carrefour."""
        self._verifier_etat_courant(etat)

        if etat.etape == EtatSignal.TOUT_ROUGE:
            branches_actives: frozenset[str] = frozenset()
        else:
            branches_actives = self._branches_par_phase[etat.id_phase_courante]

        return tuple(
            SignalBranche(
                id_branche=id_branche,
                etat=etat.etape if id_branche in branches_actives else EtatSignal.ROUGE,
            )
            for id_branche in self._toutes_branches
        )
