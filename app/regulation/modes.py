"""Superviseur de bascule déterministe entre mode CLASSIQUE et mode ADAPTATIF."""

from __future__ import annotations

from app.regulation.entities import (
    EtatModes,
    ModeFonctionnement,
    ParametresModes,
    RaisonBascule,
    SanteEntrees,
)
from app.regulation.exceptions import ErreurConfigurationRegulation


class SuperviseurModes:
    """
    Gère l'état du mode de régulation (CLASSIQUE / ADAPTATIF) avec repli immédiat
    et retour conditionnel après `cycles_valides_requis` fins de cycle saines consécutives.
    """

    def __init__(self, parametres: ParametresModes) -> None:
        if not isinstance(parametres, ParametresModes):
            raise ErreurConfigurationRegulation(
                "parametres doit être une instance de ParametresModes."
            )
        self._parametres = parametres

    @property
    def parametres(self) -> ParametresModes:
        """Retourne les paramètres de surveillance des modes."""
        return self._parametres

    def etat_initial(self) -> EtatModes:
        """Retourne l'état initial réglementaire au démarrage (CLASSIQUE, sans raison, 0 cycle)."""
        return EtatModes(
            mode=ModeFonctionnement.CLASSIQUE,
            raison=None,
            cycles_valides=0,
        )

    def diagnostiquer(
        self,
        sante: SanteEntrees,
        demande_classique: bool,
    ) -> RaisonBascule | None:
        """
        Diagnostique les entrées selon l'ordre strict de priorité des raisons de repli.

        Retourne None si toutes les entrées sont saines et aucune bascule manuelle n'est demandée.
        """
        if not isinstance(sante, SanteEntrees):
            raise ErreurConfigurationRegulation(
                "sante doit être une instance de SanteEntrees."
            )
        if not isinstance(demande_classique, bool):
            raise ErreurConfigurationRegulation(
                f"demande_classique doit être un booléen (reçu: {demande_classique!r})."
            )

        if demande_classique:
            return RaisonBascule.DEMANDE_OPERATEUR
        if not sante.calcul_operationnel:
            return RaisonBascule.PANNE_CALCUL
        if sante.age_mesure_s is None:
            return RaisonBascule.MESURE_ABSENTE
        if not sante.mesure_valide:
            return RaisonBascule.MESURE_INVALIDE
        if sante.age_mesure_s > self._parametres.age_max_mesure_s:
            return RaisonBascule.MESURE_PERIMEE
        return None

    def evaluer(
        self,
        etat: EtatModes,
        sante: SanteEntrees,
        demande_classique: bool,
        fin_de_cycle: bool,
    ) -> EtatModes:
        """
        Calcule le nouvel EtatModes à partir de l'état courant, de la santé des entrées,
        d'une éventuelle demande opérateur et du signal de fin de cycle.
        """
        if not isinstance(etat, EtatModes):
            raise ErreurConfigurationRegulation(
                "etat doit être une instance de EtatModes."
            )
        if not isinstance(fin_de_cycle, bool):
            raise ErreurConfigurationRegulation(
                f"fin_de_cycle doit être un booléen (reçu: {fin_de_cycle!r})."
            )

        raison = self.diagnostiquer(sante, demande_classique)
        if raison is not None:
            return EtatModes(
                mode=ModeFonctionnement.CLASSIQUE,
                raison=raison,
                cycles_valides=0,
            )

        if etat.mode == ModeFonctionnement.ADAPTATIF:
            return etat

        if not fin_de_cycle:
            return EtatModes(
                mode=ModeFonctionnement.CLASSIQUE,
                raison=etat.raison,
                cycles_valides=etat.cycles_valides,
            )

        nouveau = etat.cycles_valides + 1
        if nouveau >= self._parametres.cycles_valides_requis:
            return EtatModes(
                mode=ModeFonctionnement.ADAPTATIF,
                raison=None,
                cycles_valides=0,
            )

        return EtatModes(
            mode=ModeFonctionnement.CLASSIQUE,
            raison=etat.raison,
            cycles_valides=nouveau,
        )
