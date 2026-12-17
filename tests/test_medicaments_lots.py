"""Tests des médicaments, des lots et des mouvements de stock."""

import sqlite3
from datetime import date, datetime

import pytest

from infirmerie.erreurs import (
    DonneeInvalide,
    Introuvable,
    QuantiteInvalide,
    StockInsuffisant,
)
from infirmerie.horloge import HorlogeFixe
from infirmerie.modeles import (
    Conditionnement,
    Dosage,
    EtatLot,
    Lot,
    Medicament,
    MouvementStock,
    TypeMouvement,
    lire_peremption,
    stock_disponible,
    stock_total,
)
from infirmerie.services import CatalogueService
from infirmerie.stockage import DepotSqlite


def test_libelle_du_dosage() -> None:
    """Le libellé du dosage s'écrit sans décimale inutile."""
    assert Dosage(500, "mg").libelle == "500 mg"
    assert Dosage(250, "mg", "5 ml").libelle == "250 mg/5 ml"


@pytest.mark.parametrize("valeur", [0, -5])
def test_dosage_negatif_refuse(valeur: float) -> None:
    """Un dosage nul ou négatif est refusé."""
    with pytest.raises(DonneeInvalide):
        Dosage(valeur, "mg")


def test_unite_inconnue_refusee() -> None:
    """Une unité qui n'est pas dans la liste est refusée."""
    with pytest.raises(DonneeInvalide):
        Dosage(500, "mgg")


def test_presentation_plaquettes_et_unites() -> None:
    """118 comprimés en plaquettes de 10 donnent 11 plaquettes et 8 comprimés."""
    assert Conditionnement("plaquette", 10).presentation(118) == (11, 8)


def test_conditionnement_vide_refuse() -> None:
    """Un conditionnement de zéro unité est refusé."""
    with pytest.raises(DonneeInvalide):
        Conditionnement("plaquette", 0)


def test_medicament_libelle() -> None:
    """Le libellé réunit le nom nettoyé et le dosage."""
    medicament = Medicament("  Paracétamol ", "comprimé", Dosage(500, "mg"), "comprimé")
    assert medicament.nom == "Paracétamol"
    assert medicament.libelle == "Paracétamol 500 mg"


def test_nom_medicament_vide_refuse() -> None:
    """Un nom fait d'espaces est refusé."""
    with pytest.raises(DonneeInvalide):
        Medicament("   ", "comprimé", Dosage(500, "mg"), "comprimé")


def test_seuil_negatif_refuse() -> None:
    """Un seuil minimal négatif est refusé."""
    with pytest.raises(DonneeInvalide):
        Medicament("Paracétamol", "comprimé", Dosage(500, "mg"), "comprimé", seuil_minimal=-1)


def _lot(**champs: object) -> Lot:
    """Fabrique un lot de 40 unités périmant le 13/12/2026."""
    valeurs: dict[str, object] = {
        "medicament_id": 1,
        "numero_lot": "L-001",
        "quantite_initiale": 40,
        "date_reception": date(2026, 11, 1),
        "date_peremption": date(2026, 12, 13),
    }
    valeurs.update(champs)
    return Lot(**valeurs)  # type: ignore[arg-type]


def test_lot_perime_la_veille() -> None:
    """Un lot est périmé le lendemain de sa date, pas le jour même."""
    lot = _lot(date_peremption=date(2026, 11, 25))
    assert lot.est_perime(date(2026, 11, 26))
    assert not lot.est_perime(date(2026, 11, 25))


def test_lot_en_quarantaine_non_delivrable() -> None:
    """Un lot en quarantaine n'est pas délivrable, même non périmé et non vide."""
    lot = _lot(etat=EtatLot.QUARANTINE)
    assert not lot.est_delivrable(date(2026, 11, 26))


def test_quantite_restante_par_defaut() -> None:
    """Sans quantité restante, elle vaut la quantité initiale."""
    assert _lot().quantite_restante == 40


def test_quantite_restante_hors_limites() -> None:
    """Une quantité restante supérieure à l'initiale est refusée."""
    with pytest.raises(QuantiteInvalide):
        _lot(quantite_restante=41)


def test_jours_avant_peremption() -> None:
    """Du 26/11/2026 au 13/12/2026, il reste 17 jours."""
    assert _lot().jours_avant_peremption(date(2026, 11, 26)) == 17


def test_prelever_plus_que_le_restant() -> None:
    """Prélever plus que le restant est refusé et le lot reste intact."""
    lot = _lot()
    with pytest.raises(StockInsuffisant):
        lot.prelever(50)
    assert lot.quantite_restante == 40


