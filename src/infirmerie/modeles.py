"""Modèle de domaine de l'infirmerie : entités, objets valeur et règles de validation.

Ce module n'importe ni ``sqlite3``, ni ``textual``, ni ``stockage``, ni ``services``.
"""

import calendar
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import StrEnum
from typing import Final

from infirmerie.erreurs import DonneeInvalide, MotifRequis, QuantiteInvalide, StockInsuffisant

# --- Personne A ---
NIVEAUX: Final = ("L1", "L2", "L3", "M1", "M2")
MATRICULE_FORMAT: Final = r"^[A-Z]{3}-\d{7}$"
PREFIXE_PERSONNEL: Final = "PER"
NOM_LONGUEUR_MAX: Final = 60
MOTIF_LONGUEUR_MAX: Final = 200


def code_filiere(filiere: str) -> str:
    """Renvoie le code de trois lettres d'une filière : « Économie » donne « ECO ».

    Les accents, les espaces, les apostrophes et les chiffres sont ignorés.

    Args:
        filiere: Nom de la filière, par exemple « Informatique » ou « Génie civil ».

    Returns:
        Les trois premières lettres, sans accents et en majuscules.

    Raises:
        DonneeInvalide: Si la filière a moins de trois lettres ou si son code est PER,
            réservé au personnel.
    """
    texte = unicodedata.normalize("NFD", filiere)
    lettres = [c for c in texte if c.isalpha() and not unicodedata.combining(c)]
    if len(lettres) < 3:
        raise DonneeInvalide("La filière doit contenir au moins trois lettres.")
    code = "".join(lettres[:3]).upper()
    if code == PREFIXE_PERSONNEL:
        raise DonneeInvalide(
            "Le code PER est réservé au personnel : choisissez un autre nom de filière."
        )
    return code


class StatutPatient(StrEnum):
    """Statut d'un patient : un patient inactif reste consultable."""

    ACTIF = "ACTIF"
    INACTIF = "INACTIF"


class CategoriePatient(StrEnum):
    """Catégorie d'un patient : étudiant, ou membre du personnel (enseignant, vigile...)."""

    ETUDIANT = "ETUDIANT"
    PERSONNEL = "PERSONNEL"


def _texte_facultatif(valeur: str | None) -> str | None:
    """Retire les espaces autour d'un texte facultatif ; un texte vide devient None."""
    if valeur is None:
        return None
    return valeur.strip() or None


