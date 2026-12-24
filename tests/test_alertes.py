"""Tests des alertes : stocks bas, péremptions proches et lots périmés."""

from datetime import date

import pytest

from infirmerie.erreurs import DonneeInvalide
from infirmerie.horloge import HorlogeFixe
from infirmerie.modeles import (
    CategoriePatient,
    Dosage,
    EtatLot,
    IssueConsultation,
    Lot,
    Medicament,
    NiveauAlerte,
    Patient,
)
from infirmerie.services import AlerteService, Registre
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


def test_peremption_proche_dans_la_fenetre(
    depot: DepotSqlite, alertes: AlerteService, paracetamol: Medicament
) -> None:
    """Un lot qui périme le 13/12/2026 est signalé ; un lot à 45 jours ne l'est pas."""
    _recevoir(depot, paracetamol, 40, date(2026, 12, 13), "PARA-PROCHE")
    _recevoir(depot, paracetamol, 40, date(2027, 1, 10), "PARA-LOIN")

    [alerte] = alertes.lots_proches_peremption()

    assert alerte.numero_lot == "PARA-PROCHE"
    assert alerte.message == "Expire dans 17 jours."


def test_lot_perime_signale(alertes: AlerteService, lots_paracetamol: list[Lot]) -> None:
    """PARA-24X, périmé le 31/10/2026, donne une alerte PERIME de quantité 10."""
    [alerte] = alertes.lots_perimes()

    assert alerte.niveau == NiveauAlerte.PERIME
    assert alerte.lot_id == lots_paracetamol[0].id
    assert alerte.quantite == 10
    assert alerte.message == "Date de péremption dépassée (31/10/2026)."


def test_lot_vide_jamais_signale(
    depot: DepotSqlite, alertes: AlerteService, paracetamol: Medicament
) -> None:
    """Un lot périmé dont il ne reste rien ne donne aucune alerte."""
    assert paracetamol.id is not None
    depot.ajouter_lot(Lot(paracetamol.id, "VIDE-1", 10, date(2026, 1, 5), date(2026, 10, 31), 0))

    assert alertes.lots_perimes() == []


def test_jours_negatif_refuse(alertes: AlerteService) -> None:
    """Une fenêtre de -1 jour est refusée."""
    with pytest.raises(DonneeInvalide, match="positif ou nul"):
        alertes.lots_proches_peremption(-1)


@pytest.mark.usefixtures("lots_paracetamol")
def test_toutes_dans_l_ordre_perime_stock_delai(depot: DepotSqlite, alertes: AlerteService) -> None:
    """PARA-24X périmé, puis l'ibuprofène sous son seuil, puis son lot proche de la péremption."""
    ibuprofene = depot.ajouter_medicament(
        Medicament("Ibuprofène", "comprimé", Dosage(400, "mg"), "comprimé", seuil_minimal=30)
    )
    _recevoir(depot, ibuprofene, 12, date(2026, 12, 13))

    niveaux = [alerte.niveau for alerte in alertes.toutes()]

    assert niveaux == [NiveauAlerte.PERIME, NiveauAlerte.STOCK, NiveauAlerte.DELAI]


def test_marquer_perimes_passe_a_expired(
    depot: DepotSqlite, alertes: AlerteService, lots_paracetamol: list[Lot]
) -> None:
    """Le premier appel marque PARA-24X ; le second ne trouve plus rien à marquer."""
    perime = lots_paracetamol[0]
    assert perime.id is not None

    assert alertes.marquer_perimes("Aïssata Maïga") == 1
    relu = depot.trouver_lot(perime.id)
    assert relu is not None
    assert relu.etat == EtatLot.EXPIRED
    assert alertes.marquer_perimes("Aïssata Maïga") == 0


def test_registre_partage_le_meme_depot(registre: Registre) -> None:
    """Un patient ajouté par registre.patients est connu de registre.consultations."""
    patient = registre.patients.ajouter(
        Patient("PER-2304011", "Garba", "Hamani", CategoriePatient.PERSONNEL, fonction="Vigile")
    )
    assert patient.id is not None

    consultation = registre.consultations.creer(
        patient.id, "Douleur au dos", IssueConsultation.MEDICAMENT, "Aïssata Maïga"
    )

    assert [c.id for c in registre.consultations.historique(patient.id)] == [consultation.id]
