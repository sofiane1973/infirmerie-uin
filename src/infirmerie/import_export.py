"""Import et export de fichiers CSV et JSON."""

import csv
import json
from enum import StrEnum
from pathlib import Path

# --- Personne A ---

# --- Personne B ---

Ligne = dict[str, str | int | None]


class EtatExport(StrEnum):
    """État que l'on peut exporter."""

    STOCK = "stock"
    DELIVRANCES = "delivrances"
    ALERTES = "alertes"


class FormatExport(StrEnum):
    """Format d'un fichier exporté."""

    CSV = "csv"
    JSON = "json"


def ecrire_lignes(lignes: list[Ligne], chemin: Path, format_fichier: FormatExport) -> Path:
    """Écrit des lignes dans un fichier CSV ou JSON.

    Args:
        lignes: Une ligne par dictionnaire ; toutes les lignes ont les mêmes clés.
        chemin: Fichier à écrire ; son dossier est créé au besoin.
        format_fichier: CSV (séparateur « ; ») ou JSON.

    Returns:
        Le chemin du fichier écrit.
    """
    chemin.parent.mkdir(parents=True, exist_ok=True)
    if format_fichier == FormatExport.JSON:
        texte = json.dumps(lignes, ensure_ascii=False, indent=2)
        chemin.write_text(texte, encoding="utf-8")
        return chemin
    with chemin.open("w", encoding="utf-8-sig", newline="") as fichier:
        if lignes:
            ecrivain = csv.DictWriter(fichier, fieldnames=list(lignes[0]), delimiter=";")
            ecrivain.writeheader()
            ecrivain.writerows(lignes)
    return chemin
