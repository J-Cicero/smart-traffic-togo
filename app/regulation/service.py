"""Contrôleur de carrefour : orchestrateur pur du module regulation."""

from __future__ import annotations

from app.intersection.entities import ConflitBranches, Phase
from app.regulation.entities import (
    DecisionRegulation,
    DureePlanPhase,
    EtatControleur,
    EtatModes,
    EtatSignal,
    ModeFonctionnement,
    MotifBornage,
    ParametresModes,
    ParametresSecurite,
    PlanClassique,
    RaisonBascule,
    SanteEntrees,
    SignalBranche,
    SourceDuree,
)
from app.regulation.exceptions import (
    ErreurConfigurationRegulation,
    ErreurPropositionInvalide,
)
from app.regulation.machine_etats import MachineEtats
from app.regulation.modes import SuperviseurModes
from app.regulation.plan_classique import ExecutionPlanClassique
from app.regulation.securite import ControleSecurite


class ControleurCarrefour:
    """
    Orchestre la machine à états, le contrôle de sécurité, le plan classique
    et le superviseur de modes sans effet de bord ni dépendance externe.
    """

    def __init__(
        self,
        id_intersection: str,
        phases: tuple[Phase, ...],
        conflits: tuple[ConflitBranches, ...],
        parametres_securite: ParametresSecurite,
        plan: PlanClassique,
        durees: tuple[DureePlanPhase, ...],
        parametres_modes: ParametresModes,
    ) -> None:
        if not isinstance(id_intersection, str) or not id_intersection.strip():
            raise ErreurConfigurationRegulation(
                "id_intersection doit être une chaîne non vide."
            )
        if not isinstance(plan, PlanClassique):
            raise ErreurConfigurationRegulation(
                "plan doit être une instance de PlanClassique."
            )
        id_inter = id_intersection.strip()
        if plan.id_intersection.strip() != id_inter:
            raise ErreurConfigurationRegulation(
                f"Le plan '{plan.id_plan}' appartient à '{plan.id_intersection}' "
                f"au lieu de '{id_inter}'."
            )

        self._id_intersection = id_inter
        self._machine = MachineEtats(id_inter, phases, conflits, parametres_securite)
        self._controle = ControleSecurite(parametres_securite, conflits)
        self._plan = ExecutionPlanClassique(plan, durees, phases, parametres_securite)
        self._superviseur = SuperviseurModes(parametres_modes)

    def demarrer(self, maintenant_s: int) -> tuple[EtatControleur, DecisionRegulation]:
        """Initialise le carrefour en mode CLASSIQUE sur la première phase en VERT."""
        etat_modes = self._superviseur.etat_initial()
        duree_initiale = self._plan.duree_vert_initiale_s()
        etat_carrefour = self._machine.etat_initial(maintenant_s, duree_initiale)
        decision = DecisionRegulation(
            id_intersection=self._id_intersection,
            id_phase=self._plan.id_phase_initiale(),
            instant_s=maintenant_s,
            mode=ModeFonctionnement.CLASSIQUE,
            source=SourceDuree.PLAN_CLASSIQUE,
            duree_appliquee_s=duree_initiale,
            motif_bornage=MotifBornage.AUCUN,
            raison_classique=None,
        )
        return EtatControleur(etat_carrefour=etat_carrefour, etat_modes=etat_modes), decision

    def avancer(
        self,
        etat: EtatControleur,
        maintenant_s: int,
        sante: SanteEntrees,
        proposition_s: object = None,
        demande_classique: bool = False,
    ) -> tuple[EtatControleur, DecisionRegulation | None]:
        """
        Fait avancer le carrefour d'au plus une transition et évalue le superviseur de modes.

        Retourne `(nouvel_etat, decision)` où `decision` n'est produite qu'au démarrage d'un VERT.
        """
        if not isinstance(etat, EtatControleur):
            raise ErreurConfigurationRegulation(
                "etat doit être une instance de EtatControleur."
            )
        if not isinstance(sante, SanteEntrees):
            raise ErreurConfigurationRegulation(
                "sante doit être une instance de SanteEntrees."
            )
        if not isinstance(demande_classique, bool):
            raise ErreurConfigurationRegulation(
                f"demande_classique doit être un booléen (reçu: {demande_classique!r})."
            )

        duree_plan = self._plan.duree_vert_suivante_s(etat.etat_carrefour.id_phase_courante)
        essai = self._machine.avancer(etat.etat_carrefour, maintenant_s, duree_plan)
        nouveau_vert = (
            essai.etape == EtatSignal.VERT
            and etat.etat_carrefour.etape != EtatSignal.VERT
        )
        fin_de_cycle = (
            nouveau_vert and essai.id_phase_courante == self._plan.id_phase_initiale()
        )
        modes = self._superviseur.evaluer(
            etat.etat_modes,
            sante,
            demande_classique,
            fin_de_cycle,
        )

        if not nouveau_vert:
            return EtatControleur(etat_carrefour=essai, etat_modes=modes), None

        if modes.mode == ModeFonctionnement.CLASSIQUE:
            duree = duree_plan
            source = SourceDuree.PLAN_CLASSIQUE
            motif = MotifBornage.AUCUN
        else:
            try:
                resultat_bornage = self._controle.borner_duree(proposition_s)
            except ErreurPropositionInvalide:
                modes = EtatModes(
                    mode=ModeFonctionnement.CLASSIQUE,
                    raison=RaisonBascule.PANNE_CALCUL,
                    cycles_valides=0,
                )
                duree = duree_plan
                source = SourceDuree.PLAN_CLASSIQUE
                motif = MotifBornage.AUCUN
            else:
                duree = resultat_bornage.duree_appliquee_s
                source = SourceDuree.PROPOSITION
                motif = resultat_bornage.motif

        final = self._machine.avancer(etat.etat_carrefour, maintenant_s, duree)
        decision = DecisionRegulation(
            id_intersection=self._id_intersection,
            id_phase=final.id_phase_courante,
            instant_s=maintenant_s,
            mode=modes.mode,
            source=source,
            duree_appliquee_s=duree,
            motif_bornage=motif,
            raison_classique=(
                modes.raison if modes.mode == ModeFonctionnement.CLASSIQUE else None
            ),
        )
        return EtatControleur(etat_carrefour=final, etat_modes=modes), decision

    def signaux(self, etat: EtatControleur) -> tuple[SignalBranche, ...]:
        """Retourne l'état réglementaire des signaux de chaque branche."""
        if not isinstance(etat, EtatControleur):
            raise ErreurConfigurationRegulation(
                "etat doit être une instance de EtatControleur."
            )
        return self._machine.signaux(etat.etat_carrefour)
