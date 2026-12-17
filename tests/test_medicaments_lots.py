"""Tests des médicaments, des lots et des mouvements de stock."""

from datetime import date

import pytest

from infirmerie.erreurs import DonneeInvalide, QuantiteInvalide, StockInsuffisant
from infirmerie.modeles import Conditionnement, Dosage, EtatLot, Lot, Medicament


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
