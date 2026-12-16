"""Fixtures communes à tous les tests."""

from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

import pytest

from infirmerie.horloge import HorlogeFixe
from infirmerie.stockage import DepotSqlite


@pytest.fixture
def horloge() -> HorlogeFixe:
    """Horloge arrêtée au 26/11/2026 à 10 h."""
    return HorlogeFixe(datetime(2026, 11, 26, 10, 0))


@pytest.fixture
def depot(tmp_path: Path) -> Iterator[DepotSqlite]:
    """Base SQLite temporaire avec son schéma, fermée après le test."""
    depot = DepotSqlite(tmp_path / "infirmerie.db")
    depot.creer_schema()
    yield depot
    depot.fermer()


# --- Personne A ---

# --- Personne B ---
