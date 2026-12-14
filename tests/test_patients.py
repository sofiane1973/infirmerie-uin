"""Tests des patients : code de filière, matricule et modèle Patient."""

import pytest

from infirmerie.erreurs import DonneeInvalide
from infirmerie.modeles import code_filiere


@pytest.mark.parametrize(
    ("filiere", "code"),
    [("Informatique", "INF"), ("Économie", "ECO"), ("Génie civil", "GEN")],
)
def test_code_filiere_trois_premieres_lettres(filiere: str, code: str) -> None:
    """Le code est fait des trois premières lettres, sans accents, en majuscules."""
    assert code_filiere(filiere) == code


def test_code_filiere_trop_courte_refusee() -> None:
    """Une filière de moins de trois lettres est refusée."""
    with pytest.raises(DonneeInvalide, match="au moins trois lettres"):
        code_filiere("IA")


def test_code_filiere_per_reserve() -> None:
    """Le code PER est réservé au personnel."""
    with pytest.raises(DonneeInvalide, match="réservé au personnel"):
        code_filiere("Perfectionnement")
