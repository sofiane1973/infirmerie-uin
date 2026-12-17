"""Modèle de domaine de l'infirmerie : entités, objets valeur et règles de validation.

Ce module n'importe ni ``sqlite3``, ni ``textual``, ni ``stockage``, ni ``services``.

"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from infirmerie.erreurs import DonneeInvalide

# --- Personne A ---

# --- Personne B ---

UNITES_DOSAGE: Final = ("mg", "g", "µg", "ml", "UI", "%")


class EtatLot(StrEnum):
    """État d'un lot dans le stock."""

    AVAILABLE = "AVAILABLE"
    QUARANTINE = "QUARANTINE"
    EXPIRED = "EXPIRED"
    WITHDRAWN = "WITHDRAWN"


class TypeMouvement(StrEnum):
    """Nature d'un mouvement de stock."""

    RECEPTION = "RECEPTION"
    DELIVRANCE = "DELIVRANCE"
    CORRECTION = "CORRECTION"
    ANNULATION = "ANNULATION"


@dataclass(frozen=True)
class Dosage:
    """Dosage d'un médicament : « 500 mg », « 250 mg/5 ml »."""

    valeur: float
    unite: str
    par: str | None = None

    def __post_init__(self) -> None:
        """Vérifie la valeur et l'unité.

        Raises:
            DonneeInvalide: Si la valeur n'est pas strictement positive ou si l'unité
                est inconnue.
        """
        if self.valeur <= 0:
            raise DonneeInvalide("Le dosage doit être strictement positif.")
        if self.unite not in UNITES_DOSAGE:
            raise DonneeInvalide(f"Unité de dosage inconnue : {self.unite}.")

    @property
    def libelle(self) -> str:
        """Texte affiché : « 500 mg » ou « 250 mg/5 ml »."""
        texte = f"{self.valeur:g} {self.unite}"
        return f"{texte}/{self.par}" if self.par else texte
