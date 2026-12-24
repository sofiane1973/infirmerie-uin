"""Tests de la délivrance."""

import pytest

from infirmerie.erreurs import QuantiteInvalide
from infirmerie.modeles import DemandeDelivrance, LigneDelivrance


def test_demande_quantite_nulle_refusee() -> None:
    """Une demande de quantité nulle est refusée."""
    with pytest.raises(QuantiteInvalide):
        DemandeDelivrance(1, 0)


def test_ligne_quantite_nulle_refusee() -> None:
    """Une ligne de délivrance de quantité nulle est refusée."""
    with pytest.raises(QuantiteInvalide):
        LigneDelivrance(1, 1, "PARA-25A", "Paracétamol", "500 mg", 0, "comprimé")
