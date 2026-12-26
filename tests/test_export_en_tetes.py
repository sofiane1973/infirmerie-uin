"""Tests des en-têtes CSV lors des exports sur base vide."""

from pathlib import Path

from infirmerie.import_export import (
    EN_TETES_EXPORT_STOCK,
    EtatExport,
    FormatExport,
    ecrire_lignes,
    exporter,
)
from infirmerie.services import Registre


def test_ecrire_lignes_csv_vide_avec_en_tetes(tmp_path: Path) -> None:
    """Un export CSV vide écrit quand même la ligne d'en-têtes fournie."""
    chemin = ecrire_lignes([], tmp_path / "vide.csv", FormatExport.CSV, en_tetes=("a", "b"))
    assert chemin.read_text(encoding="utf-8-sig").strip() == "a;b"


def test_exporter_stock_vide_ecrit_en_tetes(registre: Registre, tmp_path: Path) -> None:
    """Sur une base vide, exporter le stock CSV écrit quand même les en-têtes."""
    chemin = exporter(EtatExport.STOCK, FormatExport.CSV, tmp_path, registre)
    attendu = ";".join(EN_TETES_EXPORT_STOCK)
    assert chemin.read_text(encoding="utf-8-sig").strip() == attendu
