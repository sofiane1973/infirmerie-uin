"""Services de l'infirmerie : règles de gestion et transactions.

Chaque service reçoit un ``DepotAbstrait`` et une ``Horloge`` ; aucun n'importe ``sqlite3``.

"""

import logging
import math
from dataclasses import dataclass
from datetime import date
from typing import Final

from infirmerie.erreurs import (
    DonneeInvalide,
    Introuvable,
    PatientInconnu,
    QuantiteInvalide,
    StockInsuffisant,
)
from infirmerie.horloge import Horloge
from infirmerie.modeles import (
    Alerte,
    Allocation,
    Consultation,
    Delivrance,
    DemandeDelivrance,
    EtatLot,
    IssueConsultation,
    LigneDelivrance,
    LigneHistoriqueDelivrance,
    Lot,
    Medicament,
    MouvementStock,
    NiveauAlerte,
    Orientation,
    Patient,
    PremiersSoins,
    StatutConsultation,
    TypeMouvement,
    lire_peremption,
    stock_disponible,
    stock_total,
)
from infirmerie.stockage import DepotAbstrait

# --- Personne A ---
PAR_PAGE_DEFAUT: Final = 20
JOURS_ALERTE_DEFAUT: Final = 30
logger = logging.getLogger(__name__)
_PATIENT_INCONNU: Final = "Patient inconnu : enregistrez-le d'abord."


@dataclass(frozen=True)
class PagePatients:
    """Une page de résultats de recherche de patients.

    Attributes:
        patients: Les patients de cette page.
        total: Nombre de patients trouvés, toutes pages confondues.
        page: Numéro de la page, à partir de 1.
        par_page: Nombre maximal de patients par page.
    """

    patients: list[Patient]
    total: int
    page: int
    par_page: int

    @property
    def nb_pages(self) -> int:
        """Nombre de pages : au moins une, même sans résultat."""
        return max(1, math.ceil(self.total / self.par_page))


class PatientService:
    """Enregistrement, modification, consultation et recherche des patients."""

    def __init__(self, depot: DepotAbstrait, horloge: Horloge) -> None:
        """Garde le dépôt et l'horloge.

        Args:
            depot: Stockage des données.
            horloge: Source de la date et de l'heure.
        """
        self._depot = depot
        self._horloge = horloge

    def ajouter(self, patient: Patient) -> Patient:
        """Enregistre un nouveau patient.

        Args:
            patient: Patient à enregistrer, encore sans id.

        Returns:
            Le même patient, complété de son id.

        Raises:
            DonneeInvalide: Si le matricule est déjà utilisé ou si les champs sont incohérents.
        """
        with self._depot.transaction():
            if self._depot.trouver_patient_par_matricule(patient.matricule) is not None:
                raise DonneeInvalide(f"Le matricule {patient.matricule} est déjà utilisé.")
            patient.verifier_coherence()
            return self._depot.ajouter_patient(patient)

    def modifier(self, patient: Patient) -> None:
        """Enregistre les nouvelles valeurs d'un patient existant.

        Args:
            patient: Patient modifié, avec son id.

        Raises:
            PatientInconnu: Si le patient n'a pas d'id ou si son id n'existe pas.
            DonneeInvalide: Si le matricule appartient à un autre patient ou si les champs sont
                incohérents.
        """
        with self._depot.transaction():
            if patient.id is None or self._depot.trouver_patient(patient.id) is None:
                raise PatientInconnu(_PATIENT_INCONNU)
            autre = self._depot.trouver_patient_par_matricule(patient.matricule)
            if autre is not None and autre.id != patient.id:
                raise DonneeInvalide(f"Le matricule {patient.matricule} est déjà utilisé.")
            patient.verifier_coherence()
            self._depot.modifier_patient(patient)

    def consulter(self, patient_id: int) -> Patient:
        """Renvoie le patient qui porte cet id.

        Raises:
            PatientInconnu: Si aucun patient ne porte cet id.
        """
        patient = self._depot.trouver_patient(patient_id)
        if patient is None:
            raise PatientInconnu(_PATIENT_INCONNU)
        return patient

    def rechercher(
        self, texte: str = "", page: int = 1, par_page: int = PAR_PAGE_DEFAUT
    ) -> PagePatients:
        """Cherche les patients dont le matricule, le nom ou le prénom contient le texte.

        Args:
            texte: Morceau de matricule, de nom ou de prénom ; vide, il trouve tout le monde.
            page: Numéro de la page voulue ; un numéro inférieur à 1 donne la page 1.
            par_page: Nombre maximal de patients par page.

        Returns:
            La page demandée, avec le nombre total de patients trouvés.

        Raises:
            DonneeInvalide: Si ``par_page`` est inférieur à 1.
        """
        if par_page < 1:
            raise DonneeInvalide("Le nombre de patients par page doit être au moins 1.")
        texte = texte.strip()
        page = max(1, page)
        patients = self._depot.rechercher_patients(texte, par_page, (page - 1) * par_page)
        return PagePatients(patients, self._depot.compter_patients(texte), page, par_page)