def test_prelever_zero_refuse() -> None:
    """Prélever zéro est refusé."""
    with pytest.raises(QuantiteInvalide):
        _lot().prelever(0)


def test_lire_peremption() -> None:
    """Une péremption MM/AAAA donne le dernier jour du mois, bissextile compris."""
    assert lire_peremption("04/2027") == date(2027, 4, 30)
    assert lire_peremption("02/2028") == date(2028, 2, 29)


@pytest.mark.parametrize("texte", ["13/2027", "4/2027", "04-2027", "", "avril 2027"])
def test_lire_peremption_invalide(texte: str) -> None:
    """Un texte qui n'a pas la forme MM/AAAA est refusé."""
    with pytest.raises(DonneeInvalide):
        lire_peremption(texte)


def test_stock_disponible_et_total() -> None:
    """Un lot périmé compte dans le total, pas dans le stock disponible."""
    lots = [
        _lot(numero_lot="L-1", quantite_initiale=10, date_peremption=date(2026, 11, 25)),
        _lot(numero_lot="L-2", quantite_initiale=78),
        _lot(numero_lot="L-3", quantite_initiale=40),
    ]
    assert stock_disponible(lots, date(2026, 11, 26)) == 118
    assert stock_total(lots) == 128


def test_mouvement_incoherent_refuse() -> None:
    """Un mouvement dont avant + quantité ne donne pas après est refusé."""
    with pytest.raises(QuantiteInvalide):
        MouvementStock(
            lot_id=1,
            type_mouvement=TypeMouvement.DELIVRANCE,
            quantite=-5,
            quantite_avant=40,
            quantite_apres=30,
            horodatage=datetime(2026, 11, 26, 10, 0),
            agent="Infirmier",
        )


def _paracetamol() -> Medicament:
    """Fabrique un paracétamol 500 mg en plaquettes de 10."""
    return Medicament(
        "Paracétamol",
        "comprimé",
        Dosage(500, "mg"),
        "comprimé",
        seuil_minimal=20,
        conditionnement=Conditionnement("plaquette", 10),
    )


def test_ajouter_et_trouver_medicament(depot: DepotSqlite) -> None:
    """Un médicament enregistré reçoit un id et se relit à l'identique."""
    medicament = depot.ajouter_medicament(_paracetamol())
    assert medicament.id is not None
    relu = depot.trouver_medicament(medicament.id)
    assert relu is not None
    assert relu.libelle == "Paracétamol 500 mg"
    assert relu.conditionnement == Conditionnement("plaquette", 10)


def test_trouver_medicament_absent(depot: DepotSqlite) -> None:
    """Un identifiant inconnu donne None."""
    assert depot.trouver_medicament(99) is None


def test_rechercher_medicaments(depot: DepotSqlite) -> None:
    """La recherche « para » ne trouve que le paracétamol."""
    depot.ajouter_medicament(_paracetamol())
    depot.ajouter_medicament(Medicament("Ibuprofène", "comprimé", Dosage(400, "mg"), "comprimé"))
    assert [m.nom for m in depot.rechercher_medicaments("para")] == ["Paracétamol"]


def test_modifier_medicament_inconnu(depot: DepotSqlite) -> None:
    """Modifier un médicament qui n'existe pas lève Introuvable."""
    inconnu = Medicament("Aspirine", "comprimé", Dosage(500, "mg"), "comprimé", id=99)
    with pytest.raises(Introuvable):
        depot.modifier_medicament(inconnu)


def test_lots_delivrables_tries_par_peremption(
    depot: DepotSqlite, paracetamol: Medicament, lots_paracetamol: list[Lot]
) -> None:
    """Au 26/11/2026, PARA-25A passe avant PARA-25B et PARA-24X est écarté."""
    assert paracetamol.id is not None
    lots = depot.lots_delivrables(paracetamol.id, date(2026, 11, 26))
    assert [lot.numero_lot for lot in lots] == ["PARA-25A", "PARA-25B"]


def test_mettre_a_jour_lot(depot: DepotSqlite, lots_paracetamol: list[Lot]) -> None:
    """La quantité restante et l'état modifiés sont bien relus."""
    lot = lots_paracetamol[1]
    lot.quantite_restante = 70
    lot.etat = EtatLot.QUARANTINE
    depot.mettre_a_jour_lot(lot)
    assert lot.id is not None
    relu = depot.trouver_lot(lot.id)
    assert relu is not None
    assert relu.quantite_restante == 70
    assert relu.etat == EtatLot.QUARANTINE


def test_lot_sans_medicament_refuse(depot: DepotSqlite) -> None:
    """La clé étrangère refuse un lot dont le médicament n'existe pas."""
    lot = Lot(99, "X-1", 10, date(2026, 11, 1), date(2027, 11, 1))
    with pytest.raises(sqlite3.IntegrityError):
        depot.ajouter_lot(lot)


