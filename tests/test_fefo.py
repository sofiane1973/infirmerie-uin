"""Tests de l'algorithme FEFO."""

from datetime import date

import pytest

from infirmerie.erreurs import QuantiteInvalide, StockInsuffisant
from infirmerie.modeles import Lot
from infirmerie.services import allouer_fefo

AUJOURD_HUI = date(2026, 11, 26)


def _lots() -> list[Lot]:
    """Les trois lots de paracétamol des exemples, dans le désordre."""
    return [
        Lot(1, "PARA-25B", 40, date(2026, 11, 2), date(2027, 9, 30), 40, id=3),
        Lot(1, "PARA-24X", 100, date(2026, 1, 15), date(2026, 10, 31), 10, id=1),
        Lot(1, "PARA-25A", 120, date(2026, 6, 2), date(2027, 4, 30), 78, id=2),
    ]


def test_fefo_preleve_le_lot_le_plus_proche() -> None:
    """Pour 2 comprimés, une seule allocation : PARA-25A, 2."""
    allocations = allouer_fefo(_lots(), 2, AUJOURD_HUI)
    assert [(a.lot.numero_lot, a.quantite) for a in allocations] == [("PARA-25A", 2)]


def test_fefo_repartit_sur_deux_lots() -> None:
    """Pour 80 comprimés : 78 sur PARA-25A, puis 2 sur PARA-25B."""
    allocations = allouer_fefo(_lots(), 80, AUJOURD_HUI)
    assert [(a.lot.numero_lot, a.quantite) for a in allocations] == [
        ("PARA-25A", 78),
        ("PARA-25B", 2),
    ]


def test_fefo_ignore_les_lots_perimes() -> None:
    """Pour 118 comprimés : PARA-25A et PARA-25B seulement, jamais PARA-24X."""
    allocations = allouer_fefo(_lots(), 118, AUJOURD_HUI)
    assert [a.lot.numero_lot for a in allocations] == ["PARA-25A", "PARA-25B"]


def test_fefo_stock_insuffisant() -> None:
    """119 comprimés dépassent les 118 délivrables."""
    with pytest.raises(StockInsuffisant, match="118 disponibles, 119 demandés"):
        allouer_fefo(_lots(), 119, AUJOURD_HUI)


@pytest.mark.parametrize("quantite", [0, -3])
def test_fefo_quantite_invalide(quantite: int) -> None:
    """Une quantité nulle ou négative est refusée."""
    with pytest.raises(QuantiteInvalide):
        allouer_fefo(_lots(), quantite, AUJOURD_HUI)


def test_fefo_ne_modifie_pas_les_lots() -> None:
    """Après un calcul de 80, les quantités restantes n'ont pas changé."""
    lots = _lots()
    allouer_fefo(lots, 80, AUJOURD_HUI)
    assert sorted((lot.numero_lot, lot.quantite_restante) for lot in lots) == [
        ("PARA-24X", 10),
        ("PARA-25A", 78),
        ("PARA-25B", 40),
    ]


def test_fefo_departage_par_reception() -> None:
    """À péremption égale, le lot reçu le premier est pris d'abord."""
    recent = Lot(1, "R-2", 50, date(2026, 11, 10), date(2027, 6, 30), id=2)
    ancien = Lot(1, "R-1", 50, date(2026, 9, 1), date(2027, 6, 30), id=1)
    allocations = allouer_fefo([recent, ancien], 10, AUJOURD_HUI)
    assert [a.lot.numero_lot for a in allocations] == ["R-1"]
