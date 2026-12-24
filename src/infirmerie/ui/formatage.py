"""Mise en forme des dates, des issues et des quantités pour l'affichage.

Ce module n'importe ni ``textual`` ni ``stockage`` : ses fonctions se testent sans interface.
"""

from datetime import date, datetime
from typing import Final

from infirmerie.erreurs import DonneeInvalide
from infirmerie.modeles import IssueConsultation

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
