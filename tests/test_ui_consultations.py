"""Tests des écrans des consultations : consultations du jour et nouvelle consultation."""

import asyncio

import pytest
from textual.widgets import DataTable, Static

from infirmerie.affichage import InfirmerieApp
from infirmerie.services import Registre
from infirmerie.ui.ecrans_consultations import EcranConsultations
from infirmerie.ui.ecrans_patients import EcranDossierPatient


@pytest.mark.usefixtures("consultation_amina")
def test_consultations_du_jour_listees(registre: Registre) -> None:
    """Avec consultation_amina, le tableau du jour contient une ligne « Amina Ibrahim »."""

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test() as pilote:
            app.ouvrir_entree(3)
            await pilote.pause()

            assert isinstance(app.screen, EcranConsultations)
            tableau = app.screen.query_one("#table-consultations", DataTable)
            assert tableau.row_count == 1
            assert [str(cellule) for cellule in tableau.get_row_at(0)] == [
                "10:00",
                "Amina Ibrahim",
                "Céphalées",
                "Médicament",
                "Aïssata Maïga",
            ]
            nombre = app.screen.query_one("#nombre-consultations", Static)
            assert str(nombre.content) == "1 consultation le 26/11/2026."

    asyncio.run(scenario())


@pytest.mark.usefixtures("consultation_amina")
def test_entree_ouvre_le_dossier_du_patient(registre: Registre) -> None:
    """Entrée sur une consultation du jour ouvre le dossier du patient."""

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test() as pilote:
            app.ouvrir_entree(3)
            await pilote.pause()
            app.screen.query_one("#table-consultations", DataTable).focus()

            await pilote.press("enter")
            await pilote.pause()

            assert isinstance(app.screen, EcranDossierPatient)

    asyncio.run(scenario())