class ConsultationService:
    """Enregistrement et consultation des passages à l'infirmerie."""

    def __init__(self, depot: DepotAbstrait, horloge: Horloge) -> None:
        """Garde le dépôt et l'horloge.

        Args:
            depot: Stockage des données.
            horloge: Source de la date et de l'heure de chaque consultation.
        """
        self._depot = depot
        self._horloge = horloge

    def creer(
        self,
        patient_id: int,
        motif: str,
        issue: IssueConsultation,
        agent: str,
        observations: str | None = None,
        detail: PremiersSoins | Orientation | None = None,
    ) -> Consultation:
        """Enregistre une consultation à la date et à l'heure de l'horloge.

        Args:
            patient_id: Patient reçu ; il doit déjà être enregistré (RG01).
            motif: Raison de la venue.
            issue: Médicament, premiers soins ou orientation.
            agent: Nom de l'agent qui reçoit le patient.
            observations: Observations de l'agent, facultatives.
            detail: Premiers soins ou orientation, selon l'issue ; None pour Médicament.

        Returns:
            La consultation enregistrée, complétée de son id.

        Raises:
            PatientInconnu: Si le patient n'existe pas (RG01).
            DonneeInvalide: Si un champ est invalide ou si le détail ne correspond pas à l'issue.
        """
        with self._depot.transaction():
            if self._depot.trouver_patient(patient_id) is None:
                raise PatientInconnu(_PATIENT_INCONNU)
            consultation = Consultation(
                patient_id,
                self._horloge.maintenant(),
                motif,
                issue,
                agent,
                observations=observations,
                detail=detail,
            )
            return self._depot.ajouter_consultation(consultation)

    def consulter(self, consultation_id: int) -> Consultation:
        """Renvoie la consultation qui porte cet id, avec son détail.

        Raises:
            Introuvable: Si aucune consultation ne porte cet id.
        """
        consultation = self._depot.trouver_consultation(consultation_id)
        if consultation is None:
            raise Introuvable("Consultation introuvable.")
        return consultation

    def historique(self, patient_id: int) -> list[Consultation]:
        """Renvoie les consultations d'un patient, la plus récente d'abord.

        Raises:
            PatientInconnu: Si le patient n'existe pas.
        """
        if self._depot.trouver_patient(patient_id) is None:
            raise PatientInconnu(_PATIENT_INCONNU)
        return self._depot.consultations_du_patient(patient_id)

    def entre(self, debut: date, fin: date) -> list[Consultation]:
        """Renvoie les consultations du jour ``debut`` au jour ``fin`` inclus, dans l'ordre.

        Raises:
            DonneeInvalide: Si ``debut`` est après ``fin``.
        """
        if debut > fin:
            raise DonneeInvalide("La date de début doit précéder la date de fin.")
        return self._depot.consultations_entre(debut, fin)