class Patient:
    """Patient de l'infirmerie : étudiant ou membre du personnel de l'UIN.

    Chaque champ est une propriété validée : la validation s'applique à la création comme à
    chaque modification. Les règles entre champs sont contrôlées par ``verifier_coherence``.
    """

    def __init__(
        self,
        matricule: str,
        nom: str,
        prenom: str,
        categorie: CategoriePatient,
        filiere: str | None = None,
        niveau: str | None = None,
        fonction: str | None = None,
        statut: StatutPatient = StatutPatient.ACTIF,
        telephone: str | None = None,
        contact_urgence: str | None = None,
        informations: str | None = None,
        id: int | None = None,
    ) -> None:
        """Crée un patient : chaque champ passe par sa propriété, puis la cohérence est vérifiée.

        Raises:
            DonneeInvalide: Si un champ est invalide ou si les champs sont incohérents.
        """
        self.matricule = matricule
        self.nom = nom
        self.prenom = prenom
        self.categorie = categorie
        self.filiere = filiere
        self.niveau = niveau
        self.fonction = fonction
        self.statut = statut
        self.telephone = telephone
        self.contact_urgence = contact_urgence
        self.informations = informations
        self.id = id
        self.verifier_coherence()

    @property
    def matricule(self) -> str:
        """Matricule en majuscules : « INF-2304096 » ou « PER-2304011 »."""
        return self._matricule

    @matricule.setter
    def matricule(self, valeur: str) -> None:
        valeur = valeur.strip().upper()
        if not re.fullmatch(MATRICULE_FORMAT, valeur):
            raise DonneeInvalide(
                "Matricule invalide : trois lettres, un tiret et sept chiffres (INF-2304096)."
            )
        self._matricule = valeur

    @property
    def nom(self) -> str:
        """Nom de famille du patient."""
        return self._nom

    @nom.setter
    def nom(self, valeur: str) -> None:
        valeur = valeur.strip()
        if not valeur or len(valeur) > NOM_LONGUEUR_MAX:
            raise DonneeInvalide("Le nom est obligatoire (60 caractères au plus).")
        self._nom = valeur

    @property
    def prenom(self) -> str:
        """Prénom du patient."""
        return self._prenom

    @prenom.setter
    def prenom(self, valeur: str) -> None:
        valeur = valeur.strip()
        if not valeur or len(valeur) > NOM_LONGUEUR_MAX:
            raise DonneeInvalide("Le prénom est obligatoire (60 caractères au plus).")
        self._prenom = valeur

    @property
    def categorie(self) -> CategoriePatient:
        """Étudiant ou membre du personnel."""
        return self._categorie

    @categorie.setter
    def categorie(self, valeur: CategoriePatient) -> None:
        if not isinstance(valeur, CategoriePatient):
            raise DonneeInvalide("Catégorie de patient inconnue.")
        self._categorie = valeur

    @property
    def filiere(self) -> str | None:
        """Filière d'un étudiant (« Informatique »), None pour le personnel."""
        return self._filiere

    @filiere.setter
    def filiere(self, valeur: str | None) -> None:
        valeur = _texte_facultatif(valeur)
        if valeur is not None and len(valeur) > NOM_LONGUEUR_MAX:
            raise DonneeInvalide("La filière ne doit pas dépasser 60 caractères.")
        self._filiere = valeur

    @property
    def niveau(self) -> str | None:
        """Niveau d'un étudiant (« L2 »), None pour le personnel."""
        return self._niveau

    @niveau.setter
    def niveau(self, valeur: str | None) -> None:
        valeur = _texte_facultatif(valeur)
        if valeur is not None:
            valeur = valeur.upper()
            if valeur not in NIVEAUX:
                raise DonneeInvalide(
                    f"Niveau inconnu : {valeur}. Niveaux possibles : {', '.join(NIVEAUX)}."
                )
        self._niveau = valeur

    @property
    def fonction(self) -> str | None:
        """Fonction d'un membre du personnel (« Vigile »), None pour un étudiant."""
        return self._fonction

    @fonction.setter
    def fonction(self, valeur: str | None) -> None:
        valeur = _texte_facultatif(valeur)
        if valeur is not None and len(valeur) > NOM_LONGUEUR_MAX:
            raise DonneeInvalide("La fonction ne doit pas dépasser 60 caractères.")
        self._fonction = valeur

    @property
    def statut(self) -> StatutPatient:
        """Actif ou inactif."""
        return self._statut

    @statut.setter
    def statut(self, valeur: StatutPatient) -> None:
        if not isinstance(valeur, StatutPatient):
            raise DonneeInvalide("Statut de patient inconnu.")
        self._statut = valeur

    @property
    def telephone(self) -> str | None:
        """Numéro de téléphone, facultatif."""
        return self._telephone

    @telephone.setter
    def telephone(self, valeur: str | None) -> None:
        self._telephone = _texte_facultatif(valeur)

    @property
    def contact_urgence(self) -> str | None:
        """Personne à prévenir en cas d'urgence, facultatif."""
        return self._contact_urgence

    @contact_urgence.setter
    def contact_urgence(self, valeur: str | None) -> None:
        self._contact_urgence = _texte_facultatif(valeur)

    @property
    def informations(self) -> str | None:
        """Informations médicales utiles (allergies...), facultatif."""
        return self._informations

    @informations.setter
    def informations(self, valeur: str | None) -> None:
        self._informations = _texte_facultatif(valeur)

    @property
    def nom_complet(self) -> str:
        """Prénom puis nom : « Amina Ibrahim »."""
        return f"{self.prenom} {self.nom}"

    @property
    def rattachement(self) -> str:
        """« Informatique L2 » pour un étudiant, « Vigile » pour le personnel."""
        if self.categorie == CategoriePatient.PERSONNEL:
            return self.fonction or ""
        return f"{self.filiere} {self.niveau}"

    def verifier_coherence(self) -> None:
        """Vérifie les règles entre champs selon la catégorie du patient.

        Un étudiant a une filière et un niveau, pas de fonction, et un matricule qui commence
        par le code de sa filière. Un membre du personnel a une fonction, ni filière ni niveau,
        et un matricule qui commence par PER-.

        Raises:
            DonneeInvalide: Si l'une de ces règles n'est pas respectée.
        """
        prefixe = self.matricule.split("-")[0]
        if self.categorie == CategoriePatient.ETUDIANT:
            if self.filiere is None or self.niveau is None:
                raise DonneeInvalide("La filière et le niveau sont obligatoires pour un étudiant.")
            if self.fonction is not None:
                raise DonneeInvalide("Un étudiant n'a pas de fonction.")
            code = code_filiere(self.filiere)
            if prefixe != code:
                raise DonneeInvalide(
                    f"Le matricule d'un étudiant en {self.filiere} doit commencer par {code}-."
                )
            return
        if self.fonction is None:
            raise DonneeInvalide("La fonction est obligatoire pour un membre du personnel.")
        if self.filiere is not None or self.niveau is not None:
            raise DonneeInvalide("Un membre du personnel n'a ni filière ni niveau.")
        if prefixe != PREFIXE_PERSONNEL:
            raise DonneeInvalide("Le matricule d'un membre du personnel doit commencer par PER-.")


