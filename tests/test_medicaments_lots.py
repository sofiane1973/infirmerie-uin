"""Tests des médicaments, des lots et des mouvements de stock."""

import pytest

from infirmerie.erreurs import DonneeInvalide
from infirmerie.modeles import Conditionnement, Dosage, Medicament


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
