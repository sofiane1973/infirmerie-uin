"""Stockage des données de l'infirmerie."""

import sqlite3
from abc import ABC, abstractmethod
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path
from typing import Final

SCHEMA: Final[tuple[str, ...]] = (
    # --- Personne A ---
    # --- Personne B ---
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
