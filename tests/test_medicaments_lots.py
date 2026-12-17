"""Tests des médicaments, des lots et des mouvements de stock."""

import pytest

from infirmerie.erreurs import DonneeInvalide
from infirmerie.modeles import Dosage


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