def test_mouvement_enregistre_et_relu(depot: DepotSqlite, lots_paracetamol: list[Lot]) -> None:
    """Un mouvement de réception est relu avec le même horodatage."""
    lot = lots_paracetamol[2]
    assert lot.id is not None
    moment = datetime(2026, 11, 2, 9, 30)
    depot.enregistrer_mouvement(
        MouvementStock(
            lot_id=lot.id,
            type_mouvement=TypeMouvement.RECEPTION,
            quantite=40,
            quantite_avant=0,
            quantite_apres=40,
            horodatage=moment,
            agent="Infirmier",
            reference="REC-1",
        )
    )
    mouvements = depot.mouvements_du_lot(lot.id)
    assert len(mouvements) == 1
    assert mouvements[0].horodatage == moment
    assert mouvements[0].type_mouvement == TypeMouvement.RECEPTION


@pytest.fixture
def catalogue(depot: DepotSqlite, horloge: HorlogeFixe) -> CatalogueService:
    """Service de catalogue sur la base de test, horloge arrêtée au 26/11/2026."""
    return CatalogueService(depot, horloge)


def test_reception_calcule_la_quantite_et_le_mouvement(
    depot: DepotSqlite, catalogue: CatalogueService, paracetamol: Medicament
) -> None:
    """12 plaquettes de 10 donnent un lot de 120 et un seul mouvement de réception."""
    assert paracetamol.id is not None
    lot = catalogue.recevoir_lot(paracetamol.id, "PARA-26C", 12, "04/2028", "Infirmier")
    assert lot.id is not None
    assert lot.quantite_initiale == 120
    assert lot.date_reception == date(2026, 11, 26)
    mouvements = depot.mouvements_du_lot(lot.id)
    assert len(mouvements) == 1
    assert mouvements[0].type_mouvement == TypeMouvement.RECEPTION
    assert mouvements[0].reference == f"REC-{lot.id}"


def test_reception_sans_conditionnement(catalogue: CatalogueService) -> None:
    """Un sirop sans conditionnement : 16 flacons reçus donnent un lot de 16."""
    sirop = catalogue.ajouter_medicament(
        Medicament("Sirop", "sirop", Dosage(250, "mg", "5 ml"), "flacon")
    )
    assert sirop.id is not None
    lot = catalogue.recevoir_lot(sirop.id, "SIR-1", 16, "06/2027", "Infirmier")
    assert lot.quantite_initiale == 16


def test_reception_lot_en_double_rien_n_est_ecrit(
    depot: DepotSqlite,
    catalogue: CatalogueService,
    paracetamol: Medicament,
    lots_paracetamol: list[Lot],
) -> None:
    """Recevoir PARA-25A une seconde fois est refusé : le médicament garde 3 lots."""
    assert paracetamol.id is not None
    with pytest.raises(DonneeInvalide):
        catalogue.recevoir_lot(paracetamol.id, "PARA-25A", 5, "04/2028", "Infirmier")
    assert len(depot.lots_du_medicament(paracetamol.id)) == 3


def test_reception_peremption_invalide(
    depot: DepotSqlite, catalogue: CatalogueService, paracetamol: Medicament
) -> None:
    """Une péremption « 2027-04 » est refusée et aucun lot n'est créé."""
    assert paracetamol.id is not None
    with pytest.raises(DonneeInvalide):
        catalogue.recevoir_lot(paracetamol.id, "PARA-26D", 5, "2027-04", "Infirmier")
    assert depot.lots_du_medicament(paracetamol.id) == []


def test_medicament_en_double_refuse(catalogue: CatalogueService, paracetamol: Medicament) -> None:
    """« paracétamol », « Comprimé », 500 mg existe déjà sous une autre casse."""
    doublon = Medicament("paracétamol", "Comprimé", Dosage(500, "mg"), "comprimé")
    with pytest.raises(DonneeInvalide):
        catalogue.ajouter_medicament(doublon)


def test_stock_disponible_ignore_le_lot_perime(
    catalogue: CatalogueService, paracetamol: Medicament, lots_paracetamol: list[Lot]
) -> None:
    """Au 26/11/2026, le lot périmé compte dans le total mais pas dans le disponible."""
    assert paracetamol.id is not None
    assert catalogue.stock_disponible(paracetamol.id) == 118
    assert catalogue.stock_total(paracetamol.id) == 128


def test_consulter_medicament_inconnu(catalogue: CatalogueService) -> None:
    """Consulter un identifiant inconnu lève Introuvable."""
    with pytest.raises(Introuvable):
        catalogue.consulter(99)
