"""Tests des écrans du stock."""

import asyncio

import pytest
from textual.widgets import Button, DataTable, Input, ListView, Static

from infirmerie.affichage import InfirmerieApp
from infirmerie.modeles import Conditionnement, Lot, Medicament
from infirmerie.services import Registre
from infirmerie.ui.ecrans_stock import (
    EcranMedicaments,
    FormulaireMedicament,
    FormulaireReceptionLot,
)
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


def _texte(app: InfirmerieApp, selecteur: str) -> str:
    """Texte affiché par le Static choisi dans l'écran courant."""
    return str(app.screen.query_one(selecteur, Static).content)


def test_liste_des_medicaments(registre: Registre, lots_paracetamol: list[Lot]) -> None:
    """La liste affiche le paracétamol avec son stock disponible."""

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test(size=(120, 40)) as pilote:
            await pilote.pause()
            app.push_screen(EcranMedicaments(app.contexte))
            await pilote.pause()
            ecran = app.screen
            assert isinstance(ecran, EcranMedicaments)
            table = ecran.query_one("#table-medicaments", DataTable)
            assert table.row_count == 1
            assert table.get_row_at(0)[2] == "118 comprimés (11 plaquettes + 8)"

    asyncio.run(scenario())


def test_lots_suivent_le_curseur(registre: Registre, lots_paracetamol: list[Lot]) -> None:
    """Le tableau des lots montre les trois lots du médicament sous le curseur."""

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test(size=(120, 40)) as pilote:
            await pilote.pause()
            app.push_screen(EcranMedicaments(app.contexte))
            await pilote.pause()
            await pilote.pause()
            lots = app.screen.query_one("#table-lots", DataTable)
            assert lots.row_count == 3
            assert lots.get_row_at(0)[0] == "PARA-24X"
            assert lots.get_row_at(0)[3] == "Périmé"
            assert lots.get_row_at(1)[3] == "Disponible"

    asyncio.run(scenario())


def test_entree_medicaments_du_menu(registre: Registre) -> None:
    """L'entrée 5 du menu ouvre l'écran des médicaments."""

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test(size=(120, 40)) as pilote:
            await pilote.pause()
            menu = app.screen.query_one("#menu", ListView)
            menu.focus()
            menu.index = 4
            await pilote.press("enter")
            await pilote.pause()
            assert isinstance(app.screen, EcranMedicaments)

    asyncio.run(scenario())


def test_reception_par_le_formulaire(registre: Registre, lots_paracetamol: list[Lot]) -> None:
    """Recevoir 12 plaquettes ajoute 120 comprimés au stock affiché."""

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test(size=(120, 40)) as pilote:
            await pilote.pause()
            app.push_screen(EcranMedicaments(app.contexte))
            await pilote.pause()
            app.screen.query_one("#table-medicaments", DataTable).focus()
            await pilote.pause()
            await pilote.press("l")
            await pilote.pause()
            assert isinstance(app.screen, FormulaireReceptionLot)
            app.screen.query_one("#champ-numero", Input).value = "PARA-26A"
            app.screen.query_one("#champ-nombre", Input).value = "12"
            app.screen.query_one("#champ-peremption", Input).value = "04/2028"
            app.screen.query_one("#bouton-enregistrer", Button).press()
            await pilote.pause()
            assert isinstance(app.screen, EcranMedicaments)
            table = app.screen.query_one("#table-medicaments", DataTable)
            assert table.get_row_at(0)[2] == "238 comprimés (23 plaquettes + 8)"

    asyncio.run(scenario())


def test_reception_peremption_invalide(registre: Registre, lots_paracetamol: list[Lot]) -> None:
    """Une péremption « 2028-04 » est refusée : on reste sur le formulaire."""

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test(size=(120, 40)) as pilote:
            await pilote.pause()
            app.push_screen(EcranMedicaments(app.contexte))
            await pilote.pause()
            app.screen.query_one("#table-medicaments", DataTable).focus()
            await pilote.pause()
            await pilote.press("l")
            await pilote.pause()
            app.screen.query_one("#champ-numero", Input).value = "PARA-26A"
            app.screen.query_one("#champ-nombre", Input).value = "12"
            app.screen.query_one("#champ-peremption", Input).value = "2028-04"
            app.screen.query_one("#bouton-enregistrer", Button).press()
            await pilote.pause()
            assert isinstance(app.screen, FormulaireReceptionLot)
            assert "MM/AAAA" in _texte(app, "#erreur")

    asyncio.run(scenario())