class AlerteService:
    """Détection des lots périmés, des stocks bas et des péremptions proches."""

    def __init__(self, depot: DepotAbstrait, horloge: Horloge) -> None:
        """Garde le dépôt et l'horloge.

        Args:
            depot: Stockage des données.
            horloge: Source de la date du jour, qui décide de ce qui est périmé.
        """
        self._depot = depot
        self._horloge = horloge

    def stocks_bas(self) -> list[Alerte]:
        """Signale chaque médicament dont le stock délivrable est sous son seuil minimal.

        Les lots périmés, en quarantaine, retirés ou vides ne comptent pas dans le stock.

        Returns:
            Une alerte STOCK par médicament concerné, triées par libellé.
        """
        aujourd_hui = self._horloge.aujourd_hui()
        alertes = []
        for medicament in self._depot.lister_medicaments():
            if medicament.id is None:  # un médicament relu depuis la base a toujours un id
                continue
            stock = stock_disponible(self._depot.lots_du_medicament(medicament.id), aujourd_hui)
            if stock < medicament.seuil_minimal:
                pluriel = "s" if stock > 1 else ""
                alertes.append(
                    Alerte(
                        NiveauAlerte.STOCK,
                        medicament.id,
                        medicament.libelle,
                        f"{stock} disponible{pluriel} pour un seuil de {medicament.seuil_minimal}.",
                        quantite=stock,
                    )
                )
        return sorted(alertes, key=lambda alerte: alerte.medicament)

    def lots_proches_peremption(self, jours: int = JOURS_ALERTE_DEFAUT) -> list[Alerte]:
        """Signale les lots encore utilisables qui périment dans les ``jours`` à venir.

        Args:
            jours: Taille de la fenêtre, en jours ; 0 ne signale que les lots qui périment
                aujourd'hui.

        Returns:
            Une alerte DELAI par lot, triées par libellé puis par date de péremption.

        Raises:
            DonneeInvalide: Si ``jours`` est négatif.
        """
        if jours < 0:
            raise DonneeInvalide("Le nombre de jours doit être positif ou nul.")
        aujourd_hui = self._horloge.aujourd_hui()
        libelles = self._libelles()
        alertes = []
        for lot in self._lots_en_stock():
            reste = lot.jours_avant_peremption(aujourd_hui)
            if lot.etat in _ETATS_EN_STOCK and 0 <= reste <= jours:
                alertes.append(
                    _alerte_lot(NiveauAlerte.DELAI, lot, libelles, _message_delai(reste))
                )
        return _trier_par_lot(alertes)

    def lots_perimes(self) -> list[Alerte]:
        """Signale les lots périmés qui contiennent encore des unités et ne sont pas retirés.

        Returns:
            Une alerte PERIME par lot, triées par libellé puis par date de péremption.
        """
        aujourd_hui = self._horloge.aujourd_hui()
        libelles = self._libelles()
        alertes = []
        for lot in self._lots_en_stock():
            if lot.etat != EtatLot.WITHDRAWN and lot.est_perime(aujourd_hui):
                message = f"Date de péremption dépassée ({lot.date_peremption:%d/%m/%Y})."
                alertes.append(_alerte_lot(NiveauAlerte.PERIME, lot, libelles, message))
        return _trier_par_lot(alertes)

    def toutes(self, jours: int = JOURS_ALERTE_DEFAUT) -> list[Alerte]:
        """Renvoie toutes les alertes, de la plus urgente à la moins urgente.

        Args:
            jours: Fenêtre des péremptions proches, en jours.

        Returns:
            Les lots périmés, puis les stocks bas, puis les péremptions proches.

        Raises:
            DonneeInvalide: Si ``jours`` est négatif.
        """
        return self.lots_perimes() + self.stocks_bas() + self.lots_proches_peremption(jours)

    def marquer_perimes(self, agent: str) -> int:
        """Passe à l'état EXPIRED chaque lot périmé encore disponible ou en quarantaine.

        La quantité ne change pas : aucun mouvement de stock n'est écrit. L'agent est noté
        dans le journal.

        Args:
            agent: Nom de l'agent, ou de la tâche automatique, qui lance le marquage.

        Returns:
            Le nombre de lots passés à EXPIRED.
        """
        aujourd_hui = self._horloge.aujourd_hui()
        nombre = 0
        with self._depot.transaction():
            for lot in self._depot.lister_lots():
                if lot.etat in _ETATS_EN_STOCK and lot.est_perime(aujourd_hui):
                    lot.etat = EtatLot.EXPIRED
                    self._depot.mettre_a_jour_lot(lot)
                    nombre += 1
        logger.info("%d lot(s) passé(s) à EXPIRED par %s.", nombre, agent)
        return nombre

    def _lots_en_stock(self) -> list[Lot]:
        """Renvoie les lots dont la quantité restante est positive."""
        return [lot for lot in self._depot.lister_lots() if lot.quantite_restante > 0]

    def _libelles(self) -> dict[int, str]:
        """Renvoie le libellé de chaque médicament, rangé par id : {1: « Paracétamol 500 mg »}."""
        return {m.id: m.libelle for m in self._depot.lister_medicaments() if m.id is not None}


_ETATS_EN_STOCK: Final = (EtatLot.AVAILABLE, EtatLot.QUARANTINE)


def _alerte_lot(niveau: NiveauAlerte, lot: Lot, libelles: dict[int, str], message: str) -> Alerte:
    """Construit l'alerte d'un lot, avec le libellé de son médicament."""
    return Alerte(
        niveau,
        lot.medicament_id,
        libelles[lot.medicament_id],
        message,
        lot_id=lot.id,
        numero_lot=lot.numero_lot,
        date_peremption=lot.date_peremption,
        quantite=lot.quantite_restante,
    )


