"""Horloge injectable.

C'est le seul module du projet qui a le droit d'appeler ``date.today()`` et ``datetime.now()``.
Les services reçoivent une ``Horloge`` : l'application leur donne une ``HorlogeSysteme``, les tests
une ``HorlogeFixe``.
"""

from datetime import date, datetime, timedelta
from typing import Protocol


class Horloge(Protocol):
    """Source de la date et de l'heure, remplaçable dans les tests."""

    def aujourd_hui(self) -> date:
        """Renvoie la date du jour."""

    def maintenant(self) -> datetime:
        """Renvoie la date et l'heure, à la seconde."""


class HorlogeSysteme:
    """Horloge réelle, utilisée par l'application."""

    def aujourd_hui(self) -> date:
        """Renvoie la date du jour selon le système."""
        return date.today()

    def maintenant(self) -> datetime:
        """Renvoie l'heure du système, sans les microsecondes."""
        return datetime.now().replace(microsecond=0)


class HorlogeFixe:
    """Horloge arrêtée sur un moment choisi, pour les tests."""

    def __init__(self, moment: datetime) -> None:
        """Arrête l'horloge sur un moment donné.

        Args:
            moment: Date et heure que l'horloge renvoie jusqu'au prochain ``avancer``.
        """
        self._moment = moment

    def aujourd_hui(self) -> date:
        """Renvoie la date du moment imposé."""
        return self._moment.date()

    def maintenant(self) -> datetime:
        """Renvoie le moment imposé."""
        return self._moment

    def avancer(self, jours: int = 0, minutes: int = 0) -> None:
        """Fait passer le temps.

        Args:
            jours: Nombre de jours à ajouter.
            minutes: Nombre de minutes à ajouter.
        """
        self._moment += timedelta(days=jours, minutes=minutes)
