"""Crée la base de démonstration et y importe les fichiers de data/.

La base est le fichier indiqué par la variable d'environnement INFIRMERIE_DB, sinon
data/infirmerie.db. Le bilan de chaque import est écrit dans le journal, ligne rejetée comprise.

Usage : uv run python scripts/charger_donnees.py
"""

import logging
import os
import sys
from pathlib import Path

from infirmerie.horloge import HorlogeSysteme
from infirmerie.import_export import (
    RapportImport,
    importer_lots,
    importer_medicaments,
    importer_patients,
)
from infirmerie.services import CatalogueService, PatientService
from infirmerie.stockage import DepotSqlite

DOSSIER = Path(__file__).resolve().parent.parent / "data"
logger = logging.getLogger("charger_donnees")


def journaliser(rapport: RapportImport) -> None:
    """Écrit dans le journal le bilan d'un import et la cause de chaque ligne rejetée."""
    logger.info(
        "%s : %d ligne(s) lue(s), %d importée(s), %d rejetée(s).",
        rapport.fichier,
        rapport.lues,
        rapport.importees,
        len(rapport.rejets),
    )
    for rejet in rapport.rejets:
        logger.warning("  ligne %d : %s", rejet.ligne, rejet.cause)


def main() -> int:
    """Remplit une base neuve avec les patients, les médicaments puis les lots.

    Returns:
        0 si la base a été remplie, 1 si elle existait déjà.
    """
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    chemin = Path(os.environ.get("INFIRMERIE_DB", DOSSIER / "infirmerie.db"))
    if chemin.exists():
        logger.error("La base %s existe déjà : supprimez-la pour repartir de zéro.", chemin)
        return 1
    depot = DepotSqlite(chemin)
    try:
        depot.creer_schema()
        horloge = HorlogeSysteme()
        catalogue = CatalogueService(depot, horloge)
        journaliser(importer_patients(DOSSIER / "patients.csv", PatientService(depot, horloge)))
        journaliser(importer_medicaments(DOSSIER / "medicaments.csv", catalogue))
        journaliser(importer_lots(DOSSIER / "lots.csv", catalogue, "import"))
    finally:
        depot.fermer()
    logger.info("Base de démonstration prête : %s", chemin)
    return 0


if __name__ == "__main__":
    sys.exit(main())
