"""Tests de la délivrance."""

from datetime import date, datetime

import pytest

from infirmerie.erreurs import DonneeInvalide, QuantiteInvalide, StockInsuffisant
from infirmerie.horloge import HorlogeFixe
from infirmerie.modeles import (
    Consultation,
    Delivrance,
    DemandeDelivrance,
    Dosage,
    IssueConsultation,
    LigneDelivrance,
    Lot,
    Medicament,
    Orientation,
    Patient,
    StatutConsultation,
    TypeMouvement,
)
from infirmerie.services import ConsultationService, DelivranceService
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


@pytest.fixture
def delivrances(depot: DepotSqlite, horloge: HorlogeFixe) -> DelivranceService:
    """Service de délivrance sur la base de test, horloge au 26/11/2026 à 10 h."""
    return DelivranceService(depot, horloge)


def test_delivrance_ecrit_lignes_et_mouvements(
    depot: DepotSqlite,
    delivrances: DelivranceService,
    consultation_amina: Consultation,
    paracetamol: Medicament,
    lots_paracetamol: list[Lot],
) -> None:
    """80 comprimés : 78 sur PARA-25A et 2 sur PARA-25B, avec deux mouvements."""
    assert consultation_amina.id is not None
    assert paracetamol.id is not None
    delivrance = delivrances.delivrer(
        consultation_amina.id, [DemandeDelivrance(paracetamol.id, 80)], "Aïssata Maïga"
    )
    assert [(ligne.numero_lot, ligne.quantite) for ligne in delivrance.lignes] == [
        ("PARA-25A", 78),
        ("PARA-25B", 2),
    ]
    lot_a, lot_b = lots_paracetamol[1], lots_paracetamol[2]
    assert lot_a.id is not None
    assert lot_b.id is not None
    relu_a = depot.trouver_lot(lot_a.id)
    relu_b = depot.trouver_lot(lot_b.id)
    assert relu_a is not None
    assert relu_b is not None
    assert relu_a.quantite_restante == 0
    assert relu_b.quantite_restante == 38
    mouvement_a = depot.mouvements_du_lot(lot_a.id)[-1]
    mouvement_b = depot.mouvements_du_lot(lot_b.id)[-1]
    assert mouvement_a.type_mouvement == TypeMouvement.DELIVRANCE
    assert mouvement_a.reference == f"DEL-{delivrance.id}"
    assert (mouvement_a.quantite_avant, mouvement_a.quantite_apres) == (78, 0)
    assert (mouvement_b.quantite_avant, mouvement_b.quantite_apres) == (40, 38)


def test_delivrance_atomique(
    depot: DepotSqlite,
    delivrances: DelivranceService,
    consultation_amina: Consultation,
    paracetamol: Medicament,
    lots_paracetamol: list[Lot],
) -> None:
    """Un second médicament sans lot fait échouer toute la délivrance : rien n'est écrit."""
    assert consultation_amina.id is not None
    assert paracetamol.id is not None
    ibuprofene = depot.ajouter_medicament(
        Medicament("Ibuprofène", "comprimé", Dosage(400, "mg"), "comprimé")
    )
    assert ibuprofene.id is not None
    demandes = [DemandeDelivrance(paracetamol.id, 10), DemandeDelivrance(ibuprofene.id, 5)]
    with pytest.raises(StockInsuffisant):
        delivrances.delivrer(consultation_amina.id, demandes, "Aïssata Maïga")
    assert lots_paracetamol[1].id is not None
    relu = depot.trouver_lot(lots_paracetamol[1].id)
    assert relu is not None
    assert relu.quantite_restante == 78
    assert depot.delivrances_de_la_consultation(consultation_amina.id) == []


