"""Fenêtre de confirmation réutilisable, avec motif facultatif ou obligatoire."""

from textual import on
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Label, Static


class FenetreConfirmation(ModalScreen[str | None]):
    """Demande une confirmation ; renvoie le motif (ou "") si l'agent confirme, None sinon."""

    DEFAULT_CSS = """
    FenetreConfirmation {
        align: center middle;
    }
    #fenetre {
        width: 64;
        height: auto;
        border: thick $primary;
        background: $surface;
        padding: 1 2;
    }
    """

    BINDINGS = [("escape", "renoncer", "Retour")]

    def __init__(self, titre: str, message: str, motif_obligatoire: bool = False) -> None:
        """Prépare la fenêtre.

        Args:
            titre: Titre affiché en haut de la fenêtre.
            message: Question posée à l'agent.
            motif_obligatoire: Si vrai, un motif non vide est exigé.
        """
        super().__init__()
        self._titre = titre
        self._message = message
        self._motif_obligatoire = motif_obligatoire

    def compose(self) -> ComposeResult:
        """Construit la fenêtre."""
        with Vertical(id="fenetre"):
            yield Label(self._titre, id="titre-fenetre")
            yield Static(self._message)
            if self._motif_obligatoire:
                yield Input(placeholder="Motif (obligatoire)", id="champ-motif")
            yield Static("", id="erreur")
            with Horizontal():
                yield Button("Confirmer", variant="primary", id="bouton-confirmer")
                yield Button("Retour", id="bouton-retour")

    @on(Button.Pressed, "#bouton-confirmer")
    def confirmer(self) -> None:
        """Renvoie le motif, ou affiche une erreur s'il manque."""
        if not self._motif_obligatoire:
            self.dismiss("")
            return
        motif = self.query_one("#champ-motif", Input).value.strip()
        if not motif:
            self.query_one("#erreur", Static).update("Un motif est obligatoire.")
            return
        self.dismiss(motif)

    @on(Button.Pressed, "#bouton-retour")
    def action_renoncer(self) -> None:
        """Ferme la fenêtre sans rien confirmer."""
        self.dismiss(None)
