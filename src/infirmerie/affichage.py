"""Application Textual de l'infirmerie : démarrage, accueil, menu et écrans en attente.

Seule modification permise à B dans ce fichier : remplacer ``EcranAVenir`` par ses écrans
dans ``ECRANS_DU_MENU``.
"""

from collections import Counter
from typing import ClassVar, Final

from textual.app import App, ComposeResult
from textual.binding import BindingType
from textual.containers import Vertical
from textual.screen import Screen
from textual.widgets import Button, Input, Label, Static

from infirmerie.erreurs import ErreurMetier
from infirmerie.modeles import Alerte, NiveauAlerte
from infirmerie.services import JOURS_ALERTE_DEFAUT, Registre
from infirmerie.ui.base import ENTREES_MENU, EcranBase
from infirmerie.ui.contexte import Contexte
from infirmerie.ui.ecran_delivrance import EcranDelivrances
from infirmerie.ui.ecrans_alertes import EcranAlertes
from infirmerie.ui.ecrans_consultations import EcranConsultations
from infirmerie.ui.ecrans_import_export import EcranImportExport
from infirmerie.ui.ecrans_patients import EcranPatients
from infirmerie.ui.ecrans_statistiques import EcranStatistiques
from infirmerie.ui.ecrans_stock import EcranMedicaments

_AIDE: Final = "F1 : aide · Échap : retour · Ctrl+Q : quitter · Entrée : ouvrir l'entrée du menu"


_NOM_VIDE: Final = "Saisissez votre nom pour commencer."


class EcranDemarrage(Screen[None]):
    """Saisie du nom de l'agent, sans menu, avant l'accueil."""

    def __init__(self, contexte: Contexte) -> None:
        """Garde le contexte, où sera rangé le nom de l'agent.

        Args:
            contexte: Services et agent connecté.
        """
        super().__init__()
        self.contexte = contexte

    def compose(self) -> ComposeResult:
        """Place le titre, le champ du nom, le bouton et la zone d'erreur."""
        with Vertical(id="cadre-demarrage"):
            yield Static("Infirmerie UIN", id="titre-demarrage", markup=False)
            yield Label("Votre nom :")
            yield Input(placeholder="Nom de l'agent", id="champ-agent")
            yield Button("Commencer", id="commencer", variant="primary")
            yield Static("", id="erreur", markup=False)

    def on_button_pressed(self) -> None:
        """Le bouton « Commencer » valide le nom."""
        self._commencer()

    def on_input_submitted(self) -> None:
        """La touche Entrée dans le champ valide le nom."""
        self._commencer()

    def _commencer(self) -> None:
        """Range le nom de l'agent et revient à l'accueil ; un nom vide est refusé."""
        nom = self.query_one("#champ-agent", Input).value.strip()
        if not nom:
            self.query_one("#erreur", Static).update(_NOM_VIDE)
            return
        self.contexte.agent = nom
        self.app.pop_screen()


class EcranAccueil(EcranBase):
    """Accueil : consultations du jour, alertes par niveau et raccourcis."""

    TITRE = "Accueil"

    def composer_contenu(self) -> ComposeResult:
        """Place le résumé du jour et le rappel des raccourcis."""
        yield Static("", id="resume", markup=False)
        yield Static(_AIDE, id="raccourcis", markup=False)

    def on_screen_resume(self) -> None:
        """Recalcule le bandeau et le résumé chaque fois que l'accueil redevient visible."""
        self.query_one("#bandeau", Static).update(self._texte_bandeau())
        registre = self.contexte.registre
        try:
            aujourd_hui = registre.horloge.aujourd_hui()
            nb_consultations = len(registre.consultations.entre(aujourd_hui, aujourd_hui))
            alertes = registre.alertes.toutes()
        except (ErreurMetier, ValueError) as erreur:
            self.afficher_erreur(erreur)
            return
        self.effacer_erreur()
        self.query_one("#resume", Static).update(_resume(nb_consultations, alertes))


