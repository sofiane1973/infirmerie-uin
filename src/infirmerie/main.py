"""Point d'entrée : ouvre la base, construit les services et lance l'interface.

La base est le fichier indiqué par la variable d'environnement INFIRMERIE_DB, sinon
data/infirmerie.db. Le journal est écrit dans logs/infirmerie.log, jamais à l'écran.
"""

import logging
import os
from pathlib import Path
from typing import Final

from infirmerie.affichage import InfirmerieApp
from infirmerie.horloge import HorlogeSysteme
from infirmerie.services import creer_registre
from infirmerie.stockage import DepotSqlite

BASE_PAR_DEFAUT: Final = "data/infirmerie.db"
FICHIER_JOURNAL: Final = Path("logs/infirmerie.log")
FORMAT_JOURNAL: Final = "%(asctime)s %(levelname)s %(name)s %(message)s"


def _configurer_journal() -> None:
    """Envoie le journal de l'application dans logs/infirmerie.log."""
    FICHIER_JOURNAL.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=FICHIER_JOURNAL, encoding="utf-8", level=logging.INFO, format=FORMAT_JOURNAL
    )


def main() -> None:
    """Ouvre la base, crée le schéma au besoin et lance l'application (Ctrl+Q pour quitter)."""
    _configurer_journal()
    chemin = Path(os.environ.get("INFIRMERIE_DB", BASE_PAR_DEFAUT))
    chemin.parent.mkdir(parents=True, exist_ok=True)
    depot = DepotSqlite(chemin)
    try:
        depot.creer_schema()
        InfirmerieApp(creer_registre(depot, HorlogeSysteme())).run()
    finally:
        depot.fermer()
