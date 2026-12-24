"""Tests de la délivrance."""

from datetime import date, datetime

import pytest

from infirmerie.erreurs import QuantiteInvalide
from infirmerie.modeles import (
    Consultation,
    Delivrance,
    DemandeDelivrance,
    LigneDelivrance,
    Lot,
    Medicament,
)
from infirmerie.stockage import DepotSqlite


def test_demande_quantite_nulle_refusee() -> None:
    """Une demande de quantité nulle est refusée."""
    with pytest.raises(QuantiteInvalide):
        DemandeDelivrance(1, 0)


def test_ligne_quantite_nulle_refusee() -> None:
    """Une ligne de délivrance de quantité nulle est refusée."""
    with pytest.raises(QuantiteInvalide):
        LigneDelivrance(1, 1, "PARA-25A", "Paracétamol", "500 mg", 0, "comprimé")


def _enregistrer(
    depot: DepotSqlite, consultation: Consultation, medicament: Medicament, lot: Lot
) -> Delivrance:
    """Enregistre une délivrance de 2 unités du lot, le 26/11/2026 à 10 h."""
    assert consultation.id is not None
    assert medicament.id is not None
    assert lot.id is not None
    ligne = LigneDelivrance(
        medicament.id,
        lot.id,
        lot.numero_lot,
        medicament.nom,
        medicament.dosage.libelle,
        2,
        "comprimé",
    )
    moment = datetime(2026, 11, 26, 10, 0)
    delivrance = Delivrance(consultation.id, moment, "Aïssata Maïga", [ligne])
    return depot.ajouter_delivrance(delivrance)


def test_delivrance_enregistree_avec_ses_lignes(
    depot: DepotSqlite,
    consultation_amina: Consultation,
    paracetamol: Medicament,
    lots_paracetamol: list[Lot],
) -> None:
    """Une délivrance d'une ligne est relue avec son id et celui de sa ligne."""
    enregistree = _enregistrer(depot, consultation_amina, paracetamol, lots_paracetamol[1])
    assert consultation_amina.id is not None
    relues = depot.delivrances_de_la_consultation(consultation_amina.id)
    assert len(relues) == 1
    assert relues[0].id == enregistree.id
    assert len(relues[0].lignes) == 1
    assert relues[0].lignes[0].id is not None
    assert relues[0].lignes[0].quantite == 2


def test_lignes_entre_bornes_incluses(
    depot: DepotSqlite,
    consultation_amina: Consultation,
    paracetamol: Medicament,
    lots_paracetamol: list[Lot],
) -> None:
    """Une délivrance du 26/11 est trouvée ce jour-là et absente du 27 au 30."""
    _enregistrer(depot, consultation_amina, paracetamol, lots_paracetamol[1])
    trouvees = depot.lignes_delivrance_entre(date(2026, 11, 26), date(2026, 11, 26))
    assert len(trouvees) == 1
    assert trouvees[0].matricule == "INF-2304096"
    assert depot.lignes_delivrance_entre(date(2026, 11, 27), date(2026, 11, 30)) == []