def test_nouveau_medicament(registre: Registre, paracetamol: Medicament) -> None:
    """Créer l'ibuprofène porte la liste à deux lignes."""

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test(size=(120, 40)) as pilote:
            await pilote.pause()
            app.push_screen(EcranMedicaments(app.contexte))
            await pilote.pause()
            app.screen.query_one("#table-medicaments", DataTable).focus()
            await pilote.pause()
            await pilote.press("n")
            await pilote.pause()
            assert isinstance(app.screen, FormulaireMedicament)
            app.screen.query_one("#champ-nom", Input).value = "Ibuprofène"
            app.screen.query_one("#champ-forme", Input).value = "comprimé"
            app.screen.query_one("#champ-dosage", Input).value = "400"
            app.screen.query_one("#champ-unite-reference", Input).value = "comprimé"
            app.screen.query_one("#champ-conditionnement", Input).value = "plaquette"
            app.screen.query_one("#champ-unites", Input).value = "10"
            app.screen.query_one("#bouton-enregistrer", Button).press()
            await pilote.pause()
            assert isinstance(app.screen, EcranMedicaments)
            table = app.screen.query_one("#table-medicaments", DataTable)
            assert table.row_count == 2

    asyncio.run(scenario())


def test_modifier_medicament(registre: Registre, paracetamol: Medicament) -> None:
    """Modifier le seuil du paracétamol à 30 met à jour la colonne Seuil."""

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test(size=(120, 40)) as pilote:
            await pilote.pause()
            app.push_screen(EcranMedicaments(app.contexte))
            await pilote.pause()
            app.screen.query_one("#table-medicaments", DataTable).focus()
            await pilote.pause()
            await pilote.press("e")
            await pilote.pause()
            assert isinstance(app.screen, FormulaireMedicament)
            assert app.screen.query_one("#champ-nom", Input).value == "Paracétamol"
            app.screen.query_one("#champ-seuil", Input).value = "30"
            app.screen.query_one("#bouton-enregistrer", Button).press()
            await pilote.pause()
            assert isinstance(app.screen, EcranMedicaments)
            table = app.screen.query_one("#table-medicaments", DataTable)
            assert table.get_row_at(0)[3] == "30"

    asyncio.run(scenario())


def test_dosage_invalide(registre: Registre) -> None:
    """Un dosage « abc » affiche le message de saisie."""

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test(size=(120, 40)) as pilote:
            await pilote.pause()
            app.push_screen(EcranMedicaments(app.contexte))
            await pilote.pause()
            app.screen.query_one("#table-medicaments", DataTable).focus()
            await pilote.pause()
            await pilote.press("n")
            await pilote.pause()
            app.screen.query_one("#champ-dosage", Input).value = "abc"
            app.screen.query_one("#bouton-enregistrer", Button).press()
            await pilote.pause()
            assert isinstance(app.screen, FormulaireMedicament)
            assert _texte(app, "#erreur") == "Dosage : saisissez un nombre."

    asyncio.run(scenario())


def test_recherche_sans_resultat(registre: Registre, lots_paracetamol: list[Lot]) -> None:
    """Une recherche sans résultat vide les lots et désélectionne le médicament."""

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test(size=(120, 40)) as pilote:
            await pilote.pause()
            app.push_screen(EcranMedicaments(app.contexte))
            await pilote.pause()
            await pilote.pause()
            ecran = app.screen
            assert isinstance(ecran, EcranMedicaments)
            assert ecran.medicament_id is not None
            ecran.query_one("#champ-recherche", Input).value = "zzz"
            await pilote.pause()
            await pilote.pause()
            assert ecran.query_one("#table-medicaments", DataTable).row_count == 0
            assert ecran.query_one("#table-lots", DataTable).row_count == 0
            assert ecran.medicament_id is None
            ecran.query_one("#table-medicaments", DataTable).focus()
            await pilote.pause()
            await pilote.press("e")
            await pilote.pause()
            assert isinstance(app.screen, EcranMedicaments)
            assert _texte(app, "#erreur") == "Sélectionnez d'abord un médicament."

    asyncio.run(scenario())
