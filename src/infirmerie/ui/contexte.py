"""Contexte partagé par tous les écrans : les services et le nom de l'agent."""

from dataclasses import dataclass

from infirmerie.services import Registre


@dataclass
class Contexte:
    """Ce que chaque écran reçoit à sa création.

    Les écrans n'accèdent aux données que par ``contexte.registre``.

    Attributes:
        registre: Tous les services de l'application.
        agent: Nom de l'agent connecté, rempli par l'écran de démarrage.
    """

    registre: Registre
    agent: str = ""
