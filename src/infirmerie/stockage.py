"""Stockage des données de l'infirmerie."""

import sqlite3
from abc import ABC, abstractmethod
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import replace
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Final

from infirmerie.erreurs import Introuvable, PatientInconnu
from infirmerie.modeles import (
    CategoriePatient,
    Conditionnement,
    Consultation,
    Delivrance,
    Dosage,
    EtatLot,
    IssueConsultation,
    LigneDelivrance,
    LigneHistoriqueDelivrance,
    Lot,
    Medicament,
    MouvementStock,
    Orientation,
    Patient,
    PremiersSoins,
    StatutConsultation,
    StatutPatient,
    TypeMouvement,
)

SCHEMA: Final[tuple[str, ...]] = (
    # --- Personne A ---
    """
    CREATE TABLE IF NOT EXISTS patient (
        id INTEGER PRIMARY KEY,
        matricule TEXT NOT NULL UNIQUE,
        nom TEXT NOT NULL CHECK (length(trim(nom)) > 0),
        prenom TEXT NOT NULL CHECK (length(trim(prenom)) > 0),
        categorie TEXT NOT NULL CHECK (categorie IN ('ETUDIANT', 'PERSONNEL')),
        filiere TEXT,
        niveau TEXT
            CHECK (niveau IS NULL OR niveau IN ('L1', 'L2', 'L3', 'M1', 'M2')),
        fonction TEXT,
        statut TEXT NOT NULL DEFAULT 'ACTIF' CHECK (statut IN ('ACTIF', 'INACTIF')),
        telephone TEXT,
        contact_urgence TEXT,
        informations TEXT,
        CHECK (categorie <> 'ETUDIANT' OR (filiere IS NOT NULL
               AND niveau IS NOT NULL AND fonction IS NULL)),
        CHECK (categorie <> 'PERSONNEL' OR (matricule LIKE 'PER-%'
               AND fonction IS NOT NULL AND filiere IS NULL AND niveau IS NULL))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS consultation (
        id INTEGER PRIMARY KEY,
        patient_id INTEGER NOT NULL REFERENCES patient(id),
        date_heure TEXT NOT NULL,
        motif TEXT NOT NULL CHECK (length(trim(motif)) BETWEEN 1 AND 200),
        observations TEXT,
        issue TEXT NOT NULL
            CHECK (issue IN ('MEDICAMENT', 'PREMIERS_SOINS', 'ORIENTATION')),
        agent TEXT NOT NULL,
        statut TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (statut IN ('ACTIVE', 'ANNULEE')),
        motif_annulation TEXT,
        CHECK (statut = 'ACTIVE' OR motif_annulation IS NOT NULL)
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_consultation_patient
        ON consultation (patient_id, date_heure)
    """,
    """
    CREATE TABLE IF NOT EXISTS premiers_soins (
        consultation_id INTEGER PRIMARY KEY REFERENCES consultation(id),
        description TEXT NOT NULL CHECK (length(trim(description)) > 0)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS orientation (
        consultation_id INTEGER PRIMARY KEY REFERENCES consultation(id),
        etablissement TEXT NOT NULL CHECK (length(trim(etablissement)) > 0),
        date_orientation TEXT,
        consigne TEXT
    )
    """,
    # --- Personne B ---
    """
    CREATE TABLE IF NOT EXISTS medicament (
        id INTEGER PRIMARY KEY,
        nom TEXT NOT NULL,
        forme TEXT NOT NULL,
        dosage_valeur REAL NOT NULL CHECK (dosage_valeur > 0),
        dosage_unite TEXT NOT NULL,
        dosage_par TEXT,
        unite_reference TEXT NOT NULL,
        conditionnement_nom TEXT,
        conditionnement_unites INTEGER
            CHECK (conditionnement_unites IS NULL OR conditionnement_unites > 0),
        seuil_minimal INTEGER NOT NULL DEFAULT 0 CHECK (seuil_minimal >= 0),
        UNIQUE (nom, forme, dosage_valeur, dosage_unite)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS lot (
        id INTEGER PRIMARY KEY,
        medicament_id INTEGER NOT NULL REFERENCES medicament(id),
        numero_lot TEXT NOT NULL,
        quantite_initiale INTEGER NOT NULL CHECK (quantite_initiale > 0),
        quantite_restante INTEGER NOT NULL CHECK (quantite_restante >= 0),
        date_reception TEXT NOT NULL,
        date_peremption TEXT NOT NULL,
        etat TEXT NOT NULL DEFAULT 'AVAILABLE'
            CHECK (etat IN ('AVAILABLE', 'QUARANTINE', 'EXPIRED', 'WITHDRAWN')),
        UNIQUE (medicament_id, numero_lot),
        CHECK (quantite_restante <= quantite_initiale)
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_lot_fefo
    ON lot (medicament_id, etat, date_peremption)
    """,
    """
    CREATE TABLE IF NOT EXISTS mouvement_stock (
        id INTEGER PRIMARY KEY,
        lot_id INTEGER NOT NULL REFERENCES lot(id),
        type_mouvement TEXT NOT NULL
            CHECK (type_mouvement IN
                ('RECEPTION', 'DELIVRANCE', 'CORRECTION', 'ANNULATION')),
        quantite INTEGER NOT NULL CHECK (quantite <> 0),
        quantite_avant INTEGER NOT NULL CHECK (quantite_avant >= 0),
        quantite_apres INTEGER NOT NULL CHECK (quantite_apres >= 0),
        horodatage TEXT NOT NULL,
        agent TEXT NOT NULL,
        reference TEXT,
        motif TEXT,
        CHECK (quantite_apres = quantite_avant + quantite)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS delivrance (
        id INTEGER PRIMARY KEY,
        consultation_id INTEGER NOT NULL REFERENCES consultation(id),
        date_heure TEXT NOT NULL,
        agent TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ligne_delivrance (
        id INTEGER PRIMARY KEY,
        delivrance_id INTEGER NOT NULL REFERENCES delivrance(id),
        medicament_id INTEGER NOT NULL REFERENCES medicament(id),
        lot_id INTEGER NOT NULL REFERENCES lot(id),
        numero_lot TEXT NOT NULL,
        libelle_medicament TEXT NOT NULL,
        dosage TEXT NOT NULL,
        quantite INTEGER NOT NULL CHECK (quantite > 0),
        unite TEXT NOT NULL
    )
    """,
)