class IssueConsultation(StrEnum):
    """Issue d'une consultation : médicament délivré, premiers soins ou orientation."""

    MEDICAMENT = "MEDICAMENT"
    PREMIERS_SOINS = "PREMIERS_SOINS"
    ORIENTATION = "ORIENTATION"


class StatutConsultation(StrEnum):
    """Statut d'une consultation : une consultation annulée reste dans l'historique."""

    ACTIVE = "ACTIVE"
    ANNULEE = "ANNULEE"


@dataclass(frozen=True)
class PremiersSoins:
    """Détail d'une consultation Premiers soins : les soins donnés sur place."""

    description: str

    def __post_init__(self) -> None:
        """Retire les espaces autour de la description et refuse une description vide.

        Raises:
            DonneeInvalide: Si la description est vide.
        """
        description = self.description.strip()
        if not description:
            raise DonneeInvalide("Décrivez les premiers soins donnés.")
        object.__setattr__(self, "description", description)


@dataclass(frozen=True)
class Orientation:
    """Détail d'une consultation Orientation : l'établissement où le patient est envoyé."""

    etablissement: str
    date_orientation: date | None = None
    consigne: str | None = None

    def __post_init__(self) -> None:
        """Retire les espaces autour des textes et refuse un établissement vide (RG18).

        Raises:
            DonneeInvalide: Si l'établissement est vide.
        """
        etablissement = self.etablissement.strip()
        if not etablissement:
            raise DonneeInvalide("Indiquez l'établissement d'orientation.")
        object.__setattr__(self, "etablissement", etablissement)
        object.__setattr__(self, "consigne", _texte_facultatif(self.consigne))