def _message_delai(jours: int) -> str:
    """« Expire aujourd'hui. », « Expire demain. » ou « Expire dans 17 jours. »."""
    if jours == 0:
        return "Expire aujourd'hui."
    if jours == 1:
        return "Expire demain."
    return f"Expire dans {jours} jours."


def _trier_par_lot(alertes: list[Alerte]) -> list[Alerte]:
    """Trie des alertes de lots par libellé du médicament, puis par date de péremption."""
    return sorted(alertes, key=lambda alerte: (alerte.medicament, alerte.date_peremption))


@dataclass(frozen=True)
class Registre:
    """Tous les services de l'application, construits sur le même dépôt et la même horloge.

    Le champ delivrances (DelivranceService) est ajouté par B dans feat/delivrance
    (contrat v1.2).

    Attributes:
        horloge: Horloge partagée par les services.
        patients: Service des patients.
        consultations: Service des consultations.
        catalogue: Service des médicaments et des lots.
        delivrances: Service des délivrances.
        alertes: Service des alertes.
    """

    horloge: Horloge
    patients: PatientService
    consultations: ConsultationService
    catalogue: CatalogueService
    delivrances: DelivranceService
    alertes: AlerteService


def creer_registre(depot: DepotAbstrait, horloge: Horloge) -> Registre:
    """Construit tous les services sur le même dépôt et la même horloge.

    Args:
        depot: Dépôt partagé par les services.
        horloge: Horloge partagée par les services.

    Returns:
        Le registre des services.
    """
    return Registre(
        horloge=horloge,
        patients=PatientService(depot, horloge),
        consultations=ConsultationService(depot, horloge),
        catalogue=CatalogueService(depot, horloge),
        delivrances=DelivranceService(depot, horloge),
        alertes=AlerteService(depot, horloge),
    )


# --- Personne B ---


def _meme_medicament(premier: Medicament, second: Medicament) -> bool:
    """Dit si deux médicaments ont le même nom, la même forme et le même dosage."""
    return (
        premier.nom.casefold() == second.nom.casefold()
        and premier.forme.casefold() == second.forme.casefold()
        and premier.dosage.valeur == second.dosage.valeur
        and premier.dosage.unite == second.dosage.unite
    )


