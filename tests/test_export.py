"""Tests de l'écriture et de l'export des fichiers."""

import json
from datetime import date
from pathlib import Path

from infirmerie.import_export import (
    EtatExport,
    FormatExport,
    Ligne,
    ecrire_lignes,
    exporter,
)
from infirmerie.modeles import Consultation, DemandeDelivrance, Lot, Medicament
from infirmerie.services import Registre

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


def test_export_stock_csv(tmp_path: Path, registre: Registre, lots_paracetamol: list[Lot]) -> None:
    """Le stock exporté compte 3 lots, avec l'en-tête exact du contrat."""
    chemin = exporter(EtatExport.STOCK, FormatExport.CSV, tmp_path, registre)
    assert chemin.name == "stock_2026-11-26.csv"
    lignes = chemin.read_text(encoding="utf-8-sig").splitlines()
    assert len(lignes) == 4
    assert lignes[0] == (
        "medicament;dosage;numero_lot;date_reception;date_peremption;quantite_restante;unite;etat"
    )
    assert lignes[2] == "Paracétamol;500 mg;PARA-25A;2026-06-02;2027-04-30;78;comprimé;AVAILABLE"


def _delivrer_80(registre: Registre, consultation: Consultation, medicament: Medicament) -> None:
    """Délivre 80 comprimés de paracétamol à la consultation."""
    assert consultation.id is not None
    assert medicament.id is not None
    registre.delivrances.delivrer(
        consultation.id, [DemandeDelivrance(medicament.id, 80)], "Aïssata Maïga"
    )


def test_export_delivrances_json(
    tmp_path: Path,
    registre: Registre,
    consultation_amina: Consultation,
    paracetamol: Medicament,
    lots_paracetamol: list[Lot],
) -> None:
    """Deux lignes exportées : la première vient de PARA-25A, 78 comprimés."""
    _delivrer_80(registre, consultation_amina, paracetamol)
    chemin = exporter(EtatExport.DELIVRANCES, FormatExport.JSON, tmp_path, registre)
    objets = json.loads(chemin.read_text(encoding="utf-8"))
    assert len(objets) == 2
    assert objets[0]["matricule"] == "INF-2304096"
    assert objets[0]["numero_lot"] == "PARA-25A"
    assert objets[0]["quantite"] == 78
    entetes = ["date_heure", "matricule", "medicament", "dosage", "numero_lot", "quantite", "unite"]
    assert list(objets[0]) == entetes


def test_export_delivrances_periode_vide(
    tmp_path: Path,
    registre: Registre,
    consultation_amina: Consultation,
    paracetamol: Medicament,
    lots_paracetamol: list[Lot],
) -> None:
    """Une période qui précède la délivrance donne un JSON vide."""
    _delivrer_80(registre, consultation_amina, paracetamol)
    veille = date(2026, 11, 25)
    chemin = exporter(
        EtatExport.DELIVRANCES, FormatExport.JSON, tmp_path, registre, debut=veille, fin=veille
    )
    assert json.loads(chemin.read_text(encoding="utf-8")) == []


def test_export_alertes_csv(
    tmp_path: Path, registre: Registre, lots_paracetamol: list[Lot]
) -> None:
    """La première alerte est le lot périmé PARA-24X."""
    chemin = exporter(EtatExport.ALERTES, FormatExport.CSV, tmp_path, registre)
    assert chemin.name == "alertes_2026-11-26.csv"
    lignes = chemin.read_text(encoding="utf-8-sig").splitlines()
    assert lignes[1].startswith("PERIME;Paracétamol 500 mg;PARA-24X;2026-10-31;10;")
