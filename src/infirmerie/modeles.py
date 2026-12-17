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


@dataclass(frozen=True)
class Conditionnement:
    """Conditionnement de vente : « plaquette » de 10 comprimés."""

    nom: str
    unites: int

    def __post_init__(self) -> None:
        """Vérifie le nom et le nombre d'unités.

        Raises:
            DonneeInvalide: Si le nom est vide ou si le nombre d'unités n'est pas positif.
        """
        if not self.nom.strip():
            raise DonneeInvalide("Le nom du conditionnement est obligatoire.")
        if self.unites <= 0:
            raise DonneeInvalide("Un conditionnement contient au moins une unité.")

    def presentation(self, total: int) -> tuple[int, int]:
        """Découpe un total d'unités en conditionnements entiers et unités restantes.

        Args:
            total: Nombre total d'unités (118 comprimés, par exemple).

        Returns:
            Le couple (conditionnements, unités restantes) : 118 donne (11, 8).
        """
        return divmod(total, self.unites)


class Medicament:
    """Médicament du catalogue : nom, forme, dosage, seuil d'alerte."""

    def __init__(
        self,
        nom: str,
        forme: str,
        dosage: Dosage,
        unite_reference: str,
        seuil_minimal: int = 0,
        conditionnement: Conditionnement | None = None,
        id: int | None = None,
    ) -> None:
        """Crée un médicament en validant chaque champ."""
        self.nom = nom
        self.forme = forme
        self.dosage = dosage
        self.unite_reference = unite_reference
        self.seuil_minimal = seuil_minimal
        self.conditionnement = conditionnement
        self.id = id

    @property
    def nom(self) -> str:
        """Nom du médicament, sans espaces autour."""
        return self._nom

    @nom.setter
    def nom(self, valeur: str) -> None:
        valeur = valeur.strip()
        if not valeur:
            raise DonneeInvalide("Le nom du médicament est obligatoire.")
        self._nom = valeur

    @property
    def forme(self) -> str:
        """Forme du médicament : comprimé, sirop, etc."""
        return self._forme

    @forme.setter
    def forme(self, valeur: str) -> None:
        valeur = valeur.strip()
        if not valeur:
            raise DonneeInvalide("La forme du médicament est obligatoire.")
        self._forme = valeur

    @property
    def unite_reference(self) -> str:
        """Unité de comptage du stock : comprimé, flacon, etc."""
        return self._unite_reference

    @unite_reference.setter
    def unite_reference(self, valeur: str) -> None:
        valeur = valeur.strip()
        if not valeur:
            raise DonneeInvalide("L'unité de référence est obligatoire.")
        self._unite_reference = valeur

    @property
    def seuil_minimal(self) -> int:
        """Stock en dessous duquel une alerte est levée."""
        return self._seuil_minimal

    @seuil_minimal.setter
    def seuil_minimal(self, valeur: int) -> None:
        if valeur < 0:
            raise DonneeInvalide("Le seuil minimal doit être positif ou nul.")
        self._seuil_minimal = valeur

    @property
    def libelle(self) -> str:
        """Texte affiché : « Paracétamol 500 mg »."""
        return f"{self.nom} {self.dosage.libelle}"
