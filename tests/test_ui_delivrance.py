"""Tests des écrans de délivrance : aperçu FEFO et historique."""

import asyncio

from textual.widgets import Button, DataTable, Input, ListView, Select, Static

from infirmerie.affichage import InfirmerieApp
from infirmerie.modeles import Consultation, DemandeDelivrance, Lot, Medicament
from infirmerie.services import Registre
from infirmerie.ui.confirmation import FenetreConfirmation
from infirmerie.ui.ecran_delivrance import EcranDelivrances, EcranIssueMedicament
from infirmerie.ui.ecrans_patients import EcranDossierPatient


def _texte(app: InfirmerieApp, selecteur: str) -> str:
    """Texte affiché par le Static choisi dans l'écran courant."""
    return str(app.screen.query_one(selecteur, Static).content)


def _ajouter(ecran: EcranIssueMedicament, medicament: Medicament, quantite: str) -> None:
    """Choisit le médicament, saisit la quantité et appuie sur Ajouter."""
    ecran.query_one("#choix-medicament", Select).value = medicament.id
    ecran.query_one("#champ-quantite", Input).value = quantite
    ecran.query_one("#bouton-ajouter", Button).press()


def test_ajout_affiche_l_apercu(
    registre: Registre,
    paracetamol: Medicament,
    lots_paracetamol: list[Lot],
    consultation_amina: Consultation,
) -> None:
    """80 comprimés : deux lignes d'aperçu, PARA-25A puis PARA-25B."""
    assert consultation_amina.id is not None

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test(size=(120, 40)) as pilote:
            await pilote.pause()
            app.push_screen(EcranIssueMedicament(app.contexte, consultation_amina.id))
            await pilote.pause()
            ecran = app.screen
            assert isinstance(ecran, EcranIssueMedicament)
            _ajouter(ecran, paracetamol, "80")
            await pilote.pause()
            table = ecran.query_one("#table-apercu", DataTable)
            assert table.row_count == 2
            assert table.get_row_at(0)[1] == "PARA-25A"
            assert table.get_row_at(1)[1] == "PARA-25B"
            assert table.get_row_at(0)[3] == "78 comprimés (7 plaquettes + 8)"

    asyncio.run(scenario())


def test_stock_insuffisant_affiche(
    registre: Registre,
    paracetamol: Medicament,
    lots_paracetamol: list[Lot],
    consultation_amina: Consultation,
) -> None:
    """119 comprimés dépassent le stock : l'erreur est affichée, aucune demande gardée."""
    assert consultation_amina.id is not None

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test(size=(120, 40)) as pilote:
            await pilote.pause()
            app.push_screen(EcranIssueMedicament(app.contexte, consultation_amina.id))
            await pilote.pause()
            ecran = app.screen
            assert isinstance(ecran, EcranIssueMedicament)
            _ajouter(ecran, paracetamol, "119")
            await pilote.pause()
            assert "118 disponibles, 119 demandés" in _texte(app, "#erreur")
            assert ecran.demandes == []

    asyncio.run(scenario())


def test_delivrer_ouvre_le_dossier(
    registre: Registre,
    paracetamol: Medicament,
    lots_paracetamol: list[Lot],
    consultation_amina: Consultation,
) -> None:
    """Confirmer la délivrance ouvre le dossier du patient et retire 80 comprimés du stock."""
    assert consultation_amina.id is not None
    assert paracetamol.id is not None

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test(size=(120, 40)) as pilote:
            await pilote.pause()
            app.push_screen(EcranIssueMedicament(app.contexte, consultation_amina.id))
            await pilote.pause()
            ecran = app.screen
            assert isinstance(ecran, EcranIssueMedicament)
            _ajouter(ecran, paracetamol, "80")
            await pilote.pause()
            ecran.query_one("#bouton-delivrer", Button).press()
            await pilote.pause()
            assert isinstance(app.screen, FenetreConfirmation)
            app.screen.query_one("#bouton-confirmer", Button).press()
            await pilote.pause()
            await pilote.pause()
            assert isinstance(app.screen, EcranDossierPatient)
            assert registre.catalogue.stock_disponible(paracetamol.id) == 38

    asyncio.run(scenario())


def test_retour_ne_delivre_rien(
    registre: Registre,
    paracetamol: Medicament,
    lots_paracetamol: list[Lot],
    consultation_amina: Consultation,
) -> None:
    """Retour dans la fenêtre de confirmation : rien n'est délivré."""
    assert consultation_amina.id is not None
    assert paracetamol.id is not None

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test(size=(120, 40)) as pilote:
            await pilote.pause()
            app.push_screen(EcranIssueMedicament(app.contexte, consultation_amina.id))
            await pilote.pause()
            ecran = app.screen
            assert isinstance(ecran, EcranIssueMedicament)
            _ajouter(ecran, paracetamol, "80")
            await pilote.pause()
            ecran.query_one("#bouton-delivrer", Button).press()
            await pilote.pause()
            assert isinstance(app.screen, FenetreConfirmation)
            app.screen.query_one("#bouton-retour", Button).press()
            await pilote.pause()
            assert isinstance(app.screen, EcranIssueMedicament)
            assert registre.catalogue.stock_disponible(paracetamol.id) == 118

    asyncio.run(scenario())


def test_historique_des_delivrances(
    registre: Registre,
    paracetamol: Medicament,
    lots_paracetamol: list[Lot],
    consultation_amina: Consultation,
) -> None:
    """Après une délivrance de 80 comprimés, l'historique a deux lignes."""
    assert consultation_amina.id is not None
    assert paracetamol.id is not None
    registre.delivrances.delivrer(
        consultation_amina.id, [DemandeDelivrance(paracetamol.id, 80)], "Aïssata Maïga"
    )

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test(size=(120, 40)) as pilote:
            await pilote.pause()
            app.push_screen(EcranDelivrances(app.contexte))
            await pilote.pause()
            await pilote.pause()
            table = app.screen.query_one("#table-delivrances", DataTable)
            assert table.row_count == 2
            assert table.get_row_at(0)[1] == "INF-2304096"

    asyncio.run(scenario())


def test_historique_date_invalide(registre: Registre) -> None:
    """Une date de début « 31/02/2026 » affiche une erreur."""

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test(size=(120, 40)) as pilote:
            await pilote.pause()
            app.push_screen(EcranDelivrances(app.contexte))
            await pilote.pause()
            app.screen.query_one("#champ-debut", Input).value = "31/02/2026"
            app.screen.query_one("#bouton-afficher", Button).press()
            await pilote.pause()
            assert _texte(app, "#erreur") != ""

    asyncio.run(scenario())


def test_entree_delivrances_du_menu(registre: Registre) -> None:
    """L'entrée 4 du menu ouvre l'historique des délivrances."""

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test(size=(120, 40)) as pilote:
            await pilote.pause()
            menu = app.screen.query_one("#menu", ListView)
            menu.focus()
            menu.index = 3
            await pilote.press("enter")
            await pilote.pause()
            assert isinstance(app.screen, EcranDelivrances)

    asyncio.run(scenario())
