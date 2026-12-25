"""Écran de base : bandeau, menu latéral, contenu, zone d'erreur et pied de page.

Tous les écrans du menu en héritent et ne redéfinissent que ``composer_contenu``.
"""

from typing import TYPE_CHECKING, ClassVar, Final, cast

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widget import Widget
from textual.widgets import Footer, Label, ListItem, ListView, Static

from infirmerie.ui.contexte import Contexte
from infirmerie.ui.formatage import formater_date

if TYPE_CHECKING:
    from infirmerie.affichage import InfirmerieApp

ENTREES_MENU: Final = (
    "Accueil",
    "Patients",
    "Consultations",
    "Délivrances",
    "Médicaments",
    "Import / export",
    "Alertes",
    "Statistiques",
)


class EcranBase(Screen[None]):
    """Écran avec le bandeau, le menu des huit entrées et la zone d'erreur.

    Attributes:
        TITRE: Titre affiché dans le bandeau.
        contexte: Services et agent connecté.
        titre: Titre de cet écran, TITRE par défaut.
    """

    TITRE: ClassVar[str] = ""

    def __init__(self, contexte: Contexte) -> None:
        """Garde le contexte.

        Args:
            contexte: Services et agent connecté.
        """
        super().__init__()
        self.contexte = contexte
        self.titre = self.TITRE

    def compose(self) -> ComposeResult:
        """Place le bandeau, le menu, le contenu, la zone d'erreur et le pied de page."""
        yield Static(self._texte_bandeau(), id="bandeau", markup=False)
        with Horizontal(id="corps"):
            yield ListView(*(ListItem(Label(entree)) for entree in ENTREES_MENU), id="menu")
            with Vertical(id="contenu"):
                yield from self.composer_contenu()
        yield Static("", id="erreur", markup=False)
        yield Footer()

    def composer_contenu(self) -> ComposeResult:
        """Contenu propre à l'écran, redéfini par chaque écran (vide par défaut)."""
        yield from ()

    def afficher_erreur(self, erreur: Exception) -> None:
        """Écrit le message de l'erreur sous le contenu ; l'écran reste ouvert."""
        self.query_one("#erreur", Static).update(str(erreur))

    def effacer_erreur(self) -> None:
        """Vide la zone d'erreur."""
        self.query_one("#erreur", Static).update("")

    def on_list_view_selected(self, evenement: ListView.Selected) -> None:
        """Ouvre l'entrée choisie dans le menu (numérotée de 1 à 8)."""
        if evenement.list_view.id == "menu":
            cast("InfirmerieApp", self.app).ouvrir_entree(evenement.index + 1)

    def _texte_bandeau(self) -> str:
        """« Patients · 26/11/2026 · Agent : Aïssata Maïga »."""
        aujourd_hui = formater_date(self.contexte.registre.horloge.aujourd_hui())
        return f"{self.titre} · {aujourd_hui} · Agent : {self.contexte.agent}"


def ligne_formulaire(libelle: str, champ: Widget, identifiant: str | None = None) -> Horizontal:
    """Une ligne de formulaire : le libellé à gauche, le champ à droite (classe CSS « ligne »)."""
    return Horizontal(Label(libelle), champ, id=identifiant, classes="ligne")
