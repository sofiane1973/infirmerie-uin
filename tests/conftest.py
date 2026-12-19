"""Fixtures communes à tous les tests."""

from collections.abc import Iterator
from datetime import date, datetime
from pathlib import Path

import pytest

from infirmerie.horloge import HorlogeFixe
from infirmerie.modeles import Conditionnement, Dosage, Lot, Medicament
from infirmerie.stockage import DepotSqlite


@pytest.fixture
def horloge() -> HorlogeFixe:
    """Horloge arrêtée au 26/11/2026 à 10 h."""
    return HorlogeFixe(datetime(2026, 11, 26, 10, 0))


@pytest.fixture
def depot(tmp_path: Path) -> Iterator[DepotSqlite]:
    """Base SQLite temporaire avec son schéma, fermée après le test."""
    depot = DepotSqlite(tmp_path / "test.db")
    depot.creer_schema()
    yield depot
    depot.fermer()


# --- Personne A ---

# --- Personne B ---


@pytest.fixture
def paracetamol(depot: DepotSqlite) -> Medicament:
    """Paracétamol 500 mg en comprimés, plaquettes de 10, seuil d'alerte de 20."""
    return depot.ajouter_medicament(
        Medicament(
            nom="Paracétamol",
            forme="comprimé",
            dosage=Dosage(500, "mg"),
            unite_reference="comprimé",
            seuil_minimal=20,
            conditionnement=Conditionnement("plaquette", 10),
        )
    )


@pytest.fixture
def lots_paracetamol(depot: DepotSqlite, paracetamol: Medicament) -> list[Lot]:
    """Trois lots : PARA-24X périmé, PARA-25A et PARA-25B délivrables (118 au total)."""
    assert paracetamol.id is not None
    lots = [
        Lot(paracetamol.id, "PARA-24X", 100, date(2026, 1, 15), date(2026, 10, 31), 10),
        Lot(paracetamol.id, "PARA-25A", 120, date(2026, 6, 2), date(2027, 4, 30), 78),
        Lot(paracetamol.id, "PARA-25B", 40, date(2026, 11, 2), date(2027, 9, 30), 40),
    ]
    return [depot.ajouter_lot(lot) for lot in lots]
