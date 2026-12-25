"""Tests de l'interface : mise en forme, écrans du socle."""

import asyncio
from datetime import date, datetime
from typing import ClassVar

import pytest
from textual.app import ComposeResult
from textual.widgets import Button, Input, ListView, Static

from infirmerie.affichage import EcranAccueil, EcranAVenir, EcranDemarrage, InfirmerieApp
from infirmerie.erreurs import DonneeInvalide
from infirmerie.modeles import IssueConsultation
from infirmerie.services import Registre
from infirmerie.ui.base import EcranBase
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


class _EcranLong(EcranBase):
    """Écran d'essai dont le contenu dépasse la hauteur de la fenêtre."""

    TITRE: ClassVar[str] = "Essai"

    def composer_contenu(self) -> ComposeResult:
        """Douze champs puis un bouton, sans conteneur défilant propre à l'écran."""
        for numero in range(12):
            yield Input(id=f"champ-{numero}")
        yield Button("Enregistrer", id="enregistrer")


def test_contenu_plus_haut_que_la_fenetre_defile(registre: Registre) -> None:
    """En 80×24, Tab fait défiler le contenu jusqu'au dernier bouton, qui devient visible."""

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test(size=(80, 24)) as pilote:
            await pilote.pause()
            await app.push_screen(_EcranLong(app.contexte))
            await pilote.pause()
            contenu = app.screen.query_one("#contenu")
            bouton = app.screen.query_one("#enregistrer", Button)
            assert not contenu.region.contains_region(bouton.region)
            for _ in range(20):
                if app.focused is bouton:
                    break
                await pilote.press("tab")
            await pilote.pause()
            await pilote.pause()
            assert app.focused is bouton
            assert contenu.region.contains_region(bouton.region)

    asyncio.run(scenario())


def _texte(app: InfirmerieApp, selecteur: str) -> str:
    """Texte affiché par le Static choisi dans l'écran courant."""
    return str(app.screen.query_one(selecteur, Static).content)


def test_demarrage_refuse_un_nom_vide(registre: Registre) -> None:
    """Valider sans nom affiche le message et reste sur l'écran de démarrage."""

    async def scenario() -> None:
        app = InfirmerieApp(registre)
        async with app.run_test() as pilote:
            await pilote.pause()
            await pilote.click("#commencer")
            await pilote.pause()
            assert isinstance(app.screen, EcranDemarrage)
            assert _texte(app, "#erreur") == "Saisissez votre nom pour commencer."

    asyncio.run(scenario())


def test_demarrage_avec_un_nom_ouvre_l_accueil(registre: Registre) -> None:
    """Un nom saisi est rangé dans le contexte et l'accueil s'affiche."""

    async def scenario() -> None:
        app = InfirmerieApp(registre)
        async with app.run_test() as pilote:
            await pilote.pause()
            app.screen.query_one("#champ-agent", Input).value = "  Aïssata Maïga "
            await pilote.click("#commencer")
            await pilote.pause()
            assert isinstance(app.screen, EcranAccueil)
            assert app.contexte.agent == "Aïssata Maïga"

    asyncio.run(scenario())


def test_accueil_affiche_l_agent(registre: Registre) -> None:
    """Avec l'agent fourni, le bandeau de l'accueil porte son nom et la date du jour."""

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test() as pilote:
            await pilote.pause()
            assert _texte(app, "#bandeau") == "Accueil · 26/11/2026 · Agent : Aïssata Maïga"

    asyncio.run(scenario())


@pytest.mark.usefixtures("lots_paracetamol", "consultation_amina")
def test_accueil_resume_du_jour(registre: Registre) -> None:
    """Une consultation aujourd'hui et le lot PARA-24X périmé apparaissent dans le résumé."""

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test() as pilote:
            await pilote.pause()
            resume = _texte(app, "#resume")
            assert "Consultations du jour : 1" in resume
            assert "Lots périmés : 1" in resume

    asyncio.run(scenario())
