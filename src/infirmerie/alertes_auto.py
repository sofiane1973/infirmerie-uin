"""Tâche automatique : marque les lots périmés et exporte les alertes, sans ouvrir l'application.

Usage : uv run infirmerie-alertes --db CHEMIN [--jours N] [--sortie CHEMIN]
                                  [--format {csv,json}] [--verbeux]

Codes de retour : 0 en cas de succès, 1 en cas d'erreur (base introuvable, SQLite, écriture),
2 si les arguments sont invalides.
"""

import argparse
import logging
from pathlib import Path
from typing import Final

from infirmerie.services import JOURS_ALERTE_DEFAUT

NOM_JOURNAL: Final = "infirmerie.alertes"
FICHIER_JOURNAL: Final = Path("logs") / "alertes.log"
FORMAT_JOURNAL: Final = "%(asctime)s %(levelname)s %(name)s %(message)s"


def _jours(texte: str) -> int:
    """Convertit l'option --jours en entier positif ou nul.

    Raises:
        argparse.ArgumentTypeError: Si le texte n'est pas un entier positif ou nul ; argparse
            affiche alors le message et termine avec le code 2.
    """
    try:
        valeur = int(texte)
    except ValueError:
        raise argparse.ArgumentTypeError("doit être un entier positif ou nul") from None
    if valeur < 0:
        raise argparse.ArgumentTypeError("doit être un entier positif ou nul")
    return valeur


def _creer_parseur() -> argparse.ArgumentParser:
    """Décrit les cinq options de la commande (contrat, section 13)."""
    parseur = argparse.ArgumentParser(
        prog="infirmerie-alertes",
        description="Marque les lots périmés et exporte les alertes de stock.",
    )
    parseur.add_argument(
        "--db", required=True, type=Path, help="base SQLite de l'infirmerie, qui doit exister"
    )
    parseur.add_argument(
        "--jours",
        type=_jours,
        default=JOURS_ALERTE_DEFAUT,
        help="fenêtre des péremptions proches, en jours (30 par défaut)",
    )
    parseur.add_argument(
        "--sortie",
        type=Path,
        default=None,
        help="fichier à écrire (par défaut exports/alertes_<AAAA-MM-JJ>.<format>)",
    )
    parseur.add_argument(
        "--format", choices=["csv", "json"], default="json", help="format du fichier (json)"
    )
    parseur.add_argument(
        "--verbeux", action="store_true", help="affiche aussi les messages de détail"
    )
    return parseur


def _fermer_journal(journal: logging.Logger) -> None:
    """Ferme et retire les handlers du journal : sous Windows, un fichier ouvert est verrouillé."""
    for handler in list(journal.handlers):
        handler.close()
        journal.removeHandler(handler)


def _configurer_journal(verbeux: bool) -> logging.Logger:
    """Prépare le journal infirmerie.alertes : fichier logs/alertes.log et console.

    Les anciens handlers sont d'abord retirés : la commande peut être lancée plusieurs fois
    dans le même processus, par exemple par les tests.

    Args:
        verbeux: Si vrai, la console affiche aussi les messages DEBUG.

    Returns:
        Le journal configuré.
    """
    journal = logging.getLogger(NOM_JOURNAL)
    journal.setLevel(logging.DEBUG)
    journal.propagate = False
    _fermer_journal(journal)
    FICHIER_JOURNAL.parent.mkdir(parents=True, exist_ok=True)
    fichier = logging.FileHandler(FICHIER_JOURNAL, encoding="utf-8")
    fichier.setLevel(logging.INFO)
    console = logging.StreamHandler()
    console.setLevel(logging.DEBUG if verbeux else logging.INFO)
    for handler in (fichier, console):
        handler.setFormatter(logging.Formatter(FORMAT_JOURNAL))
        journal.addHandler(handler)
    return journal
