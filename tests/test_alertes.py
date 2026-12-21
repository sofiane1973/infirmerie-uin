"""Tests des alertes : stocks bas, péremptions proches et lots périmés."""

from datetime import date

import pytest

from infirmerie.horloge import HorlogeFixe
from infirmerie.modeles import Lot, Medicament, NiveauAlerte
from infirmerie.services import AlerteService
from infirmerie.stockage import DepotSqlite


@pytest.fixture
def alertes(depot: DepotSqlite, horloge: HorlogeFixe) -> AlerteService:
    """Service d'alertes sur la base temporaire, horloge au 26/11/2026."""
    return AlerteService(depot, horloge)


def _recevoir(
    depot: DepotSqlite, medicament: Medicament, quantite: int, peremption: date, numero: str = "L-1"
) -> Lot:
    """Enregistre un lot reçu le 01/11/2026."""
    assert medicament.id is not None
    return depot.ajouter_lot(Lot(medicament.id, numero, quantite, date(2026, 11, 1), peremption))


def test_stock_bas_detecte(
    depot: DepotSqlite, alertes: AlerteService, paracetamol: Medicament
) -> None:
    """18 comprimés pour un seuil de 20 : une alerte STOCK de quantité 18."""
    _recevoir(depot, paracetamol, 18, date(2027, 6, 30))

    [alerte] = alertes.stocks_bas()

    assert alerte.niveau == NiveauAlerte.STOCK
    assert alerte.quantite == 18
    assert alerte.message == "18 disponibles pour un seuil de 20."


def test_stock_egal_au_seuil_sans_alerte(
    depot: DepotSqlite, alertes: AlerteService, paracetamol: Medicament
) -> None:
    """20 comprimés pour un seuil de 20 : aucune alerte."""
    _recevoir(depot, paracetamol, 20, date(2027, 6, 30))

    assert alertes.stocks_bas() == []


@pytest.mark.usefixtures("lots_paracetamol")
def test_lots_perimes_exclus_du_stock(
    depot: DepotSqlite, alertes: AlerteService, paracetamol: Medicament
) -> None:
    """Seuil de 120 : l'alerte indique 118, car PARA-24X, périmé, ne compte pas."""
    paracetamol.seuil_minimal = 120
    depot.modifier_medicament(paracetamol)

    [alerte] = alertes.stocks_bas()

    assert alerte.quantite == 118