def test_ligne_garde_le_libelle(
    depot: DepotSqlite,
    delivrances: DelivranceService,
    consultation_amina: Consultation,
    paracetamol: Medicament,
    lots_paracetamol: list[Lot],
) -> None:
    """Renommer le médicament ne change pas la ligne déjà enregistrée (RG16)."""
    assert consultation_amina.id is not None
    assert paracetamol.id is not None
    delivrances.delivrer(
        consultation_amina.id, [DemandeDelivrance(paracetamol.id, 2)], "Aïssata Maïga"
    )
    paracetamol.nom = "Doliprane"
    depot.modifier_medicament(paracetamol)
    relues = delivrances.pour_consultation(consultation_amina.id)
    assert relues[0].lignes[0].libelle_medicament == "Paracétamol"


def test_delivrance_refusee_pour_orientation(
    depot: DepotSqlite,
    horloge: HorlogeFixe,
    delivrances: DelivranceService,
    patient_amina: Patient,
    paracetamol: Medicament,
    lots_paracetamol: list[Lot],
) -> None:
    """Une consultation d'issue Orientation ne donne lieu à aucune délivrance."""
    assert patient_amina.id is not None
    assert paracetamol.id is not None
    consultation = ConsultationService(depot, horloge).creer(
        patient_amina.id,
        "Fièvre",
        IssueConsultation.ORIENTATION,
        "Aïssata Maïga",
        detail=Orientation("Hôpital national"),
    )
    assert consultation.id is not None
    with pytest.raises(DonneeInvalide):
        delivrances.delivrer(
            consultation.id, [DemandeDelivrance(paracetamol.id, 2)], "Aïssata Maïga"
        )


def test_delivrance_refusee_si_annulee(
    depot: DepotSqlite,
    delivrances: DelivranceService,
    patient_amina: Patient,
    paracetamol: Medicament,
    lots_paracetamol: list[Lot],
) -> None:
    """Une consultation annulée ne donne lieu à aucune délivrance."""
    assert patient_amina.id is not None
    assert paracetamol.id is not None
    annulee = depot.ajouter_consultation(
        Consultation(
            patient_amina.id,
            datetime(2026, 11, 26, 10, 0),
            "Céphalées",
            IssueConsultation.MEDICAMENT,
            "Aïssata Maïga",
            statut=StatutConsultation.ANNULEE,
            motif_annulation="Saisie par erreur",
        )
    )
    assert annulee.id is not None
    with pytest.raises(DonneeInvalide):
        delivrances.delivrer(annulee.id, [DemandeDelivrance(paracetamol.id, 2)], "Aïssata Maïga")


@pytest.mark.parametrize("doublon", [False, True])
def test_demandes_vides_ou_en_double_refusees(
    delivrances: DelivranceService,
    consultation_amina: Consultation,
    paracetamol: Medicament,
    lots_paracetamol: list[Lot],
    doublon: bool,
) -> None:
    """Une liste vide, ou le même médicament demandé deux fois, est refusée."""
    assert consultation_amina.id is not None
    assert paracetamol.id is not None
    demandes = (
        [DemandeDelivrance(paracetamol.id, 1), DemandeDelivrance(paracetamol.id, 1)]
        if doublon
        else []
    )
    with pytest.raises(DonneeInvalide):
        delivrances.delivrer(consultation_amina.id, demandes, "Aïssata Maïga")


def test_apercu_n_ecrit_rien(
    depot: DepotSqlite,
    delivrances: DelivranceService,
    paracetamol: Medicament,
    lots_paracetamol: list[Lot],
) -> None:
    """L'aperçu de 80 comprimés annonce 78 + 2 sans toucher aux lots."""
    assert paracetamol.id is not None
    allocations = delivrances.apercu([DemandeDelivrance(paracetamol.id, 80)])
    assert [(a.lot.numero_lot, a.quantite) for a in allocations] == [
        ("PARA-25A", 78),
        ("PARA-25B", 2),
    ]
    assert lots_paracetamol[1].id is not None
    relu = depot.trouver_lot(lots_paracetamol[1].id)
    assert relu is not None
    assert relu.quantite_restante == 78


def test_lignes_entre_debut_apres_fin(delivrances: DelivranceService) -> None:
    """Une date de début après la date de fin est refusée."""
    with pytest.raises(DonneeInvalide):
        delivrances.lignes_entre(date(2026, 11, 27), date(2026, 11, 26))
