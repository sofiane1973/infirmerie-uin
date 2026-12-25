"""Tests de l'interface du stock."""

import pytest

from infirmerie.modeles import Conditionnement
from infirmerie.ui.formatage import formater_quantite

PLAQUETTE = Conditionnement("plaquette", 10)


@pytest.mark.parametrize(
    ("quantite", "unite", "conditionnement", "attendu"),
    [
        (118, "comprimé", PLAQUETTE, "118 comprimés (11 plaquettes + 8)"),
        (120, "comprimé", PLAQUETTE, "120 comprimés (12 plaquettes)"),
        (10, "comprimé", PLAQUETTE, "10 comprimés (1 plaquette)"),
        (8, "comprimé", PLAQUETTE, "8 comprimés"),
        (16, "flacon", None, "16 flacons"),
        (1, "comprimé", None, "1 comprimé"),
        (0, "comprimé", PLAQUETTE, "0 comprimé"),
    ],
)
def test_formater_quantite(
    quantite: int, unite: str, conditionnement: Conditionnement | None, attendu: str
) -> None:
    """La quantité s'écrit avec son conditionnement, au singulier ou au pluriel."""
    assert formater_quantite(quantite, unite, conditionnement) == attendu