class Consultation:
    """Passage d'un patient à l'infirmerie : motif, issue et détail de l'issue.

    L'issue et son détail ne changent plus après la création : ce sont des propriétés en
    lecture seule. Le motif, l'agent et les observations sont des propriétés validées.
    """

    def __init__(
        self,
        patient_id: int,
        date_heure: datetime,
        motif: str,
        issue: IssueConsultation,
        agent: str,
        observations: str | None = None,
        detail: PremiersSoins | Orientation | None = None,
        statut: StatutConsultation = StatutConsultation.ACTIVE,
        motif_annulation: str | None = None,
        id: int | None = None,
    ) -> None:
        """Crée une consultation et vérifie que le détail correspond à l'issue.

        Raises:
            DonneeInvalide: Si un champ est invalide ou si le détail ne correspond pas à l'issue.
            MotifRequis: Si la consultation est annulée sans motif d'annulation.
        """
        self.patient_id = patient_id
        self.date_heure = date_heure
        self.motif = motif
        self.agent = agent
        self.observations = observations
        self._issue = issue
        self._detail = detail
        self._verifier_detail()
        self.statut = statut
        self.motif_annulation = _texte_facultatif(motif_annulation)
        if statut == StatutConsultation.ANNULEE and self.motif_annulation is None:
            raise MotifRequis("Une consultation annulée doit avoir un motif d'annulation.")
        self.id = id

    def _verifier_detail(self) -> None:
        """Vérifie l'accord entre l'issue et son détail."""
        if not isinstance(self._issue, IssueConsultation):
            raise DonneeInvalide("Issue de consultation inconnue.")
        if self._issue == IssueConsultation.MEDICAMENT and self._detail is not None:
            raise DonneeInvalide("Une consultation Médicament n'a pas de détail d'issue.")
        if self._issue == IssueConsultation.PREMIERS_SOINS and not isinstance(
            self._detail, PremiersSoins
        ):
            raise DonneeInvalide("Décrivez les premiers soins donnés.")
        if self._issue == IssueConsultation.ORIENTATION and not isinstance(
            self._detail, Orientation
        ):
            raise DonneeInvalide("Indiquez l'établissement d'orientation.")

    @property
    def issue(self) -> IssueConsultation:
        """Médicament, premiers soins ou orientation."""
        return self._issue

    @property
    def detail(self) -> PremiersSoins | Orientation | None:
        """Premiers soins ou orientation ; None pour une consultation Médicament."""
        return self._detail

    @property
    def motif(self) -> str:
        """Raison de la venue du patient : « Céphalées »."""
        return self._motif

    @motif.setter
    def motif(self, valeur: str) -> None:
        valeur = valeur.strip()
        if not valeur or len(valeur) > MOTIF_LONGUEUR_MAX:
            raise DonneeInvalide("Le motif est obligatoire (200 caractères au plus).")
        self._motif = valeur

    @property
    def agent(self) -> str:
        """Nom de l'agent qui a reçu le patient."""
        return self._agent

    @agent.setter
    def agent(self, valeur: str) -> None:
        valeur = valeur.strip()
        if not valeur:
            raise DonneeInvalide("Le nom de l'agent est obligatoire.")
        self._agent = valeur

    @property
    def observations(self) -> str | None:
        """Observations de l'agent, facultatives."""
        return self._observations

    @observations.setter
    def observations(self, valeur: str | None) -> None:
        self._observations = _texte_facultatif(valeur)


class NiveauAlerte(StrEnum):
    """Gravité d'une alerte, de la plus urgente à la moins urgente."""

    PERIME = "PERIME"
    STOCK = "STOCK"
    DELAI = "DELAI"


@dataclass(frozen=True)
class Alerte:
    """Alerte de stock : lot périmé, stock sous le seuil, ou péremption proche.

    Les champs du lot (``lot_id`` à ``date_peremption``) restent à None pour une alerte de
    stock, qui concerne le médicament entier.
    """

    niveau: NiveauAlerte
    medicament_id: int
    medicament: str
    message: str
    lot_id: int | None = None
    numero_lot: str | None = None
    date_peremption: date | None = None
    quantite: int | None = None


# --- Personne B ---

