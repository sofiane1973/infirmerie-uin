"""Tests de la fenêtre de confirmation."""

import asyncio

from textual.app import App
from textual.widgets import Button, Input, Static

from infirmerie.ui.confirmation import FenetreConfirmation


class AppHote(App[None]):
    """Application d'essai : ouvre la fenêtre et garde sa réponse."""

    def __init__(self, motif_obligatoire: bool) -> None:
        """Prépare l'application."""
        super().__init__()
        self.motif_obligatoire = motif_obligatoire
        self.resultat: str | None = "pas encore"

    def on_mount(self) -> None:
        """Ouvre la fenêtre dès le démarrage."""
        self.push_screen(
            FenetreConfirmation("Titre", "Confirmer ?", self.motif_obligatoire), self.retour
        )

    def retour(self, resultat: str | None) -> None:
        """Garde la réponse de la fenêtre."""
        self.resultat = resultat


def _texte(composant: Static) -> str:
    """Lit le texte affiché par un Static, quelle que soit la version de Textual."""
    contenu = getattr(composant, "content", None)
    if contenu is None:
        contenu = getattr(composant, "renderable", "")
    return str(contenu)


def test_confirmer_sans_motif() -> None:
    """Sans motif demandé, Confirmer renvoie une chaîne vide."""

    async def scenario() -> None:
        app = AppHote(motif_obligatoire=False)
        async with app.run_test(size=(120, 40)) as pilote:
            await pilote.pause()
            app.screen.query_one("#bouton-confirmer", Button).press()
            await pilote.pause()
            assert app.resultat == ""

    asyncio.run(scenario())


def test_retour_renvoie_none() -> None:
    """Retour renvoie None."""

    async def scenario() -> None:
        app = AppHote(motif_obligatoire=False)
        async with app.run_test(size=(120, 40)) as pilote:
            await pilote.pause()
            app.screen.query_one("#bouton-retour", Button).press()
            await pilote.pause()
            assert app.resultat is None

    asyncio.run(scenario())


def test_motif_vide_refuse() -> None:
    """Sans motif, la fenêtre reste ouverte et affiche une erreur."""

    async def scenario() -> None:
        app = AppHote(motif_obligatoire=True)
        async with app.run_test(size=(120, 40)) as pilote:
            await pilote.pause()
            app.screen.query_one("#bouton-confirmer", Button).press()
            await pilote.pause()
            assert isinstance(app.screen, FenetreConfirmation)
            assert "obligatoire" in _texte(app.screen.query_one("#erreur", Static))
            assert app.resultat == "pas encore"

    asyncio.run(scenario())


def test_motif_saisi_renvoye() -> None:
    """Avec un motif, la fenêtre renvoie le motif sans les espaces."""

    async def scenario() -> None:
        app = AppHote(motif_obligatoire=True)
        async with app.run_test(size=(120, 40)) as pilote:
            await pilote.pause()
            app.screen.query_one("#champ-motif", Input).value = " Lot abîmé "
            app.screen.query_one("#bouton-confirmer", Button).press()
            await pilote.pause()
            assert app.resultat == "Lot abîmé"

    asyncio.run(scenario())
