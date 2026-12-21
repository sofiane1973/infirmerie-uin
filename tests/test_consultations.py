"""Tests des consultations : issues, modèle Consultation, dépôt et service."""

import pytest

from infirmerie.erreurs import DonneeInvalide
from infirmerie.modeles import Orientation, PremiersSoins


def test_premiers_soins_vides_refuses() -> None:
    """Une description de premiers soins faite d'espaces est refusée."""
    with pytest.raises(DonneeInvalide, match="Décrivez les premiers soins"):
        PremiersSoins("  ")


def test_orientation_sans_etablissement() -> None:
    """RG18 : une orientation sans établissement est refusée."""
    with pytest.raises(DonneeInvalide, match="établissement d'orientation"):
        Orientation("")