UNITES_DOSAGE: Final = ("mg", "g", "µg", "ml", "UI", "%")


class EtatLot(StrEnum):
    """État d'un lot dans le stock."""

    AVAILABLE = "AVAILABLE"
    QUARANTINE = "QUARANTINE"
    EXPIRED = "EXPIRED"
    WITHDRAWN = "WITHDRAWN"


class TypeMouvement(StrEnum):
    """Nature d'un mouvement de stock."""

    RECEPTION = "RECEPTION"
    DELIVRANCE = "DELIVRANCE"
    CORRECTION = "CORRECTION"
    ANNULATION = "ANNULATION"


@dataclass(frozen=True)
class Dosage:
    """Dosage d'un médicament : « 500 mg », « 250 mg/5 ml »."""

    valeur: float
    unite: str
    par: str | None = None

    def __post_init__(self) -> None:
        """Vérifie la valeur et l'unité.

        Raises:
            DonneeInvalide: Si la valeur n'est pas strictement positive ou si l'unité
                est inconnue.
        """
        if self.valeur <= 0:
            raise DonneeInvalide("Le dosage doit être strictement positif.")
        if self.unite not in UNITES_DOSAGE:
            raise DonneeInvalide(f"Unité de dosage inconnue : {self.unite}.")

    @property
    def libelle(self) -> str:
        """Texte affiché : « 500 mg » ou « 250 mg/5 ml »."""
        texte = f"{self.valeur:g} {self.unite}"
        return f"{texte}/{self.par}" if self.par else texte


@dataclass(frozen=True)
class Conditionnement:
    """Conditionnement de vente : « plaquette » de 10 comprimés."""

    nom: str
    unites: int

    def __post_init__(self) -> None:
        """Vérifie le nom et le nombre d'unités.

        Raises:
            DonneeInvalide: Si le nom est vide ou si le nombre d'unités n'est pas positif.
        """
        if not self.nom.strip():
            raise DonneeInvalide("Le nom du conditionnement est obligatoire.")
        if self.unites <= 0:
            raise DonneeInvalide("Un conditionnement contient au moins une unité.")

    def presentation(self, total: int) -> tuple[int, int]:
        """Découpe un total d'unités en conditionnements entiers et unités restantes.

        Args:
            total: Nombre total d'unités (118 comprimés, par exemple).

        Returns:
            Le couple (conditionnements, unités restantes) : 118 donne (11, 8).
        """
        return divmod(total, self.unites)


class Medicament:
    """Médicament du catalogue : nom, forme, dosage, seuil d'alerte."""

    def __init__(
        self,
        nom: str,
        forme: str,
        dosage: Dosage,
        unite_reference: str,
        seuil_minimal: int = 0,
        conditionnement: Conditionnement | None = None,
        id: int | None = None,
    ) -> None:
        """Crée un médicament en validant chaque champ."""
        self.nom = nom
        self.forme = forme
        self.dosage = dosage
        self.unite_reference = unite_reference
        self.seuil_minimal = seuil_minimal
        self.conditionnement = conditionnement
        self.id = id

    @property
    def nom(self) -> str:
        """Nom du médicament, sans espaces autour."""
        return self._nom

    @nom.setter
    def nom(self, valeur: str) -> None:
        valeur = valeur.strip()
        if not valeur:
            raise DonneeInvalide("Le nom du médicament est obligatoire.")
        self._nom = valeur

    @property
    def forme(self) -> str:
        """Forme du médicament : comprimé, sirop, etc."""
        return self._forme

    @forme.setter
    def forme(self, valeur: str) -> None:
        valeur = valeur.strip()
        if not valeur:
            raise DonneeInvalide("La forme du médicament est obligatoire.")
        self._forme = valeur

    @property
    def unite_reference(self) -> str:
        """Unité de comptage du stock : comprimé, flacon, etc."""
        return self._unite_reference

    @unite_reference.setter
    def unite_reference(self, valeur: str) -> None:
        valeur = valeur.strip()
        if not valeur:
            raise DonneeInvalide("L'unité de référence est obligatoire.")
        self._unite_reference = valeur

    @property
    def seuil_minimal(self) -> int:
        """Stock en dessous duquel une alerte est levée."""
        return self._seuil_minimal

    @seuil_minimal.setter
    def seuil_minimal(self, valeur: int) -> None:
        if valeur < 0:
            raise DonneeInvalide("Le seuil minimal doit être positif ou nul.")
        self._seuil_minimal = valeur

    @property
    def libelle(self) -> str:
        """Texte affiché : « Paracétamol 500 mg »."""
        return f"{self.nom} {self.dosage.libelle}"


