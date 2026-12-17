"""Stockage des données de l'infirmerie."""

import sqlite3
from abc import ABC, abstractmethod
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path
from typing import Final

from infirmerie.erreurs import Introuvable
from infirmerie.modeles import Conditionnement, Dosage, Medicament

SCHEMA: Final[tuple[str, ...]] = (
    # --- Personne A ---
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