class DepotAbstrait(ABC):
    """Contrat de persistance : toutes les méthodes de stockage passent par lui."""

    @abstractmethod
    def transaction(self) -> AbstractContextManager[None]:
        """Ouvre une transaction : tout est enregistré, ou rien."""

    @abstractmethod
    def creer_schema(self) -> None:
        """Crée les tables si elles n'existent pas encore."""

    @abstractmethod
    def fermer(self) -> None:
        """Ferme la connexion à la base."""

    # --- Personne A ---
    @abstractmethod
    def ajouter_patient(self, patient: Patient) -> Patient:
        """Enregistre un nouveau patient.

        Args:
            patient: Patient à enregistrer, encore sans id.

        Returns:
            Le même patient, complété de son id.
        """

    @abstractmethod
    def modifier_patient(self, patient: Patient) -> None:
        """Enregistre les nouvelles valeurs d'un patient existant.

        Args:
            patient: Patient modifié, avec son id.

        Raises:
            PatientInconnu: Si aucun patient ne porte cet id.
        """

    @abstractmethod
    def trouver_patient(self, patient_id: int) -> Patient | None:
        """Renvoie le patient qui porte cet id, ou None."""

    @abstractmethod
    def trouver_patient_par_matricule(self, matricule: str) -> Patient | None:
        """Renvoie le patient qui porte ce matricule, ou None."""

    @abstractmethod
    def rechercher_patients(self, texte: str, limite: int, decalage: int) -> list[Patient]:
        """Renvoie une page de patients dont le matricule, le nom ou le prénom contient le texte.

        Args:
            texte: Morceau de matricule, de nom ou de prénom ; un texte vide trouve tout le monde.
            limite: Nombre maximal de patients renvoyés.
            decalage: Nombre de patients à sauter avant la page.

        Returns:
            Les patients triés par nom, puis par prénom.
        """

    @abstractmethod
    def compter_patients(self, texte: str) -> int:
        """Compte les patients que ``rechercher_patients`` trouverait avec ce texte."""

    @abstractmethod
    def ajouter_consultation(self, consultation: Consultation) -> Consultation:
        """Enregistre une consultation et le détail de son issue.

        Args:
            consultation: Consultation à enregistrer, encore sans id.

        Returns:
            La même consultation, complétée de son id.
        """

    @abstractmethod
    def trouver_consultation(self, consultation_id: int) -> Consultation | None:
        """Renvoie la consultation qui porte cet id, avec son détail, ou None."""

    @abstractmethod
    def consultations_du_patient(self, patient_id: int) -> list[Consultation]:
        """Renvoie les consultations d'un patient, la plus récente d'abord."""

    @abstractmethod
    def consultations_entre(self, debut: date, fin: date) -> list[Consultation]:
        """Renvoie les consultations du jour ``debut`` au jour ``fin`` inclus, dans l'ordre."""

    # --- Personne B ---

    @abstractmethod
    def ajouter_medicament(self, medicament: Medicament) -> Medicament:
        """Enregistre un médicament et renvoie l'objet complété de son id."""

    @abstractmethod
    def modifier_medicament(self, medicament: Medicament) -> None:
        """Met à jour un médicament existant."""

    @abstractmethod
    def trouver_medicament(self, medicament_id: int) -> Medicament | None:
        """Renvoie le médicament, ou None s'il n'existe pas."""

    @abstractmethod
    def lister_medicaments(self) -> list[Medicament]:
        """Renvoie tous les médicaments, triés par nom."""

    @abstractmethod
    def rechercher_medicaments(self, texte: str) -> list[Medicament]:
        """Renvoie les médicaments dont le nom contient le texte."""

    @abstractmethod
    def ajouter_lot(self, lot: Lot) -> Lot:
        """Enregistre un lot et renvoie l'objet complété de son id."""

    @abstractmethod
    def mettre_a_jour_lot(self, lot: Lot) -> None:
        """Enregistre la quantité restante et l'état d'un lot."""

    @abstractmethod
    def trouver_lot(self, lot_id: int) -> Lot | None:
        """Renvoie le lot, ou None s'il n'existe pas."""

    @abstractmethod
    def lots_du_medicament(self, medicament_id: int) -> list[Lot]:
        """Renvoie tous les lots d'un médicament, du plus proche de la péremption au plus loin."""

    @abstractmethod
    def lots_delivrables(self, medicament_id: int, aujourd_hui: date) -> list[Lot]:
        """Renvoie les lots délivrables d'un médicament, dans l'ordre FEFO."""

    @abstractmethod
    def lister_lots(self) -> list[Lot]:
        """Renvoie tous les lots."""

    @abstractmethod
    def enregistrer_mouvement(self, mouvement: MouvementStock) -> None:
        """Enregistre un mouvement de stock."""

    @abstractmethod
    def mouvements_du_lot(self, lot_id: int) -> list[MouvementStock]:
        """Renvoie les mouvements d'un lot, du plus ancien au plus récent."""

    @abstractmethod
    def ajouter_delivrance(self, delivrance: Delivrance) -> Delivrance:
        """Enregistre une délivrance et ses lignes, et renvoie l'objet complété."""

    @abstractmethod
    def delivrances_de_la_consultation(self, consultation_id: int) -> list[Delivrance]:
        """Renvoie les délivrances d'une consultation, avec leurs lignes."""

    @abstractmethod
    def lignes_delivrance_entre(self, debut: date, fin: date) -> list[LigneHistoriqueDelivrance]:
        """Renvoie les lignes délivrées entre deux dates incluses."""