def _resume(nb_consultations: int, alertes: list[Alerte]) -> str:
    """Texte du résumé de l'accueil : une ligne par chiffre."""
    par_niveau = Counter(alerte.niveau for alerte in alertes)
    return (
        f"Consultations du jour : {nb_consultations}\n"
        f"Lots périmés : {par_niveau[NiveauAlerte.PERIME]}\n"
        f"Stocks bas : {par_niveau[NiveauAlerte.STOCK]}\n"
        f"Péremptions dans les {JOURS_ALERTE_DEFAUT} jours : {par_niveau[NiveauAlerte.DELAI]}"
    )


class EcranAVenir(EcranBase):
    """Écran placé dans le menu tant que le vrai écran n'est pas écrit."""

    def __init__(self, contexte: Contexte, titre: str = "") -> None:
        """Garde le contexte et le titre de l'entrée du menu.

        Args:
            contexte: Services et agent connecté.
            titre: Libellé de l'entrée du menu, affiché dans le bandeau.
        """
        super().__init__(contexte)
        self.titre = titre

    def composer_contenu(self) -> ComposeResult:
        """Annonce que l'écran arrive bientôt."""
        yield Static("Cet écran sera disponible prochainement.", markup=False)


ECRANS_DU_MENU: Final[tuple[type[EcranBase], ...]] = (
    EcranAccueil,  # 1 Accueil (A)
    EcranPatients,  # 2 Patients (A)
    EcranConsultations,  # 3 Consultations (A)
    EcranDelivrances,  # 4 Délivrances (B)
    EcranMedicaments,  # 5 Médicaments (B)
    EcranImportExport,  # 6 Import / export (B)
    EcranAlertes,  # 7 Alertes (B)
    EcranStatistiques,  # 8 Statistiques (B)
)


class InfirmerieApp(App[None]):
    """Application de l'infirmerie : un écran par entrée du menu.

    Attributes:
        contexte: Services et agent connecté, transmis à chaque écran.
    """

    CSS_PATH = "ui/styles.tcss"
    TITLE = "Infirmerie UIN"
    BINDINGS: ClassVar[list[BindingType]] = [
        ("f1", "aide", "Aide"),
        ("escape", "retour", "Retour"),
        ("ctrl+q", "quit", "Quitter"),
    ]

    def __init__(self, registre: Registre, agent: str | None = None) -> None:
        """Prépare le contexte des écrans.

        Args:
            registre: Tous les services de l'application.
            agent: Nom de l'agent ; s'il est fourni, l'écran de démarrage est sauté.
        """
        super().__init__()
        self.contexte = Contexte(registre, agent or "")

    def get_default_screen(self) -> Screen[None]:
        """Bas de la pile des écrans : l'accueil, qui y reste toute la session."""
        return EcranAccueil(self.contexte)

    def on_mount(self) -> None:
        """Demande le nom de l'agent s'il n'a pas été fourni."""
        if not self.contexte.agent:
            self.push_screen(EcranDemarrage(self.contexte))

    def ouvrir_entree(self, numero: int) -> None:
        """Affiche l'écran de l'entrée du menu (numérotée de 1 à 8) au-dessus de l'accueil.

        Les sous-écrans ouverts sont d'abord fermés ; l'entrée 1 revient à l'accueil.
        """
        while len(self.screen_stack) > 2:
            self.pop_screen()
        if numero == 1:
            if len(self.screen_stack) > 1:
                self.pop_screen()
            return
        classe = ECRANS_DU_MENU[numero - 1]
        if classe is EcranAVenir:
            ecran: EcranBase = EcranAVenir(self.contexte, ENTREES_MENU[numero - 1])
        else:
            ecran = classe(self.contexte)
        if len(self.screen_stack) > 1:
            self.switch_screen(ecran)
        else:
            self.push_screen(ecran)

    def action_aide(self) -> None:
        """Rappelle les raccourcis clavier."""
        self.notify(_AIDE, title="Aide")

    def action_retour(self) -> None:
        """Revient à l'écran précédent ; sans effet sur l'accueil et le démarrage."""
        if len(self.screen_stack) > 1 and not isinstance(self.screen, EcranDemarrage):
            self.pop_screen()