class CatalogueService:
    """Catalogue des médicaments et réception des lots."""

    def __init__(self, depot: DepotAbstrait, horloge: Horloge) -> None:
        """Garde le dépôt et l'horloge.

        Args:
            depot: Accès à la base.
            horloge: Source de la date du jour.
        """
        self._depot = depot
        self._horloge = horloge

    def ajouter_medicament(self, medicament: Medicament) -> Medicament:
        """Ajoute un médicament au catalogue.

        Raises:
            DonneeInvalide: Si le même médicament existe déjà.
        """
        with self._depot.transaction():
            for existant in self._depot.lister_medicaments():
                if _meme_medicament(existant, medicament):
                    raise DonneeInvalide(f"Ce médicament existe déjà : {medicament.libelle}.")
            return self._depot.ajouter_medicament(medicament)

    def modifier_medicament(self, medicament: Medicament) -> None:
        """Modifie un médicament du catalogue.

        Raises:
            Introuvable: Si le médicament n'a pas encore d'identifiant.
            DonneeInvalide: Si la modification crée un doublon.
        """
        if medicament.id is None:
            raise Introuvable("Médicament introuvable.")
        with self._depot.transaction():
            for existant in self._depot.lister_medicaments():
                if existant.id != medicament.id and _meme_medicament(existant, medicament):
                    raise DonneeInvalide(f"Ce médicament existe déjà : {medicament.libelle}.")
            self._depot.modifier_medicament(medicament)

    def consulter(self, medicament_id: int) -> Medicament:
        """Renvoie un médicament.

        Raises:
            Introuvable: Si l'identifiant n'existe pas.
        """
        medicament = self._depot.trouver_medicament(medicament_id)
        if medicament is None:
            raise Introuvable("Médicament introuvable.")
        return medicament

    def lister(self) -> list[Medicament]:
        """Renvoie tous les médicaments, triés par nom."""
        return self._depot.lister_medicaments()

    def rechercher(self, texte: str) -> list[Medicament]:
        """Renvoie les médicaments dont le nom contient le texte."""
        return self._depot.rechercher_medicaments(texte)

    def lots(self, medicament_id: int) -> list[Lot]:
        """Renvoie les lots d'un médicament, du plus proche de la péremption au plus loin."""
        self.consulter(medicament_id)
        return self._depot.lots_du_medicament(medicament_id)

    def stock_disponible(self, medicament_id: int) -> int:
        """Renvoie le stock délivrable d'un médicament, lots périmés exclus."""
        return stock_disponible(self.lots(medicament_id), self._horloge.aujourd_hui())

    def stock_total(self, medicament_id: int) -> int:
        """Renvoie le stock total d'un médicament, lots périmés compris."""
        return stock_total(self.lots(medicament_id))

    def recevoir_lot(
        self,
        medicament_id: int,
        numero_lot: str,
        nb_conditionnements: int,
        peremption: str,
        agent: str,
    ) -> Lot:
        """Reçoit un lot en stock et trace le mouvement de réception.

        Args:
            medicament_id: Médicament reçu.
            numero_lot: Numéro du lot, tel qu'imprimé sur la boîte.
            nb_conditionnements: Nombre de conditionnements reçus (plaquettes, flacons...).
            peremption: Péremption au format MM/AAAA.
            agent: Nom de l'agent qui reçoit.

        Returns:
            Le lot enregistré, complété de son id.

        Raises:
            QuantiteInvalide: Si le nombre de conditionnements n'est pas positif.
            DonneeInvalide: Si la péremption est mal écrite ou si le numéro existe déjà.
            Introuvable: Si le médicament n'existe pas.
        """
        if nb_conditionnements <= 0:
            raise QuantiteInvalide("La quantité doit être un entier positif.")
        date_peremption = lire_peremption(peremption)
        numero = numero_lot.strip()
        with self._depot.transaction():
            medicament = self.consulter(medicament_id)
            for lot_existant in self._depot.lots_du_medicament(medicament_id):
                if lot_existant.numero_lot == numero:
                    raise DonneeInvalide(f"Le lot {numero} existe déjà pour ce médicament.")
            if medicament.conditionnement is None:
                quantite = nb_conditionnements
            else:
                quantite = nb_conditionnements * medicament.conditionnement.unites
            aujourd_hui = self._horloge.aujourd_hui()
            lot = self._depot.ajouter_lot(
                Lot(medicament_id, numero, quantite, aujourd_hui, date_peremption)
            )
            assert lot.id is not None
            self._depot.enregistrer_mouvement(
                MouvementStock(
                    lot_id=lot.id,
                    type_mouvement=TypeMouvement.RECEPTION,
                    quantite=quantite,
                    quantite_avant=0,
                    quantite_apres=quantite,
                    horodatage=self._horloge.maintenant(),
                    agent=agent,
                    reference=f"REC-{lot.id}",
                )
            )
            return lot


def allouer_fefo(lots: list[Lot], quantite: int, aujourd_hui: date) -> list[Allocation]:
    """Répartit une quantité sur les lots, le plus proche de la péremption d'abord.

    Fonction pure : elle ne lit pas la base et ne modifie aucun lot.

    Args:
        lots: Les lots du médicament, dans n'importe quel ordre.
        quantite: Quantité demandée, en unités de référence.
        aujourd_hui: Date du jour.

    Returns:
        Les prélèvements prévus, dans l'ordre où il faut les faire.

    Raises:
        QuantiteInvalide: Si la quantité n'est pas un entier positif (RG02).
        StockInsuffisant: Si les lots délivrables ne suffisent pas (RG03).
    """
    if quantite <= 0:
        raise QuantiteInvalide("La quantité doit être un entier positif.")
    delivrables = [lot for lot in lots if lot.est_delivrable(aujourd_hui)]
    delivrables.sort(key=lambda lot: (lot.date_peremption, lot.date_reception, lot.id or 0))
    disponible = sum(lot.quantite_restante for lot in delivrables)
    if disponible < quantite:
        raise StockInsuffisant(
            f"Stock insuffisant : {disponible} disponibles, {quantite} demandés."
        )
    allocations: list[Allocation] = []
    reste = quantite
    for lot in delivrables:
        if reste <= 0:
            break
        pris = min(lot.quantite_restante, reste)
        allocations.append(Allocation(lot, pris))
        reste -= pris
    return allocations


