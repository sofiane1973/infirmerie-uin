"""Tests des écrans des patients : liste, formulaire et dossier."""

import asyncio

import pytest
from textual.widgets import DataTable, Input, Static

from infirmerie.affichage import InfirmerieApp
from infirmerie.modeles import CategoriePatient, Patient
from infirmerie.services import Registre
from infirmerie.ui.ecrans_patients import EcranPatients


@pytest.mark.usefixtures("patient_amina", "patient_personnel")
def test_recherche_filtre_le_tableau(registre: Registre) -> None:
    """Trois patients en base ; saisir « ami » ne laisse que la ligne d'Amina."""
    registre.patients.ajouter(
        Patient("DRO-2305012", "Diallo", "Moussa", CategoriePatient.ETUDIANT, "Droit", "L1")
    )

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test() as pilote:
            app.ouvrir_entree(2)
            await pilote.pause()
            assert isinstance(app.screen, EcranPatients)
            tableau = app.screen.query_one("#table-patients", DataTable)
            assert tableau.row_count == 3

            app.screen.query_one("#champ-recherche", Input).value = "ami"
            await pilote.pause()

            assert tableau.row_count == 1
            assert str(tableau.get_row_at(0)[0]) == "INF-2304096"

    asyncio.run(scenario())


def test_page_suivante(registre: Registre) -> None:
    """21 patients : la page 1 en montre 20, Page suivante affiche le dernier."""
    for numero in range(21):
        registre.patients.ajouter(
            Patient(
                f"INF-23040{numero:02d}",
                f"Nom{numero:02d}",
                "Awa",
                CategoriePatient.ETUDIANT,
                "Informatique",
                "L1",
            )
        )

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test() as pilote:
            app.ouvrir_entree(2)
            await pilote.pause()
            pagination = app.screen.query_one("#pagination", Static)
            assert str(pagination.content) == "Page 1 sur 2 · 21 patients"

            await pilote.press("pagedown")
            await pilote.pause()

            assert str(pagination.content) == "Page 2 sur 2 · 21 patients"
            assert app.screen.query_one("#table-patients", DataTable).row_count == 1

    asyncio.run(scenario())