class Lot:
    """Lot de médicament reçu : quantité, péremption et état."""

    def __init__(
        self,
        medicament_id: int,
        numero_lot: str,
        quantite_initiale: int,
        date_reception: date,
        date_peremption: date,
        quantite_restante: int | None = None,
        etat: EtatLot = EtatLot.AVAILABLE,
        id: int | None = None,
    ) -> None:
        """Crée un lot en validant le numéro et les quantités."""
        numero_lot = numero_lot.strip()
        if not numero_lot:
            raise DonneeInvalide("Le numéro de lot est obligatoire.")
        if quantite_initiale <= 0:
            raise QuantiteInvalide("La quantité doit être un entier positif.")
        self.medicament_id = medicament_id
        self.numero_lot = numero_lot
        self.quantite_initiale = quantite_initiale
        self.date_reception = date_reception
        self.date_peremption = date_peremption
        self.quantite_restante = (
            quantite_initiale if quantite_restante is None else quantite_restante
        )
        self.etat = etat
        self.id = id

    @property
    def quantite_restante(self) -> int:
        """Quantité encore disponible dans le lot."""
        return self._quantite_restante

    @quantite_restante.setter
    def quantite_restante(self, valeur: int) -> None:
        if not 0 <= valeur <= self.quantite_initiale:
            raise QuantiteInvalide(
                f"La quantité restante doit être comprise entre 0 et {self.quantite_initiale}."
            )
        self._quantite_restante = valeur

    def est_perime(self, aujourd_hui: date) -> bool:
        """Dit si le lot est périmé : le jour même de la péremption, il ne l'est pas."""
        return self.date_peremption < aujourd_hui

    def est_delivrable(self, aujourd_hui: date) -> bool:
        """Dit si le lot peut être délivré : disponible, non périmé et non vide."""
        return (
            self.etat == EtatLot.AVAILABLE
            and not self.est_perime(aujourd_hui)
            and self.quantite_restante > 0
        )

    def jours_avant_peremption(self, aujourd_hui: date) -> int:
        """Nombre de jours avant la péremption, négatif si la date est passée."""
        return (self.date_peremption - aujourd_hui).days

    def prelever(self, quantite: int) -> None:
        """Retire une quantité du lot.

        Args:
            quantite: Nombre d'unités de référence à retirer.

        Raises:
            QuantiteInvalide: Si la quantité est nulle ou négative.
            StockInsuffisant: Si la quantité dépasse le restant du lot.
        """
        if quantite <= 0:
            raise QuantiteInvalide("La quantité doit être un entier positif.")
        if quantite > self.quantite_restante:
            raise StockInsuffisant(
                f"Stock insuffisant : {self.quantite_restante} disponibles, {quantite} demandés."
            )
        self.quantite_restante -= quantite


def fin_de_mois(mois: int, annee: int) -> date:
    """Renvoie le dernier jour d'un mois : (2, 2028) donne le 29 février 2028."""
    return date(annee, mois, calendar.monthrange(annee, mois)[1])


