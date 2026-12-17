"""Tests du stockage SQLite."""

from pathlib import Path

import pytest

from infirmerie.stockage import DepotSqlite


def test_cles_etrangeres_activees(depot: DepotSqlite) -> None:
    """Les clés étrangères sont activées sur la connexion."""
    ligne = depot._cx.execute("PRAGMA foreign_keys").fetchone()
    assert ligne[0] == 1


def test_schema_cree_avec_version(depot: DepotSqlite) -> None:
    """Après creer_schema(), la version du schéma vaut 1."""
    ligne = depot._cx.execute("PRAGMA user_version").fetchone()
    assert ligne[0] == 1


def test_transaction_validee_conserve_les_donnees(depot: DepotSqlite) -> None:
    """Une insertion reste présente après un bloc terminé normalement."""
    depot._cx.execute("CREATE TABLE essai (id INTEGER PRIMARY KEY)")
    with depot.transaction():
        depot._cx.execute("INSERT INTO essai (id) VALUES (?)", (1,))
    ligne = depot._cx.execute("SELECT COUNT(*) FROM essai").fetchone()
    assert ligne[0] == 1


def test_transaction_annulee_en_cas_d_erreur(depot: DepotSqlite) -> None:
    """Une erreur levée dans le bloc annule l'insertion."""
    depot._cx.execute("CREATE TABLE essai (id INTEGER PRIMARY KEY)")
    with pytest.raises(ValueError), depot.transaction():
        depot._cx.execute("INSERT INTO essai (id) VALUES (?)", (1,))
        raise ValueError("échec volontaire")
    ligne = depot._cx.execute("SELECT COUNT(*) FROM essai").fetchone()
    assert ligne[0] == 0


def test_creer_schema_deux_fois_sans_erreur(depot: DepotSqlite) -> None:
    """Créer le schéma une seconde fois ne lève aucune erreur."""
    depot.creer_schema()
    assert depot._cx.execute("PRAGMA user_version").fetchone()[0] == 1


def test_base_creee_sur_le_disque(tmp_path: Path) -> None:
    """Ouvrir un dépôt sur un fichier absent crée ce fichier."""
    chemin = tmp_path / "neuve.db"
    depot = DepotSqlite(chemin)
    depot.fermer()
    assert chemin.exists()
