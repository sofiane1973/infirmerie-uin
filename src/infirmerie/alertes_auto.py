"""Tâche automatique : marque les lots périmés et exporte les alertes, sans ouvrir l'application.

Usage : uv run infirmerie-alertes --db CHEMIN [--jours N] [--sortie CHEMIN]
                                  [--format {csv,json}] [--verbeux]

Codes de retour : 0 en cas de succès, 1 en cas d'erreur (base introuvable, SQLite, écriture),
2 si les arguments sont invalides.
"""

import argparse
import logging
import sqlite3
import sys
from collections import Counter
from pathlib import Path
from typing import Final

from infirmerie.erreurs import ErreurMetier
from infirmerie.horloge import Horloge, HorlogeSysteme
from infirmerie.import_export import EN_TETES_EXPORT_ALERTES, FormatExport, Ligne, ecrire_lignes
from infirmerie.modeles import Alerte, NiveauAlerte
from infirmerie.services import JOURS_ALERTE_DEFAUT, AlerteService
from infirmerie.stockage import DepotSqlite

NOM_JOURNAL: Final = "infirmerie.alertes"
FICHIER_JOURNAL: Final = Path("logs") / "alertes.log"
FORMAT_JOURNAL: Final = "%(asctime)s %(levelname)s %(name)s %(message)s"
DOSSIER_EXPORTS: Final = Path("exports")
AGENT: Final = "systeme"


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


def executer(arguments: list[str] | None = None, horloge: Horloge | None = None) -> int:
    """Marque les lots périmés, puis écrit le fichier des alertes.

    Args:
        arguments: Arguments de la ligne de commande ; None : ceux de sys.argv.
        horloge: Source de la date ; None : l'horloge du système.

    Returns:
        0 en cas de succès, avec ou sans alerte ; 1 si la base est introuvable, en cas
        d'erreur SQLite, d'écriture impossible ou d'erreur métier. Des arguments invalides
        arrêtent argparse avec le code 2.
    """
    options = _creer_parseur().parse_args(arguments)
    journal = _configurer_journal(options.verbeux)
    horloge = horloge or HorlogeSysteme()
    try:
        # Avant toute connexion : SQLite créerait sinon une base vide.
        if not options.db.is_file():
            journal.error("Base introuvable : %s.", options.db)
            return 1
        return _verifier(options, horloge, journal)
    finally:
        _fermer_journal(journal)


def _verifier(options: argparse.Namespace, horloge: Horloge, journal: logging.Logger) -> int:
    """Marque les lots périmés, liste les alertes et les écrit ; renvoie le code de retour."""
    journal.info("Vérification des alertes : fenêtre de %d jours.", options.jours)
    depot: DepotSqlite | None = None
    try:
        depot = DepotSqlite(options.db)
        service = AlerteService(depot, horloge)
        journal.info("%d lot(s) passé(s) à l'état EXPIRED.", service.marquer_perimes(AGENT))
        alertes = service.toutes(options.jours)
        _resumer(alertes, journal)
        format_fichier = FormatExport(options.format)
        sortie = options.sortie or _sortie_par_defaut(horloge, format_fichier)
        lignes = [_ligne(alerte) for alerte in alertes]
        chemin = ecrire_lignes(lignes, sortie, format_fichier, en_tetes=EN_TETES_EXPORT_ALERTES)
        journal.info("Fichier écrit : %s", chemin)
        return 0
    except (ErreurMetier, sqlite3.Error, OSError) as erreur:
        journal.error("Vérification interrompue : %s", erreur)
        return 1
    finally:
        if depot is not None:
            depot.fermer()


def _sortie_par_defaut(horloge: Horloge, format_fichier: FormatExport) -> Path:
    """exports/alertes_<AAAA-MM-JJ>.<format>, avec la date du jour."""
    return DOSSIER_EXPORTS / f"alertes_{horloge.aujourd_hui().isoformat()}.{format_fichier}"


def _resumer(alertes: list[Alerte], journal: logging.Logger) -> None:
    """« 5 alerte(s) : 1 PERIME, 2 STOCK, 2 DELAI. » en WARNING, ou « Aucune alerte. »."""
    if not alertes:
        journal.info("Aucune alerte.")
        return
    par_niveau = Counter(alerte.niveau for alerte in alertes)
    detail = ", ".join(f"{par_niveau[niveau]} {niveau}" for niveau in NiveauAlerte)
    journal.warning("%d alerte(s) : %s.", len(alertes), detail)


def _ligne(alerte: Alerte) -> Ligne:
    """Une alerte avec les clés de l'export alertes (contrat, section 11.2)."""
    return {
        "niveau": alerte.niveau.value,
        "medicament": alerte.medicament,
        "numero_lot": alerte.numero_lot,
        "date_peremption": (
            None if alerte.date_peremption is None else alerte.date_peremption.isoformat()
        ),
        "quantite": alerte.quantite,
        "message": alerte.message,
    }


def main() -> None:
    """Point d'entrée de uv run infirmerie-alertes : quitte avec le code de executer."""
    sys.exit(executer())
