"""Application Textual de l'infirmerie : menu, accueil et écrans en attente.

Seule modification permise à B dans ce fichier : remplacer ``EcranAVenir`` par ses écrans
dans ``ECRANS_DU_MENU``.
"""

from typing import ClassVar, Final

from textual.app import App, ComposeResult
from textual.binding import BindingType
from textual.screen import Screen
from textual.widgets import Static

from infirmerie.services import Registre
from infirmerie.ui.base import ENTREES_MENU, EcranBase
from infirmerie.ui.contexte import Contexte

_AIDE: Final = "F1 : aide · Échap : retour · Ctrl+Q : quitter · Entrée : ouvrir l'entrée du menu"


class EcranAccueil(EcranBase):
    """Premier écran après le démarrage."""

    TITRE = "Accueil"

    def composer_contenu(self) -> ComposeResult:
        """Message d'accueil provisoire."""
        yield Static("Bienvenue à l'infirmerie de l'UIN.", id="resume", markup=False)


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
    EcranAVenir,  # 2 Patients : EcranPatients (A, feat/ui-patients)
    EcranAVenir,  # 3 Consultations : EcranConsultations (A, feat/ui-consultations)
    EcranAVenir,  # 4 Délivrances : EcranDelivrances (B)
    EcranAVenir,  # 5 Médicaments : EcranMedicaments (B)
    EcranAVenir,  # 6 Import / export : EcranImportExport (B)
    EcranAVenir,  # 7 Alertes : EcranAlertes (B)
    EcranAVenir,  # 8 Statistiques : EcranStatistiques (B)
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
        """Ferme l'écran affiché et revient au précédent ; sans effet sur l'accueil."""
        if len(self.screen_stack) > 1:
            self.pop_screen()