def lire_peremption(texte: str) -> date:
    """Convertit une péremption « MM/AAAA » en date du dernier jour du mois.

    Args:
        texte: Péremption saisie, par exemple « 04/2027 ».

    Returns:
        Le dernier jour du mois : « 04/2027 » donne le 30 avril 2027.

    Raises:
        DonneeInvalide: Si le texte n'a pas la forme MM/AAAA ou si le mois n'existe pas.
    """
    correspondance = re.fullmatch(r"(\d{2})/(\d{4})", texte.strip())
    if correspondance is None or not 1 <= int(correspondance.group(1)) <= 12:
        raise DonneeInvalide("Péremption invalide : utilisez le format MM/AAAA.")
    return fin_de_mois(int(correspondance.group(1)), int(correspondance.group(2)))


def stock_disponible(lots: list[Lot], aujourd_hui: date) -> int:
    """Somme des quantités restantes des lots délivrables."""
    return sum(lot.quantite_restante for lot in lots if lot.est_delivrable(aujourd_hui))


def stock_total(lots: list[Lot]) -> int:
    """Somme des quantités restantes de tous les lots, périmés compris."""
    return sum(lot.quantite_restante for lot in lots)


@dataclass(frozen=True)
class MouvementStock:
    """Trace d'une entrée ou d'une sortie de stock (RG12)."""

    lot_id: int
    type_mouvement: TypeMouvement
    quantite: int  # signée : négative pour une sortie
    quantite_avant: int
    quantite_apres: int
    horodatage: datetime
    agent: str
    reference: str | None = None  # « REC-3 », « DEL-12 »
    motif: str | None = None
    id: int | None = None

    def __post_init__(self) -> None:
        """Vérifie la cohérence des quantités.

        Raises:
            QuantiteInvalide: Si la quantité est nulle ou si avant + quantité ne donne pas après.
        """
        if self.quantite == 0:
            raise QuantiteInvalide("Un mouvement de stock ne peut pas être nul.")
        if self.quantite_avant + self.quantite != self.quantite_apres:
            raise QuantiteInvalide("Mouvement incohérent : avant + quantité doit donner après.")


@dataclass(frozen=True)
class Allocation:
    """Prélèvement prévu sur un lot par l'algorithme FEFO."""

    lot: Lot
    quantite: int


@dataclass(frozen=True)
class DemandeDelivrance:
    """Demande de délivrance : un médicament et une quantité."""

    medicament_id: int
    quantite: int

    def __post_init__(self) -> None:
        """Vérifie que la quantité est positive.

        Raises:
            QuantiteInvalide: Si la quantité est nulle ou négative.
        """
        if self.quantite <= 0:
            raise QuantiteInvalide("La quantité doit être un entier positif.")


@dataclass(frozen=True)
class LigneDelivrance:
    """Une ligne de délivrance : le lot prélevé et la quantité donnée (RG16)."""

    medicament_id: int
    lot_id: int
    numero_lot: str
    libelle_medicament: str  # copié : medicament.nom
    dosage: str  # copié : medicament.dosage.libelle
    quantite: int
    unite: str  # medicament.unite_reference
    id: int | None = None

    def __post_init__(self) -> None:
        """Vérifie que la quantité est positive.

        Raises:
            QuantiteInvalide: Si la quantité est nulle ou négative.
        """
        if self.quantite <= 0:
            raise QuantiteInvalide("La quantité doit être un entier positif.")


@dataclass
class Delivrance:
    """Une délivrance : une consultation, une date, un agent et ses lignes."""

    consultation_id: int
    date_heure: datetime
    agent: str
    lignes: list[LigneDelivrance] = field(default_factory=list)
    id: int | None = None


@dataclass(frozen=True)
class LigneHistoriqueDelivrance:
    """Ligne d'historique en lecture seule, pour l'export et les statistiques."""

    date_heure: datetime
    matricule: str
    medicament_id: int
    libelle_medicament: str
    dosage: str
    numero_lot: str
    quantite: int
    unite: str
