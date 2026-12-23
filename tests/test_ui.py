"""Tests de l'interface : mise en forme, écrans du socle."""

import asyncio
from datetime import date, datetime

import pytest
from textual.widgets import ListView

from infirmerie.affichage import EcranAccueil, EcranAVenir, InfirmerieApp
from infirmerie.erreurs import DonneeInvalide
from infirmerie.modeles import IssueConsultation
from infirmerie.services import Registre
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


def test_application_demarre_et_affiche_le_menu(registre: Registre) -> None:
    """L'application démarre et affiche les huit entrées du menu."""

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test() as pilote:
            await pilote.pause()
            assert len(app.query("#menu ListItem")) == 8

    asyncio.run(scenario())


def test_entree_non_disponible_ecran_a_venir(registre: Registre) -> None:
    """Choisir « Alertes » affiche EcranAVenir tant que l'écran de B n'existe pas."""

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test() as pilote:
            await pilote.pause()
            menu = app.screen.query_one("#menu", ListView)
            menu.focus()
            menu.index = 6
            await pilote.press("enter")
            await pilote.pause()
            assert isinstance(app.screen, EcranAVenir)
            assert app.screen.titre == "Alertes"

    asyncio.run(scenario())


def test_echap_revient_a_l_accueil(registre: Registre) -> None:
    """Depuis l'entrée « Patients », Échap revient à l'accueil."""

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test() as pilote:
            await pilote.pause()
            app.ouvrir_entree(2)
            await pilote.pause()
            await pilote.press("escape")
            await pilote.pause()
            assert isinstance(app.screen, EcranAccueil)

    asyncio.run(scenario())
