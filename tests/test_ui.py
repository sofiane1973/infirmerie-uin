"""Tests de l'interface : mise en forme, écrans du socle."""

from datetime import date, datetime

import pytest

from infirmerie.erreurs import DonneeInvalide
from infirmerie.modeles import IssueConsultation
from infirmerie.ui.formatage import formater_date, formater_date_heure, libelle_issue, lire_date


def test_formater_date() -> None:
    """Les dates s'écrivent à la française, l'heure sans les secondes."""
    assert formater_date(date(2026, 11, 26)) == "26/11/2026"
    assert formater_date_heure(datetime(2026, 11, 26, 10, 18, 42)) == "26/11/2026 10:18"


def test_lire_date() -> None:
    """Une date JJ/MM/AAAA entourée d'espaces est lue."""
    assert lire_date(" 26/11/2026 ") == date(2026, 11, 26)


@pytest.mark.parametrize("texte", ["31/02/2026", "2026-11-26"])
def test_lire_date_invalide(texte: str) -> None:
    """Une date qui n'existe pas, ou écrite dans un autre format, est refusée."""
    with pytest.raises(DonneeInvalide, match="JJ/MM/AAAA"):
        lire_date(texte)


def test_libelle_issue() -> None:
    """Chaque issue a un libellé lisible."""
    assert libelle_issue(IssueConsultation.PREMIERS_SOINS) == "Premiers soins"
