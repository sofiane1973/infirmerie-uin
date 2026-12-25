"""Mise en forme des dates, des issues et des quantités pour l'affichage.

Ce module n'importe ni ``textual`` ni ``stockage`` : ses fonctions se testent sans interface.
"""

from datetime import date, datetime
from typing import Final

from infirmerie.erreurs import DonneeInvalide
from infirmerie.modeles import Conditionnement, IssueConsultation

# --- Personne A ---
_LIBELLES_ISSUES: Final = {
    IssueConsultation.MEDICAMENT: "Médicament",
    IssueConsultation.PREMIERS_SOINS: "Premiers soins",
    IssueConsultation.ORIENTATION: "Orientation",
}


def formater_date(d: date) -> str:
    """Écrit une date à la française : « 26/11/2026 »."""
    return d.strftime("%d/%m/%Y")


def formater_date_heure(dt: datetime) -> str:
    """Écrit une date et une heure à la française, sans les secondes : « 26/11/2026 10:18 »."""
    return dt.strftime("%d/%m/%Y %H:%M")


def lire_date(texte: str) -> date:
    """Lit une date saisie au format JJ/MM/AAAA.

    Raises:
        DonneeInvalide: Si le texte n'a pas ce format ou si la date n'existe pas (31/02).
    """
    try:
        return datetime.strptime(texte.strip(), "%d/%m/%Y").date()
    except ValueError:
        raise DonneeInvalide("Date invalide : utilisez le format JJ/MM/AAAA.") from None


def libelle_issue(issue: IssueConsultation) -> str:
    """Libellé affiché d'une issue : « Médicament », « Premiers soins » ou « Orientation »."""
    return _LIBELLES_ISSUES[issue]


# --- Personne B ---


def _pluriel(mot: str, nombre: int) -> str:
    """Met un mot au pluriel au-delà de 1 : « comprimé » devient « comprimés »."""
    if nombre <= 1 or mot.endswith(("s", "x", "z")):
        return mot
    return mot + "s"


def formater_quantite(
    quantite: int,
    unite: str,
    conditionnement: Conditionnement | None,
) -> str:
    """Écrit une quantité pour l'agent.

    Args:
        quantite: Nombre d'unités de référence.
        unite: Unité de référence, au singulier (« comprimé »).
        conditionnement: Conditionnement du médicament, ou None.

    Returns:
        « 118 comprimés (11 plaquettes + 8) », « 120 comprimés (12 plaquettes) »
        ou « 16 flacons ».
    """
    texte = f"{quantite} {_pluriel(unite, quantite)}"
    if conditionnement is None or conditionnement.unites == 1:
        return texte
    nombre, reste = conditionnement.presentation(quantite)
    if nombre == 0:
        return texte
    paquets = f"{nombre} {_pluriel(conditionnement.nom, nombre)}"
    return f"{texte} ({paquets} + {reste})" if reste else f"{texte} ({paquets})"
