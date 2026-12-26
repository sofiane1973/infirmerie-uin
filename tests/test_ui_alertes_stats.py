"""Tests des écrans Alertes, Import / export et Statistiques."""

import asyncio
from pathlib import Path

import pytest
from textual.widgets import DataTable, Input, Select, Static

from infirmerie.affichage import InfirmerieApp
from infirmerie.import_export import EN_TETES_PATIENTS, EtatExport, FormatExport
from infirmerie.modeles import Consultation, DemandeDelivrance, EtatLot, Lot, Medicament
from infirmerie.services import Registre
from infirmerie.ui.confirmation import FenetreConfirmation
from infirmerie.ui.ecrans_alertes import EcranAlertes
from infirmerie.ui.ecrans_import_export import EcranImportExport
from infirmerie.ui.ecrans_statistiques import EcranStatistiques


def _texte(app: InfirmerieApp, selecteur: str) -> str:
    """Texte affiché dans un widget Static de l'écran courant."""
    return str(app.screen.query_one(selecteur, Static).content)


@pytest.mark.usefixtures("lots_paracetamol")
def test_alertes_affiche_et_filtre(registre: Registre) -> None:
    """L'écran Alertes affiche le lot périmé et le filtre par niveau fonctionne."""

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test() as pilote:
            await pilote.pause()
            app.push_screen(EcranAlertes(app.contexte))
            await pilote.pause()
            assert "1 alerte." in _texte(app, "#resume-alertes")
            app.screen.query_one("#filtre-niveau", Select).value = "STOCK"
            await pilote.pause()
            assert _texte(app, "#resume-alertes") == "Aucune alerte."

    asyncio.run(scenario())


@pytest.mark.usefixtures("lots_paracetamol")
def test_alertes_marquer_perimes_avec_confirmation(
    registre: Registre, paracetamol: Medicament
) -> None:
    """Confirmer le marquage passe le lot périmé à EXPIRED."""
    assert paracetamol.id is not None

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test() as pilote:
            await pilote.pause()
            app.push_screen(EcranAlertes(app.contexte))
            await pilote.pause()
            await pilote.press("m")
            await pilote.pause()
            assert isinstance(app.screen, FenetreConfirmation)
            await pilote.click("#bouton-confirmer")
            await pilote.pause()
            lots = registre.catalogue.lots(paracetamol.id)
            assert any(lot.numero_lot == "PARA-24X" and lot.etat == EtatLot.EXPIRED for lot in lots)

    asyncio.run(scenario())


def test_import_export_csv_avec_rejet(registre: Registre, tmp_path: Path) -> None:
    """L'import importe les lignes valides et affiche les rejets."""
    fichier = tmp_path / "patients.csv"
    contenu = "\n".join(
        [
            ";".join(EN_TETES_PATIENTS),
            "INF-2304099;Diallo;Moussa;ETUDIANT;Informatique;L1;;ACTIF;;;",
            "FAUX;Test;;ETUDIANT;Informatique;L1;;ACTIF;;;",
        ]
    )
    fichier.write_text(contenu, encoding="utf-8-sig")

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test() as pilote:
            await pilote.pause()
            app.push_screen(EcranImportExport(app.contexte, dossier_exports=tmp_path))
            await pilote.pause()
            app.screen.query_one("#champ-fichier", Input).value = str(fichier)
            await pilote.click("#importer")
            await pilote.pause()
            assert "Importées : 1 · Rejetées : 1" in _texte(app, "#rapport-import")
            assert app.screen.query_one("#table-rejets", DataTable).row_count == 1

    asyncio.run(scenario())


@pytest.mark.usefixtures("lots_paracetamol")
def test_import_export_exporter_json(registre: Registre, tmp_path: Path) -> None:
    """L'export crée un fichier JSON du stock dans le dossier choisi."""

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test() as pilote:
            await pilote.pause()
            app.push_screen(EcranImportExport(app.contexte, dossier_exports=tmp_path))
            await pilote.pause()
            app.screen.query_one("#choix-etat", Select).value = EtatExport.STOCK.value
            app.screen.query_one("#choix-format", Select).value = FormatExport.JSON.value
            await pilote.click("#exporter")
            await pilote.pause()
            attendu = tmp_path / "stock_2026-11-26.json"
            assert attendu.is_file()
            assert str(attendu) in _texte(app, "#resultat-export")

    asyncio.run(scenario())


def test_statistiques_calcul_et_graphiques(
    registre: Registre,
    consultation_amina: Consultation,
    paracetamol: Medicament,
    lots_paracetamol: list[Lot],
    tmp_path: Path,
) -> None:
    """Les tableaux statistiques se remplissent et les PNG sont écrits."""
    assert consultation_amina.id is not None
    assert paracetamol.id is not None
    assert lots_paracetamol
    registre.delivrances.delivrer(
        consultation_amina.id, [DemandeDelivrance(paracetamol.id, 2)], "Aïssata Maïga"
    )

    async def scenario() -> None:
        app = InfirmerieApp(registre, agent="Aïssata Maïga")
        async with app.run_test(size=(100, 36)) as pilote:
            await pilote.pause()
            app.push_screen(EcranStatistiques(app.contexte, dossier_exports=tmp_path))
            await pilote.pause()
            assert app.screen.query_one("#table-semaines", DataTable).row_count == 1
            assert app.screen.query_one("#table-top", DataTable).row_count == 1
            await pilote.click("#exporter-graphiques")
            await pilote.pause()
            assert (tmp_path / "consultations_2026-11-26.png").is_file()
            assert (tmp_path / "top_medicaments_2026-11-26.png").is_file()

    asyncio.run(scenario())
