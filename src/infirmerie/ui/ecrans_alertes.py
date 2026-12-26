"""Écran des alertes : lots périmés, stocks bas et péremptions proches (menu 7)."""

from typing import ClassVar, Final

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.widgets import DataTable, Select, Static

from infirmerie.erreurs import ErreurMetier
from infirmerie.modeles import Alerte, NiveauAlerte
from infirmerie.ui.base import EcranBase
from infirmerie.ui.confirmation import FenetreConfirmation
from infirmerie.ui.contexte import Contexte
from infirmerie.ui.formatage import formater_date

_COLONNES: Final = ("Niveau", "Médicament", "Lot", "Péremption", "Quantité", "Message")
_FILTRES: Final[list[tuple[str, str]]] = [
    ("Toutes", "TOUS"),
    ("Périmés", NiveauAlerte.PERIME.value),
    ("Stocks bas", NiveauAlerte.STOCK.value),
    ("Péremption proche", NiveauAlerte.DELAI.value),
]
_LIBELLES_NIVEAU: Final = {
    NiveauAlerte.PERIME: "Périmé",
    NiveauAlerte.STOCK: "Stock bas",
    NiveauAlerte.DELAI: "Délai",
}


class EcranAlertes(EcranBase):
    """Liste des alertes triées par urgence, avec filtre et marquage des périmés."""

    TITRE = "Alertes"
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("r", "actualiser", "Actualiser"),
        Binding("m", "marquer_perimes", "Marquer les périmés"),
    ]

    def __init__(self, contexte: Contexte) -> None:
        """Prépare la liste vide des alertes affichées.

        Args:
            contexte: Services et agent connecté.
        """
        super().__init__(contexte)
        self._alertes: list[Alerte] = []

    def composer_contenu(self) -> ComposeResult:
        """Place le filtre par niveau, le résumé et le tableau des alertes."""
        yield Select[str](_FILTRES, value="TOUS", allow_blank=False, id="filtre-niveau")
        yield Static("", id="resume-alertes", markup=False)
        tableau: DataTable[Text] = DataTable(id="table-alertes", cursor_type="row")
        tableau.add_columns(*_COLONNES)
        yield tableau

    def on_screen_resume(self) -> None:
        """Recharge les alertes à chaque retour sur l'écran."""
        self.recharger()

    def on_select_changed(self, evenement: Select.Changed) -> None:
        """Filtre les alertes quand le niveau choisi change."""
        if evenement.select.id == "filtre-niveau":
            self._afficher()

    def recharger(self) -> None:
        """Relit toutes les alertes depuis le service."""
        try:
            self._alertes = self.contexte.registre.alertes.toutes()
        except (ErreurMetier, ValueError) as erreur:
            self.afficher_erreur(erreur)
            return
        self.effacer_erreur()
        self._afficher()

    def _afficher(self) -> None:
        """Remplit le tableau selon le filtre choisi."""
        filtre = self.query_one("#filtre-niveau", Select).value
        if isinstance(filtre, str) and filtre != "TOUS":
            visibles = [alerte for alerte in self._alertes if alerte.niveau.value == filtre]
        else:
            visibles = self._alertes
        tableau: DataTable[Text] = self.query_one("#table-alertes", DataTable)
        tableau.clear()
        for alerte in visibles:
            peremption = formater_date(alerte.date_peremption) if alerte.date_peremption else ""
            quantite = "" if alerte.quantite is None else str(alerte.quantite)
            tableau.add_row(
                Text(_LIBELLES_NIVEAU[alerte.niveau]),
                Text(alerte.medicament),
                Text(alerte.numero_lot or ""),
                Text(peremption),
                Text(quantite),
                Text(alerte.message),
            )
        self.query_one("#resume-alertes", Static).update(_resume(len(visibles)))

    def action_actualiser(self) -> None:
        """R : recharge les alertes."""
        self.recharger()

    def action_marquer_perimes(self) -> None:
        """M : demande confirmation avant de passer les lots périmés à EXPIRED."""
        fenetre = FenetreConfirmation(
            "Marquer les périmés",
            "Passer les lots périmés à l'état EXPIRED ?",
            motif_obligatoire=False,
        )
        self.app.push_screen(fenetre, self._apres_confirmation)

    def _apres_confirmation(self, resultat: str | None) -> None:
        """Marque les lots périmés si l'agent a confirmé."""
        if resultat is None:
            return
        try:
            nombre = self.contexte.registre.alertes.marquer_perimes(self.contexte.agent)
        except (ErreurMetier, ValueError) as erreur:
            self.afficher_erreur(erreur)
            return
        self.notify(f"{nombre} lot(s) passé(s) à EXPIRED.")
        self.recharger()


def _resume(nombre: int) -> str:
    """« Aucune alerte. », « 1 alerte. » ou « 3 alertes. »."""
    if nombre == 0:
        return "Aucune alerte."
    return "1 alerte." if nombre == 1 else f"{nombre} alertes."
