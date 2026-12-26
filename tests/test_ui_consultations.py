"""Tests des écrans des consultations : consultations du jour et nouvelle consultation."""

import asyncio

import pytest
from textual.widgets import Button, DataTable, Input, Static

from infirmerie.affichage import InfirmerieApp
from infirmerie.modeles import IssueConsultation, Patient
from infirmerie.services import Registre
from infirmerie.ui.ecran_delivrance import EcranIssueMedicament
from infirmerie.ui.ecrans_consultations import EcranConsultations, EcranNouvelleConsultation
from infirmerie.ui.ecrans_patients import EcranDossierPatient

TAILLE: tuple[int, int] = (100, 50)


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


def _saisir(app: InfirmerieApp, valeurs: dict[str, str]) -> None:
    """Remplit des champs de l'écran affiché : {"#champ-motif": "Céphalées"}."""
    for selecteur, valeur in valeurs.items():
        app.screen.query_one(selecteur, Input).value = valeur


def _texte(app: InfirmerieApp, selecteur: str) -> str:
    """Texte affiché par le Static choisi dans l'écran courant."""
    return str(app.screen.query_one(selecteur, Static).content)


def _id(patient: Patient) -> int:
    """Id d'un patient enregistré."""
    assert patient.id is not None
    return patient.id


def test_orientation_sans_etablissement_ecran(registre: Registre, patient_amina: Patient) -> None:
    """Orientation sans établissement : message dans #erreur, rien n'est enregistré."""
    patient_id = _id(patient_amina)

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test(size=TAILLE) as pilote:
            app.push_screen(EcranNouvelleConsultation(app.contexte, patient_id))
            await pilote.pause()
            _saisir(app, {"#champ-motif": "Douleur thoracique"})
            await pilote.click("#issue-orientation")
            await pilote.pause()
            assert app.screen.query_one("#ligne-etablissement").display
            assert not app.screen.query_one("#ligne-description").display

            app.screen.query_one("#enregistrer", Button).press()
            await pilote.pause()

            assert isinstance(app.screen, EcranNouvelleConsultation)
            assert _texte(app, "#erreur") == "Indiquez l'établissement d'orientation."

    asyncio.run(scenario())
    assert registre.consultations.historique(patient_id) == []


def test_premiers_soins_enregistres_ecran(registre: Registre, patient_amina: Patient) -> None:
    """Depuis la liste du jour : N, matricule, premiers soins ; la consultation est enregistrée."""
    patient_id = _id(patient_amina)

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test(size=TAILLE) as pilote:
            app.ouvrir_entree(3)
            await pilote.pause()
            await pilote.press("n")
            await pilote.pause()
            assert isinstance(app.screen, EcranNouvelleConsultation)
            _saisir(app, {"#champ-matricule": "inf-2304096"})
            app.screen.query_one("#rechercher", Button).press()
            await pilote.pause()
            assert _texte(app, "#patient-choisi").startswith("Patient : Amina Ibrahim")
            _saisir(app, {"#champ-motif": "Coupure au doigt"})
            await pilote.click("#issue-premiers-soins")
            await pilote.pause()
            _saisir(app, {"#champ-description": "Désinfection et pansement"})

            app.screen.query_one("#enregistrer", Button).press()
            await pilote.pause()

            assert isinstance(app.screen, EcranDossierPatient)
            assert app.screen.patient_id == patient_id

    asyncio.run(scenario())
    [consultation] = registre.consultations.historique(patient_id)
    assert consultation.issue == IssueConsultation.PREMIERS_SOINS
    assert consultation.agent == "Aïssata Maïga"


@pytest.mark.usefixtures("patient_amina")
def test_matricule_inconnu_affiche_un_message(registre: Registre) -> None:
    """Sans matricule, puis avec un matricule inconnu : message, aucun patient choisi."""

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test(size=TAILLE) as pilote:
            app.push_screen(EcranNouvelleConsultation(app.contexte))
            await pilote.pause()
            app.screen.query_one("#enregistrer", Button).press()
            await pilote.pause()
            assert _texte(app, "#erreur") == "Saisissez le matricule du patient."
            _saisir(app, {"#champ-matricule": "INF-9999999"})

            app.screen.query_one("#rechercher", Button).press()
            await pilote.pause()

            assert _texte(app, "#erreur") == "Aucun patient avec ce matricule."
            assert _texte(app, "#patient-choisi") == "Aucun patient choisi."

    asyncio.run(scenario())


def test_touche_c_du_dossier_puis_retour(registre: Registre, patient_amina: Patient) -> None:
    """C dans le dossier ouvre la consultation ; après l'enregistrement, le dossier revient."""
    patient_id = _id(patient_amina)

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test(size=TAILLE) as pilote:
            app.push_screen(EcranDossierPatient(app.contexte, patient_id))
            await pilote.pause()
            await pilote.press("c")
            await pilote.pause()
            assert isinstance(app.screen, EcranNouvelleConsultation)
            assert not app.screen.query_one("#ligne-recherche").display
            _saisir(app, {"#champ-motif": "Coupure au doigt"})
            await pilote.click("#issue-premiers-soins")
            await pilote.pause()
            _saisir(app, {"#champ-description": "Désinfection et pansement"})

            app.screen.query_one("#enregistrer", Button).press()
            await pilote.pause()

            assert isinstance(app.screen, EcranDossierPatient)
            assert len(app.screen_stack) == 2
            assert app.screen.query_one("#table-historique", DataTable).row_count == 1

    asyncio.run(scenario())


def test_issue_medicament_ouvre_la_delivrance(registre: Registre, patient_amina: Patient) -> None:
    """Issue Médicament : après l'enregistrement, la délivrance de cette consultation s'ouvre."""
    patient_id = _id(patient_amina)

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test(size=TAILLE) as pilote:
            app.push_screen(EcranDossierPatient(app.contexte, patient_id))
            await pilote.pause()
            await pilote.press("c")
            await pilote.pause()
            _saisir(app, {"#champ-motif": "Céphalées"})

            app.screen.query_one("#enregistrer", Button).press()
            await pilote.pause()

            [consultation] = registre.consultations.historique(patient_id)
            assert consultation.issue == IssueConsultation.MEDICAMENT
            assert isinstance(app.screen, EcranIssueMedicament)
            assert app.screen.consultation_id == consultation.id
            assert len(app.screen_stack) == 3

    asyncio.run(scenario())