class DelivranceService:
    """Délivrance de médicaments : aperçu FEFO, délivrance atomique, historique."""

    def __init__(self, depot: DepotAbstrait, horloge: Horloge) -> None:
        """Garde le dépôt et l'horloge.

        Args:
            depot: Accès à la base.
            horloge: Source de la date et de l'heure.
        """
        self._depot = depot
        self._horloge = horloge

    def _planifier(
        self, demandes: list[DemandeDelivrance], aujourd_hui: date
    ) -> list[tuple[Medicament, list[Allocation]]]:
        if not demandes:
            raise DonneeInvalide("Aucun médicament demandé.")
        identifiants = [demande.medicament_id for demande in demandes]
        if len(set(identifiants)) != len(identifiants):
            raise DonneeInvalide("Un même médicament est demandé deux fois.")
        plan: list[tuple[Medicament, list[Allocation]]] = []
        for demande in demandes:
            medicament = self._depot.trouver_medicament(demande.medicament_id)
            if medicament is None:
                raise Introuvable("Médicament introuvable.")
            lots = self._depot.lots_delivrables(demande.medicament_id, aujourd_hui)
            plan.append((medicament, allouer_fefo(lots, demande.quantite, aujourd_hui)))
        return plan

    def apercu(self, demandes: list[DemandeDelivrance]) -> list[Allocation]:
        """Calcule, sans rien écrire, ce que la délivrance prélèverait."""
        plan = self._planifier(demandes, self._horloge.aujourd_hui())
        return [allocation for _, allocations in plan for allocation in allocations]

    def pour_consultation(self, consultation_id: int) -> list[Delivrance]:
        """Renvoie les délivrances d'une consultation.

        Raises:
            Introuvable: Si la consultation n'existe pas.
        """
        if self._depot.trouver_consultation(consultation_id) is None:
            raise Introuvable("Consultation introuvable.")
        return self._depot.delivrances_de_la_consultation(consultation_id)

    def lignes_entre(self, debut: date, fin: date) -> list[LigneHistoriqueDelivrance]:
        """Renvoie les lignes délivrées entre deux dates incluses.

        Raises:
            DonneeInvalide: Si la date de début suit la date de fin.
        """
        if debut > fin:
            raise DonneeInvalide("La date de début doit précéder la date de fin.")
        return self._depot.lignes_delivrance_entre(debut, fin)

    def delivrer(
        self, consultation_id: int, demandes: list[DemandeDelivrance], agent: str
    ) -> Delivrance:
        """Délivre des médicaments pour une consultation, en tout ou rien (RG07).

        Raises:
            Introuvable: Si la consultation ou un médicament n'existe pas.
            DonneeInvalide: Si la consultation est annulée ou orientée, ou si la demande est vide.
            StockInsuffisant: Si le stock d'un médicament ne suffit pas.
        """
        maintenant = self._horloge.maintenant()
        aujourd_hui = self._horloge.aujourd_hui()
        with self._depot.transaction():
            consultation = self._depot.trouver_consultation(consultation_id)
            if consultation is None:
                raise Introuvable("Consultation introuvable.")
            if consultation.statut == StatutConsultation.ANNULEE:
                raise DonneeInvalide("Cette consultation est annulée.")
            if consultation.issue == IssueConsultation.ORIENTATION:
                raise DonneeInvalide("Une orientation ne donne lieu à aucune délivrance.")
            plan = self._planifier(demandes, aujourd_hui)
            delivrance = Delivrance(consultation_id, maintenant, agent)
            sorties: list[tuple[Lot, int, int]] = []
            for medicament, allocations in plan:
                for allocation in allocations:
                    lot = allocation.lot
                    assert medicament.id is not None
                    assert lot.id is not None
                    avant = lot.quantite_restante
                    lot.prelever(allocation.quantite)
                    self._depot.mettre_a_jour_lot(lot)
                    delivrance.lignes.append(
                        LigneDelivrance(
                            medicament.id,
                            lot.id,
                            lot.numero_lot,
                            medicament.nom,
                            medicament.dosage.libelle,
                            allocation.quantite,
                            medicament.unite_reference,
                        )
                    )
                    sorties.append((lot, avant, allocation.quantite))
            delivrance = self._depot.ajouter_delivrance(delivrance)
            for lot, avant, quantite in sorties:
                assert lot.id is not None
                self._depot.enregistrer_mouvement(
                    MouvementStock(
                        lot.id,
                        TypeMouvement.DELIVRANCE,
                        -quantite,
                        avant,
                        avant - quantite,
                        maintenant,
                        agent,
                        reference=f"DEL-{delivrance.id}",
                    )
                )
            return delivrance
