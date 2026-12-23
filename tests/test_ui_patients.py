"""Tests des écrans des patients : liste, formulaire et dossier."""

import asyncio

import pytest
from textual.widgets import Button, DataTable, Input, Static

from infirmerie.affichage import InfirmerieApp
from infirmerie.modeles import CategoriePatient, Patient
from infirmerie.services import Registre
from infirmerie.ui.ecrans_patients import EcranPatients, FormulairePatient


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


def _saisir(app: InfirmerieApp, valeurs: dict[str, str]) -> None:
    """Remplit les champs du formulaire affiché : {"#champ-nom": "Garba"}."""
    for selecteur, valeur in valeurs.items():
        app.screen.query_one(selecteur, Input).value = valeur


def test_patient_invalide_affiche_un_message(registre: Registre) -> None:
    """Enregistrer sans nom affiche le message dans #erreur ; le formulaire reste ouvert."""

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test() as pilote:
            app.push_screen(FormulairePatient(app.contexte))
            await pilote.pause()
            _saisir(app, {"#champ-matricule": "INF-2304096", "#champ-prenom": "Amina"})

            app.screen.query_one("#enregistrer", Button).press()
            await pilote.pause()

            assert isinstance(app.screen, FormulairePatient)
            erreur = app.screen.query_one("#erreur", Static)
            assert str(erreur.content) == "Le nom est obligatoire (60 caractères au plus)."

    asyncio.run(scenario())


def test_champs_selon_la_categorie(registre: Registre) -> None:
    """Choisir « Personnel » masque filière et niveau et affiche la fonction."""

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test() as pilote:
            app.push_screen(FormulairePatient(app.contexte))
            await pilote.pause()
            assert not app.screen.query_one("#ligne-fonction").display

            await pilote.click("#categorie-personnel")
            await pilote.pause()

            ecran = app.screen
            assert not ecran.query_one("#ligne-filiere").display
            assert not ecran.query_one("#ligne-niveau").display
            assert ecran.query_one("#ligne-fonction").display
            assert ecran.query_one("#champ-matricule", Input).placeholder == "PER-2304011"

    asyncio.run(scenario())


def test_aide_matricule_selon_la_filiere(registre: Registre) -> None:
    """La filière « Droit » annonce le préfixe DRO- ; « Dr » est trop court."""

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test() as pilote:
            app.push_screen(FormulairePatient(app.contexte))
            await pilote.pause()
            aide = app.screen.query_one("#aide-matricule", Static)

            _saisir(app, {"#champ-filiere": "Dr"})
            await pilote.pause()
            assert str(aide.content) == ""

            _saisir(app, {"#champ-filiere": "Droit"})
            await pilote.pause()
            assert str(aide.content) == "Préfixe attendu : DRO-"

    asyncio.run(scenario())


def test_formulaire_enregistre_un_personnel(registre: Registre) -> None:
    """Depuis la liste, N puis PER-2304011, Garba, Hamani, Vigile : le patient est enregistré."""

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test() as pilote:
            app.ouvrir_entree(2)
            await pilote.pause()
            await pilote.press("n")
            await pilote.pause()
            assert isinstance(app.screen, FormulairePatient)
            await pilote.click("#categorie-personnel")
            _saisir(
                app,
                {
                    "#champ-matricule": "PER-2304011",
                    "#champ-nom": "Garba",
                    "#champ-prenom": "Hamani",
                    "#champ-fonction": "Vigile",
                },
            )

            app.screen.query_one("#enregistrer", Button).press()
            await pilote.pause()

            assert isinstance(app.screen, EcranPatients)
            assert app.screen.query_one("#table-patients", DataTable).row_count == 1
            [garba] = registre.patients.rechercher("PER-2304011").patients
            assert garba.rattachement == "Vigile"

    asyncio.run(scenario())


def test_formulaire_modifie_le_patient(registre: Registre, patient_amina: Patient) -> None:
    """Les champs sont préremplis ; le téléphone saisi est enregistré sur le même patient."""

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test() as pilote:
            app.push_screen(FormulairePatient(app.contexte, patient_amina))
            await pilote.pause()
            assert app.screen.query_one("#champ-nom", Input).value == "Ibrahim"

            _saisir(app, {"#champ-telephone": "+227 90 12 34 56"})
            app.screen.query_one("#enregistrer", Button).press()
            await pilote.pause()

    asyncio.run(scenario())

    assert patient_amina.id is not None
    assert registre.patients.consulter(patient_amina.id).telephone == "+227 90 12 34 56"
