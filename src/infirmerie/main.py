"""Point d'entrée provisoire, remplacé par l'application complète en A5.3.

``print`` est interdit dans le projet : le message s'affiche donc avec une petite application
Textual, ce qui vérifie en même temps que Textual fonctionne.
"""

from textual.app import App, ComposeResult
from textual.widgets import Static


class AppProvisoire(App[None]):
    """Application minimale affichée tant que l'interface n'est pas écrite."""

    def compose(self) -> ComposeResult:
        """Affiche le message provisoire."""
        yield Static("Infirmerie UIN : en construction.")


def main() -> None:
    """Lance l'application provisoire (Ctrl+Q pour quitter)."""
    AppProvisoire().run()
