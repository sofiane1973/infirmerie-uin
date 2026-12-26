"""Écran d'import CSV et d'export CSV ou JSON (menu 6)."""

from pathlib import Path
from typing import ClassVar, Final

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.widgets import Button, DataTable, Input, Select, Static

from infirmerie.erreurs import ErreurMetier
from infirmerie.import_export import (
    EtatExport,
    FormatExport,
    RapportImport,
    exporter,
    importer_lots,
    importer_medicaments,
    importer_patients,
)
from infirmerie.ui.base import EcranBase
from infirmerie.ui.contexte import Contexte
from infirmerie.ui.formatage import lire_date

DOSSIER_EXPORTS: Final = Path("exports")
_TYPES_IMPORT: Final[list[tuple[str, str]]] = [
    ("Patients", "patients"),
    ("Médicaments", "medicaments"),
    ("Lots", "lots"),
]
_ETATS_EXPORT: Final[list[tuple[str, str]]] = [
    ("Stock par lot", EtatExport.STOCK.value),
    ("Délivrances", EtatExport.DELIVRANCES.value),
    ("Alertes", EtatExport.ALERTES.value),
]
_FORMATS_EXPORT: Final[list[tuple[str, str]]] = [
    ("CSV", FormatExport.CSV.value),
    ("JSON", FormatExport.JSON.value),
]


class EcranImportExport(EcranBase):
    """Import CSV tolérant aux erreurs et export CSV ou JSON des états."""

    TITRE: ClassVar[str] = "Import / export"

    def __init__(self, contexte: Contexte, dossier_exports: Path = DOSSIER_EXPORTS) -> None:
        """Prépare l'écran et le dossier d'export.

        Args:
            contexte: Services et agent connecté.
            dossier_exports: Dossier où sont écrits les fichiers exportés.
        """
        super().__init__(contexte)
        self.dossier_exports = dossier_exports

    def composer_contenu(self) -> ComposeResult:
        """Place la zone d'import CSV, le tableau des rejets et la zone d'export."""
        with VerticalScroll(id="zone-import-export"):
            yield Static("Import CSV", markup=False)
            yield Horizontal(
                Select[str](_TYPES_IMPORT, value="patients", allow_blank=False, id="choix-import"),
                Input(placeholder="data/patients.csv", id="champ-fichier"),
                Button("Importer", variant="primary", id="importer"),
                classes="ligne",
            )
            yield Static("", id="rapport-import", markup=False)
            table_rejets: DataTable[Text] = DataTable(id="table-rejets")
            table_rejets.add_columns("Ligne", "Cause")
            yield table_rejets
            yield Static("Export CSV / JSON", markup=False)
            yield Horizontal(
                Select[str](
                    _ETATS_EXPORT, value=EtatExport.STOCK.value, allow_blank=False, id="choix-etat"
                ),
                Select[str](
                    _FORMATS_EXPORT,
                    value=FormatExport.CSV.value,
                    allow_blank=False,
                    id="choix-format",
                ),
                classes="ligne",
            )
            yield Horizontal(
                Input(placeholder="Début JJ/MM/AAAA (facultatif)", id="champ-export-debut"),
                Input(placeholder="Fin JJ/MM/AAAA (facultatif)", id="champ-export-fin"),
                Button("Exporter", variant="primary", id="exporter"),
                classes="ligne",
            )
            yield Static("", id="resultat-export", markup=False)

    def on_button_pressed(self, evenement: Button.Pressed) -> None:
        """Lance l'import CSV ou l'export demandé."""
        if evenement.button.id == "importer":
            self.lancer_import()
        elif evenement.button.id == "exporter":
            self.lancer_export()

    def lancer_import(self) -> None:
        """Importe le fichier CSV choisi et affiche le rapport des rejets."""
        type_import = self.query_one("#choix-import", Select).value
        texte_chemin = self.query_one("#champ-fichier", Input).value.strip()
        registre = self.contexte.registre
        try:
            if not texte_chemin:
                raise ValueError("Indiquez le chemin du fichier CSV.")
            chemin = Path(texte_chemin)
            if type_import == "patients":
                rapport = importer_patients(chemin, registre.patients)
            elif type_import == "medicaments":
                rapport = importer_medicaments(chemin, registre.catalogue)
            else:
                rapport = importer_lots(chemin, registre.catalogue, self.contexte.agent)
        except (ErreurMetier, ValueError, OSError) as erreur:
            self.afficher_erreur(erreur)
            return
        self.effacer_erreur()
        self._afficher_rapport(rapport)

    def _afficher_rapport(self, rapport: RapportImport) -> None:
        """Affiche le bilan chiffré et les éventuelles lignes rejetées."""
        resume = (
            f"Fichier : {rapport.fichier} · Lues : {rapport.lues} · "
            f"Importées : {rapport.importees} · Rejetées : {len(rapport.rejets)}"
        )
        self.query_one("#rapport-import", Static).update(resume)
        table: DataTable[Text] = self.query_one("#table-rejets", DataTable)
        table.clear()
        for rejet in rapport.rejets:
            table.add_row(Text(str(rejet.ligne)), Text(rejet.cause))
        self.notify(resume)

    def lancer_export(self) -> None:
        """Exporte l'état choisi dans ``dossier_exports`` au format CSV ou JSON."""
        etat_val = self.query_one("#choix-etat", Select).value
        format_val = self.query_one("#choix-format", Select).value
        debut_txt = self.query_one("#champ-export-debut", Input).value.strip()
        fin_txt = self.query_one("#champ-export-fin", Input).value.strip()
        try:
            etat = EtatExport(str(etat_val))
            format_fichier = FormatExport(str(format_val))
            debut = lire_date(debut_txt) if debut_txt else None
            fin = lire_date(fin_txt) if fin_txt else None
            chemin = exporter(
                etat, format_fichier, self.dossier_exports, self.contexte.registre, debut, fin
            )
        except (ErreurMetier, ValueError, OSError) as erreur:
            self.afficher_erreur(erreur)
            return
        self.effacer_erreur()
        texte = f"Fichier écrit : {chemin}"
        self.query_one("#resultat-export", Static).update(texte)
        self.notify(texte)
