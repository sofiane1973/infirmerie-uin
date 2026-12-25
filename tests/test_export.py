"""Tests de l'écriture des fichiers d'export."""

import json
from pathlib import Path

from infirmerie.import_export import FormatExport, Ligne, ecrire_lignes

LIGNES: list[Ligne] = [
    {"medicament": "Paracétamol", "numero_lot": "PARA-25A", "quantite": 78, "etat": None},
]


def test_ecrire_csv(tmp_path: Path) -> None:
    """Le CSV commence par le BOM, utilise « ; » et laisse vide une valeur None."""
    chemin = ecrire_lignes(LIGNES, tmp_path / "stock.csv", FormatExport.CSV)
    assert chemin.read_bytes().startswith(b"\xef\xbb\xbf")
    assert chemin.read_text(encoding="utf-8-sig").splitlines() == [
        "medicament;numero_lot;quantite;etat",
        "Paracétamol;PARA-25A;78;",
    ]


def test_ecrire_json(tmp_path: Path) -> None:
    """Le JSON redonne les lignes et garde les accents en clair."""
    chemin = ecrire_lignes(LIGNES, tmp_path / "stock.json", FormatExport.JSON)
    texte = chemin.read_text(encoding="utf-8")
    assert json.loads(texte) == LIGNES
    assert "Paracétamol" in texte


def test_ecrire_cree_le_dossier(tmp_path: Path) -> None:
    """Le dossier exports/ est créé s'il manque."""
    chemin = ecrire_lignes(LIGNES, tmp_path / "exports" / "stock.csv", FormatExport.CSV)
    assert chemin.exists()


def test_ecrire_liste_vide(tmp_path: Path) -> None:
    """Une liste vide donne un CSV vide et un JSON « [] »."""
    csv_vide = ecrire_lignes([], tmp_path / "vide.csv", FormatExport.CSV)
    json_vide = ecrire_lignes([], tmp_path / "vide.json", FormatExport.JSON)
    assert csv_vide.read_bytes() == b""
    assert json_vide.read_text(encoding="utf-8") == "[]"
