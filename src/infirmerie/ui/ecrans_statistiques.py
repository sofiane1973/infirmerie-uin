"""Écran des statistiques : tableaux pandas et graphiques matplotlib (menu 8)."""

from datetime import timedelta
from pathlib import Path
from typing import ClassVar, Final

import pandas as pd
from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.widgets import Button, DataTable, Input, Label, Static

from infirmerie.erreurs import DonneeInvalide, ErreurMetier
from infirmerie.modeles import IssueConsultation
from infirmerie.statistiques import (
    consultations_par_semaine,
    graphique_consultations,
    graphique_top_medicaments,
    repartition_issues,
    top_medicaments,
)
from infirmerie.ui.base import EcranBase
from infirmerie.ui.contexte import Contexte
from infirmerie.ui.formatage import formater_date, libelle_issue, lire_date

DOSSIER_EXPORTS: Final = Path("exports")


class EcranStatistiques(EcranBase):
    """Consultations par semaine, top médicaments, issues et export PNG."""

    TITRE: ClassVar[str] = "Statistiques"

    def __init__(self, contexte: Contexte, dossier_exports: Path = DOSSIER_EXPORTS) -> None:
        """Prépare les trois tableaux et le dossier des graphiques.

        Args:
            contexte: Services et agent connecté.
            dossier_exports: Dossier où enregistrer les fichiers PNG.
        """
        super().__init__(contexte)
        self.dossier_exports = dossier_exports
        self._df_semaines = pd.DataFrame()
        self._df_top = pd.DataFrame()

    def composer_contenu(self) -> ComposeResult:
        """Place la période, les boutons et les trois tableaux de synthèse."""
        fin = self.contexte.registre.horloge.aujourd_hui()
        debut = fin - timedelta(days=30)
        with VerticalScroll(id="zone-stats"):
            yield Horizontal(
                Label("Du"),
                Input(formater_date(debut), placeholder="JJ/MM/AAAA", id="champ-debut"),
                Label("Au"),
                Input(formater_date(fin), placeholder="JJ/MM/AAAA", id="champ-fin"),
                classes="ligne",
            )
            yield Horizontal(
                Button("Calculer", variant="primary", id="calculer"),
                Button("Graphiques PNG", id="exporter-graphiques"),
                id="boutons",
            )
            yield Static("Consultations par semaine", markup=False)
            table_semaines: DataTable[Text] = DataTable(id="table-semaines")
            table_semaines.add_columns("Semaine", "Nombre")
            yield table_semaines
            yield Static("Médicaments les plus délivrés", markup=False)
            table_top: DataTable[Text] = DataTable(id="table-top")
            table_top.add_columns("Médicament", "Quantité")
            yield table_top
            yield Static("Répartition des issues", markup=False)
            table_issues: DataTable[Text] = DataTable(id="table-issues")
            table_issues.add_columns("Issue", "Nombre")
            yield table_issues
            yield Static("", id="resultat-graphiques", markup=False)

    def on_mount(self) -> None:
        """Calcule les statistiques dès l'ouverture de l'écran."""
        self.calculer()

    def on_button_pressed(self, evenement: Button.Pressed) -> None:
        """Lance le calcul ou l'export des graphiques PNG."""
        if evenement.button.id == "calculer":
            self.calculer()
        elif evenement.button.id == "exporter-graphiques":
            self.exporter_graphiques()

    def calculer(self) -> None:
        """Charge les données sur la période et remplit les trois tableaux."""
        try:
            debut = lire_date(self.query_one("#champ-debut", Input).value)
            fin = lire_date(self.query_one("#champ-fin", Input).value)
            registre = self.contexte.registre
            consultations = registre.consultations.entre(debut, fin)
            lignes = registre.delivrances.lignes_entre(debut, fin)
        except (ErreurMetier, ValueError) as erreur:
            self.afficher_erreur(erreur)
            return
        self.effacer_erreur()
        self._df_semaines = consultations_par_semaine(consultations)
        self._df_top = top_medicaments(lignes)
        df_issues = repartition_issues(consultations)
        table_semaines: DataTable[Text] = self.query_one("#table-semaines", DataTable)
        table_semaines.clear()
        for libelle, nombre in zip(
            self._df_semaines["libelle"], self._df_semaines["nombre"], strict=True
        ):
            table_semaines.add_row(Text(str(libelle)), Text(str(nombre)))
        table_top: DataTable[Text] = self.query_one("#table-top", DataTable)
        table_top.clear()
        for medicament, quantite in zip(
            self._df_top["medicament"], self._df_top["quantite"], strict=True
        ):
            table_top.add_row(Text(str(medicament)), Text(str(quantite)))
        table_issues: DataTable[Text] = self.query_one("#table-issues", DataTable)
        table_issues.clear()
        for issue, nombre in zip(df_issues["issue"], df_issues["nombre"], strict=True):
            table_issues.add_row(
                Text(libelle_issue(IssueConsultation(str(issue)))), Text(str(nombre))
            )

    def exporter_graphiques(self) -> None:
        """Enregistre les graphiques disponibles au format PNG dans ``dossier_exports``."""
        horodatage = self.contexte.registre.horloge.aujourd_hui().isoformat()
        ecrits: list[Path] = []
        try:
            if not self._df_semaines.empty:
                ecrits.append(
                    graphique_consultations(
                        self._df_semaines,
                        self.dossier_exports / f"consultations_{horodatage}.png",
                    )
                )
            if not self._df_top.empty:
                ecrits.append(
                    graphique_top_medicaments(
                        self._df_top,
                        self.dossier_exports / f"top_medicaments_{horodatage}.png",
                    )
                )
            if not ecrits:
                raise DonneeInvalide("Aucune donnée sur la période.")
        except (ErreurMetier, ValueError, OSError) as erreur:
            self.afficher_erreur(erreur)
            return
        self.effacer_erreur()
        texte = "Graphiques écrits : " + ", ".join(str(chemin) for chemin in ecrits)
        self.query_one("#resultat-graphiques", Static).update(texte)
        self.notify(texte)