class DepotSqlite(DepotAbstrait):
    """Stockage dans une base SQLite."""

    def __init__(self, chemin: str | Path) -> None:
        """Ouvre la base et active les clés étrangères.

        Args:
            chemin: Chemin du fichier de base de données.
        """
        self._cx = sqlite3.connect(chemin, isolation_level=None)
        self._cx.row_factory = sqlite3.Row
        self._cx.execute("PRAGMA foreign_keys = ON")

    def creer_schema(self) -> None:
        """Crée les tables si elles n'existent pas et fixe la version du schéma."""
        for requete in SCHEMA:
            self._cx.execute(requete)
        self._cx.execute("PRAGMA user_version = 1")

    def fermer(self) -> None:
        """Ferme la connexion à la base."""
        self._cx.close()

    @contextmanager
    def transaction(self) -> Iterator[None]:
        """Exécute le bloc en tout ou rien."""
        self._cx.execute("BEGIN IMMEDIATE")
        reussi = False
        try:
            yield
            reussi = True
        finally:
            self._cx.execute("COMMIT" if reussi else "ROLLBACK")

    # --- Personne A ---
    @staticmethod
    def _vers_patient(ligne: sqlite3.Row) -> Patient:
        """Convertit une ligne de la table patient en objet Patient."""
        return Patient(
            ligne["matricule"],
            ligne["nom"],
            ligne["prenom"],
            CategoriePatient(ligne["categorie"]),
            filiere=ligne["filiere"],
            niveau=ligne["niveau"],
            fonction=ligne["fonction"],
            statut=StatutPatient(ligne["statut"]),
            telephone=ligne["telephone"],
            contact_urgence=ligne["contact_urgence"],
            informations=ligne["informations"],
            id=ligne["id"],
        )

    @staticmethod
    def _valeurs_patient(patient: Patient) -> tuple[str | None, ...]:
        """Renvoie les onze valeurs d'un patient, dans l'ordre des colonnes de la table."""
        return (
            patient.matricule,
            patient.nom,
            patient.prenom,
            patient.categorie.value,
            patient.filiere,
            patient.niveau,
            patient.fonction,
            patient.statut.value,
            patient.telephone,
            patient.contact_urgence,
            patient.informations,
        )

    def ajouter_patient(self, patient: Patient) -> Patient:
        """Insère le patient et lui donne l'id choisi par la base."""
        curseur = self._cx.execute(
            """
            INSERT INTO patient (matricule, nom, prenom, categorie, filiere, niveau,
                fonction, statut, telephone, contact_urgence, informations)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            self._valeurs_patient(patient),
        )
        patient.id = curseur.lastrowid
        return patient

    def modifier_patient(self, patient: Patient) -> None:
        """Remplace toutes les valeurs du patient qui porte cet id."""
        curseur = self._cx.execute(
            """
            UPDATE patient
            SET matricule = ?, nom = ?, prenom = ?, categorie = ?, filiere = ?, niveau = ?,
                fonction = ?, statut = ?, telephone = ?, contact_urgence = ?, informations = ?
            WHERE id = ?
            """,
            (*self._valeurs_patient(patient), patient.id),
        )
        if curseur.rowcount == 0:
            raise PatientInconnu("Patient inconnu : enregistrez-le d'abord.")

    def trouver_patient(self, patient_id: int) -> Patient | None:
        """Lit le patient qui porte cet id."""
        ligne = self._cx.execute("SELECT * FROM patient WHERE id = ?", (patient_id,)).fetchone()
        return None if ligne is None else self._vers_patient(ligne)

    def trouver_patient_par_matricule(self, matricule: str) -> Patient | None:
        """Lit le patient qui porte ce matricule."""
        ligne = self._cx.execute(
            "SELECT * FROM patient WHERE matricule = ?", (matricule,)
        ).fetchone()
        return None if ligne is None else self._vers_patient(ligne)

    def rechercher_patients(self, texte: str, limite: int, decalage: int) -> list[Patient]:
        """Cherche le texte dans le matricule, le nom et le prénom, par page."""
        lignes = self._cx.execute(
            """
            SELECT * FROM patient
            WHERE matricule LIKE '%' || ? || '%'
               OR nom LIKE '%' || ? || '%'
               OR prenom LIKE '%' || ? || '%'
            ORDER BY nom, prenom, id
            LIMIT ? OFFSET ?
            """,
            (texte, texte, texte, limite, decalage),
        ).fetchall()
        return [self._vers_patient(ligne) for ligne in lignes]

    def compter_patients(self, texte: str) -> int:
        """Compte les patients dont le matricule, le nom ou le prénom contient le texte."""
        ligne = self._cx.execute(
            """
            SELECT COUNT(*) FROM patient
            WHERE matricule LIKE '%' || ? || '%'
               OR nom LIKE '%' || ? || '%'
               OR prenom LIKE '%' || ? || '%'
            """,
            (texte, texte, texte),
        ).fetchone()
        return int(ligne[0])

    _SELECT_CONSULTATION: Final = """
        SELECT c.*, ps.description, o.etablissement, o.date_orientation, o.consigne
        FROM consultation AS c
        LEFT JOIN premiers_soins AS ps ON ps.consultation_id = c.id
        LEFT JOIN orientation AS o ON o.consultation_id = c.id
    """

    @staticmethod
    def _vers_consultation(ligne: sqlite3.Row) -> Consultation:
        """Convertit une ligne de la jointure en Consultation, avec le détail de son issue."""
        issue = IssueConsultation(ligne["issue"])
        detail: PremiersSoins | Orientation | None = None
        if issue == IssueConsultation.PREMIERS_SOINS:
            detail = PremiersSoins(ligne["description"])
        elif issue == IssueConsultation.ORIENTATION:
            date_orientation = ligne["date_orientation"]
            detail = Orientation(
                ligne["etablissement"],
                None if date_orientation is None else date.fromisoformat(date_orientation),
                ligne["consigne"],
            )
        return Consultation(
            ligne["patient_id"],
            datetime.fromisoformat(ligne["date_heure"]),
            ligne["motif"],
            issue,
            ligne["agent"],
            observations=ligne["observations"],
            detail=detail,
            statut=StatutConsultation(ligne["statut"]),
            motif_annulation=ligne["motif_annulation"],
            id=ligne["id"],
        )

    def ajouter_consultation(self, consultation: Consultation) -> Consultation:
        """Insère la consultation, puis son détail de premiers soins ou d'orientation."""
        curseur = self._cx.execute(
            """
            INSERT INTO consultation (patient_id, date_heure, motif, observations, issue,
                agent, statut, motif_annulation)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                consultation.patient_id,
                consultation.date_heure.isoformat(timespec="seconds"),
                consultation.motif,
                consultation.observations,
                consultation.issue.value,
                consultation.agent,
                consultation.statut.value,
                consultation.motif_annulation,
            ),
        )
        consultation.id = curseur.lastrowid
        detail = consultation.detail
        if isinstance(detail, PremiersSoins):
            self._cx.execute(
                "INSERT INTO premiers_soins (consultation_id, description) VALUES (?, ?)",
                (consultation.id, detail.description),
            )
        elif isinstance(detail, Orientation):
            self._cx.execute(
                """
                INSERT INTO orientation (consultation_id, etablissement, date_orientation,
                    consigne)
                VALUES (?, ?, ?, ?)
                """,
                (
                    consultation.id,
                    detail.etablissement,
                    None
                    if detail.date_orientation is None
                    else detail.date_orientation.isoformat(),
                    detail.consigne,
                ),
            )
        return consultation

    def trouver_consultation(self, consultation_id: int) -> Consultation | None:
        """Lit la consultation qui porte cet id, avec son détail."""
        ligne = self._cx.execute(
            self._SELECT_CONSULTATION + "WHERE c.id = ?", (consultation_id,)
        ).fetchone()
        return None if ligne is None else self._vers_consultation(ligne)

    def consultations_du_patient(self, patient_id: int) -> list[Consultation]:
        """Lit les consultations d'un patient, la plus récente d'abord."""
        lignes = self._cx.execute(
            self._SELECT_CONSULTATION
            + "WHERE c.patient_id = ? ORDER BY c.date_heure DESC, c.id DESC",
            (patient_id,),
        ).fetchall()
        return [self._vers_consultation(ligne) for ligne in lignes]

    def consultations_entre(self, debut: date, fin: date) -> list[Consultation]:
        """Lit les consultations entre deux jours inclus, de la plus ancienne à la plus récente.

        ``date_heure`` est un texte comme « 2026-11-26T10:18:00 » : on garde ce qui est
        supérieur ou égal au jour ``debut`` et strictement inférieur au lendemain de ``fin``.
        """
        lignes = self._cx.execute(
            self._SELECT_CONSULTATION
            + "WHERE c.date_heure >= ? AND c.date_heure < ? ORDER BY c.date_heure, c.id",
            (debut.isoformat(), (fin + timedelta(days=1)).isoformat()),
        ).fetchall()
        return [self._vers_consultation(ligne) for ligne in lignes]

    # --- Personne B ---

    def ajouter_medicament(self, medicament: Medicament) -> Medicament:
        """Enregistre un médicament et renvoie l'objet complété de son id."""
        curseur = self._cx.execute(
            "INSERT INTO medicament (nom, forme, dosage_valeur, dosage_unite, dosage_par, "
            "unite_reference, conditionnement_nom, conditionnement_unites, seuil_minimal) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            self._valeurs_medicament(medicament),
        )
        medicament.id = curseur.lastrowid
        return medicament

    def trouver_medicament(self, medicament_id: int) -> Medicament | None:
        """Renvoie le médicament, ou None s'il n'existe pas."""
        ligne = self._cx.execute(
            "SELECT * FROM medicament WHERE id = ?", (medicament_id,)
        ).fetchone()
        return None if ligne is None else self._vers_medicament(ligne)

    def modifier_medicament(self, medicament: Medicament) -> None:
        """Met à jour un médicament existant."""
        curseur = self._cx.execute(
            "UPDATE medicament SET nom = ?, forme = ?, dosage_valeur = ?, "
            "dosage_unite = ?, dosage_par = ?, unite_reference = ?, "
            "conditionnement_nom = ?, conditionnement_unites = ?, seuil_minimal = ? "
            "WHERE id = ?",
            (*self._valeurs_medicament(medicament), medicament.id),
        )
        if curseur.rowcount == 0:
            raise Introuvable("Médicament introuvable.")

    def lister_medicaments(self) -> list[Medicament]:
        """Renvoie tous les médicaments, triés par nom."""
        lignes = self._cx.execute("SELECT * FROM medicament ORDER BY nom, id").fetchall()
        return [self._vers_medicament(ligne) for ligne in lignes]

    def rechercher_medicaments(self, texte: str) -> list[Medicament]:
        """Renvoie les médicaments dont le nom contient le texte."""
        lignes = self._cx.execute(
            "SELECT * FROM medicament WHERE nom LIKE '%' || ? || '%' ORDER BY nom, id",
            (texte.strip(),),
        ).fetchall()
        return [self._vers_medicament(ligne) for ligne in lignes]

    @staticmethod
    def _valeurs_medicament(
        medicament: Medicament,
    ) -> tuple[str, str, float, str, str | None, str, str | None, int | None, int]:
        conditionnement = medicament.conditionnement
        return (
            medicament.nom,
            medicament.forme,
            medicament.dosage.valeur,
            medicament.dosage.unite,
            medicament.dosage.par,
            medicament.unite_reference,
            None if conditionnement is None else conditionnement.nom,
            None if conditionnement is None else conditionnement.unites,
            medicament.seuil_minimal,
        )

    @staticmethod
    def _vers_medicament(ligne: sqlite3.Row) -> Medicament:
        conditionnement = None
        if ligne["conditionnement_nom"] is not None:
            conditionnement = Conditionnement(
                ligne["conditionnement_nom"], ligne["conditionnement_unites"]
            )
        return Medicament(
            nom=ligne["nom"],
            forme=ligne["forme"],
            dosage=Dosage(ligne["dosage_valeur"], ligne["dosage_unite"], ligne["dosage_par"]),
            unite_reference=ligne["unite_reference"],
            seuil_minimal=ligne["seuil_minimal"],
            conditionnement=conditionnement,
            id=ligne["id"],
        )

    def ajouter_lot(self, lot: Lot) -> Lot:
        """Enregistre un lot et renvoie l'objet complété de son id."""
        curseur = self._cx.execute(
            "INSERT INTO lot (medicament_id, numero_lot, quantite_initiale, "
            "quantite_restante, date_reception, date_peremption, etat) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                lot.medicament_id,
                lot.numero_lot,
                lot.quantite_initiale,
                lot.quantite_restante,
                lot.date_reception.isoformat(),
                lot.date_peremption.isoformat(),
                lot.etat.value,
            ),
        )
        lot.id = curseur.lastrowid
        return lot

    def mettre_a_jour_lot(self, lot: Lot) -> None:
        """Enregistre la quantité restante et l'état d'un lot."""
        curseur = self._cx.execute(
            "UPDATE lot SET quantite_restante = ?, etat = ? WHERE id = ?",
            (lot.quantite_restante, lot.etat.value, lot.id),
        )
        if curseur.rowcount == 0:
            raise Introuvable("Lot introuvable.")

    def trouver_lot(self, lot_id: int) -> Lot | None:
        """Renvoie le lot, ou None s'il n'existe pas."""
        ligne = self._cx.execute("SELECT * FROM lot WHERE id = ?", (lot_id,)).fetchone()
        return None if ligne is None else self._vers_lot(ligne)

    def lots_du_medicament(self, medicament_id: int) -> list[Lot]:
        """Renvoie tous les lots d'un médicament, du plus proche de la péremption au plus loin."""
        lignes = self._cx.execute(
            "SELECT * FROM lot WHERE medicament_id = ? ORDER BY date_peremption, id",
            (medicament_id,),
        ).fetchall()
        return [self._vers_lot(ligne) for ligne in lignes]

    def lots_delivrables(self, medicament_id: int, aujourd_hui: date) -> list[Lot]:
        """Renvoie les lots délivrables d'un médicament, dans l'ordre FEFO."""
        lignes = self._cx.execute(
            "SELECT * FROM lot WHERE medicament_id = ? AND etat = 'AVAILABLE' "
            "AND quantite_restante > 0 AND date_peremption >= ? "
            "ORDER BY date_peremption, date_reception, id",
            (medicament_id, aujourd_hui.isoformat()),
        ).fetchall()
        return [self._vers_lot(ligne) for ligne in lignes]

    def lister_lots(self) -> list[Lot]:
        """Renvoie tous les lots."""
        lignes = self._cx.execute(
            "SELECT * FROM lot ORDER BY medicament_id, date_peremption, id"
        ).fetchall()
        return [self._vers_lot(ligne) for ligne in lignes]

    def enregistrer_mouvement(self, mouvement: MouvementStock) -> None:
        """Enregistre un mouvement de stock."""
        self._cx.execute(
            "INSERT INTO mouvement_stock (lot_id, type_mouvement, quantite, "
            "quantite_avant, quantite_apres, horodatage, agent, reference, motif) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                mouvement.lot_id,
                mouvement.type_mouvement.value,
                mouvement.quantite,
                mouvement.quantite_avant,
                mouvement.quantite_apres,
                mouvement.horodatage.isoformat(timespec="seconds"),
                mouvement.agent,
                mouvement.reference,
                mouvement.motif,
            ),
        )

    def mouvements_du_lot(self, lot_id: int) -> list[MouvementStock]:
        """Renvoie les mouvements d'un lot, du plus ancien au plus récent."""
        lignes = self._cx.execute(
            "SELECT * FROM mouvement_stock WHERE lot_id = ? ORDER BY horodatage, id",
            (lot_id,),
        ).fetchall()
        return [self._vers_mouvement(ligne) for ligne in lignes]

    @staticmethod
    def _vers_lot(ligne: sqlite3.Row) -> Lot:
        return Lot(
            medicament_id=ligne["medicament_id"],
            numero_lot=ligne["numero_lot"],
            quantite_initiale=ligne["quantite_initiale"],
            date_reception=date.fromisoformat(ligne["date_reception"]),
            date_peremption=date.fromisoformat(ligne["date_peremption"]),
            quantite_restante=ligne["quantite_restante"],
            etat=EtatLot(ligne["etat"]),
            id=ligne["id"],
        )

    @staticmethod
    def _vers_mouvement(ligne: sqlite3.Row) -> MouvementStock:
        return MouvementStock(
            lot_id=ligne["lot_id"],
            type_mouvement=TypeMouvement(ligne["type_mouvement"]),
            quantite=ligne["quantite"],
            quantite_avant=ligne["quantite_avant"],
            quantite_apres=ligne["quantite_apres"],
            horodatage=datetime.fromisoformat(ligne["horodatage"]),
            agent=ligne["agent"],
            reference=ligne["reference"],
            motif=ligne["motif"],
            id=ligne["id"],
        )

    def ajouter_delivrance(self, delivrance: Delivrance) -> Delivrance:
        """Enregistre une délivrance et ses lignes, et renvoie l'objet complété."""
        curseur = self._cx.execute(
            "INSERT INTO delivrance (consultation_id, date_heure, agent) VALUES (?, ?, ?)",
            (
                delivrance.consultation_id,
                delivrance.date_heure.isoformat(timespec="seconds"),
                delivrance.agent,
            ),
        )
        delivrance.id = curseur.lastrowid
        lignes: list[LigneDelivrance] = []
        for ligne in delivrance.lignes:
            curseur = self._cx.execute(
                "INSERT INTO ligne_delivrance (delivrance_id, medicament_id, lot_id, "
                "numero_lot, libelle_medicament, dosage, quantite, unite) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    delivrance.id,
                    ligne.medicament_id,
                    ligne.lot_id,
                    ligne.numero_lot,
                    ligne.libelle_medicament,
                    ligne.dosage,
                    ligne.quantite,
                    ligne.unite,
                ),
            )
            lignes.append(replace(ligne, id=curseur.lastrowid))
        delivrance.lignes = lignes
        return delivrance

    def delivrances_de_la_consultation(self, consultation_id: int) -> list[Delivrance]:
        """Renvoie les délivrances d'une consultation, avec leurs lignes."""
        entetes = self._cx.execute(
            "SELECT * FROM delivrance WHERE consultation_id = ? ORDER BY date_heure, id",
            (consultation_id,),
        ).fetchall()
        resultat: list[Delivrance] = []
        for entete in entetes:
            lignes = self._cx.execute(
                "SELECT * FROM ligne_delivrance WHERE delivrance_id = ? ORDER BY id",
                (entete["id"],),
            ).fetchall()
            resultat.append(
                Delivrance(
                    consultation_id=entete["consultation_id"],
                    date_heure=datetime.fromisoformat(entete["date_heure"]),
                    agent=entete["agent"],
                    lignes=[self._vers_ligne_delivrance(ligne) for ligne in lignes],
                    id=entete["id"],
                )
            )
        return resultat

    @staticmethod
    def _vers_ligne_delivrance(ligne: sqlite3.Row) -> LigneDelivrance:
        return LigneDelivrance(
            medicament_id=ligne["medicament_id"],
            lot_id=ligne["lot_id"],
            numero_lot=ligne["numero_lot"],
            libelle_medicament=ligne["libelle_medicament"],
            dosage=ligne["dosage"],
            quantite=ligne["quantite"],
            unite=ligne["unite"],
            id=ligne["id"],
        )

    def lignes_delivrance_entre(self, debut: date, fin: date) -> list[LigneHistoriqueDelivrance]:
        """Renvoie les lignes délivrées entre deux dates incluses."""
        lignes = self._cx.execute(
            "SELECT d.date_heure, p.matricule, l.medicament_id, l.libelle_medicament, "
            "l.dosage, l.numero_lot, l.quantite, l.unite "
            "FROM ligne_delivrance AS l "
            "JOIN delivrance AS d ON d.id = l.delivrance_id "
            "JOIN consultation AS c ON c.id = d.consultation_id "
            "JOIN patient AS p ON p.id = c.patient_id "
            "WHERE d.date_heure >= ? AND d.date_heure < ? "
            "ORDER BY d.date_heure, l.id",
            (debut.isoformat(), (fin + timedelta(days=1)).isoformat()),
        ).fetchall()
        return [
            LigneHistoriqueDelivrance(
                date_heure=datetime.fromisoformat(ligne["date_heure"]),
                matricule=ligne["matricule"],
                medicament_id=ligne["medicament_id"],
                libelle_medicament=ligne["libelle_medicament"],
                dosage=ligne["dosage"],
                numero_lot=ligne["numero_lot"],
                quantite=ligne["quantite"],
                unite=ligne["unite"],
            )
            for ligne in lignes
        ]
