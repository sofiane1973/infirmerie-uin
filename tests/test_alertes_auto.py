"""Tests de la tâche automatique infirmerie-alertes."""

import json
import logging
import sys
from pathlib import Path

import pytest

from infirmerie.alertes_auto import (
    _configurer_journal,
    _creer_parseur,
    _fermer_journal,
    executer,
    main,
)
from infirmerie.horloge import HorlogeFixe
from infirmerie.modeles import EtatLot, Lot
from infirmerie.stockage import DepotSqlite


@pytest.mark.parametrize(
    "arguments",
    [["--db", "base.db", "--jours", "-3"], ["--db", "base.db", "--format", "xml"], []],
    ids=["jours-negatif", "format-xml", "db-absent"],
)
def test_arguments_invalides_code_deux(arguments: list[str]) -> None:
    """Des arguments invalides arrêtent la commande avec le code 2."""
    with pytest.raises(SystemExit) as arret:
        _creer_parseur().parse_args(arguments)

    assert arret.value.code == 2


def test_valeurs_par_defaut() -> None:
    """Sans option, la fenêtre est de 30 jours et le format JSON."""
    arguments = _creer_parseur().parse_args(["--db", "base.db"])

    assert (arguments.db, arguments.jours, arguments.format) == (Path("base.db"), 30, "json")
    assert arguments.sortie is None
    assert not arguments.verbeux


def test_journal_ecrit_dans_logs_sans_doublon(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Configurer deux fois le journal garde deux handlers et écrit dans logs/alertes.log."""
    monkeypatch.chdir(tmp_path)
    _configurer_journal(verbeux=False)
    journal = _configurer_journal(verbeux=True)
    try:
        journal.info("Essai du journal.")
        assert len(journal.handlers) == 2
        assert journal.handlers[1].level == logging.DEBUG
    finally:
        _fermer_journal(journal)

    assert "Essai du journal." in (tmp_path / "logs" / "alertes.log").read_text(encoding="utf-8")


@pytest.fixture
def base(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, lots_paracetamol: list[Lot]) -> Path:
    """Chemin de la base de la fixture depot, avec les lots du paracétamol.

    Le dossier courant devient tmp_path : logs/ et exports/ y sont écrits.
    """
    monkeypatch.chdir(tmp_path)
    return tmp_path / "test.db"


def test_tache_renvoie_zero_et_ecrit(base: Path, horloge: HorlogeFixe, tmp_path: Path) -> None:
    """Code 0 et fichier JSON du jour, avec l'alerte PERIME de PARA-24X."""
    code = executer(["--db", str(base)], horloge)

    assert code == 0
    fichier = tmp_path / "exports" / "alertes_2026-11-26.json"
    alertes = json.loads(fichier.read_text(encoding="utf-8"))
    assert {"niveau": "PERIME", "numero_lot": "PARA-24X"}.items() <= alertes[0].items()


def test_tache_base_introuvable_renvoie_un(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, horloge: HorlogeFixe
) -> None:
    """Une base absente donne le code 1, sans créer de fichier de base vide."""
    monkeypatch.chdir(tmp_path)
    absente = tmp_path / "absente.db"

    assert executer(["--db", str(absente)], horloge) == 1
    assert not absente.exists()


def test_tache_marque_les_lots_perimes(
    base: Path, horloge: HorlogeFixe, depot: DepotSqlite, lots_paracetamol: list[Lot]
) -> None:
    """Après la tâche, PARA-24X est relu à l'état EXPIRED."""
    executer(["--db", str(base)], horloge)

    perime_id = lots_paracetamol[0].id
    assert perime_id is not None
    relu = depot.trouver_lot(perime_id)
    assert relu is not None
    assert relu.etat == EtatLot.EXPIRED


def test_tache_ecrit_dans_le_journal(base: Path, horloge: HorlogeFixe, tmp_path: Path) -> None:
    """logs/alertes.log contient le résumé et le fichier écrit."""
    executer(["--db", str(base)], horloge)

    journal = (tmp_path / "logs" / "alertes.log").read_text(encoding="utf-8")
    assert "1 lot(s) passé(s) à l'état EXPIRED." in journal
    assert "Fichier écrit" in journal


def test_tache_format_csv(base: Path, horloge: HorlogeFixe, tmp_path: Path) -> None:
    """Avec --format csv, la première ligne est l'en-tête de l'export alertes."""
    executer(["--db", str(base), "--format", "csv"], horloge)

    fichier = tmp_path / "exports" / "alertes_2026-11-26.csv"
    premiere = fichier.read_text(encoding="utf-8-sig").splitlines()[0]
    assert premiere == "niveau;medicament;numero_lot;date_peremption;quantite;message"


@pytest.mark.usefixtures("depot")
def test_tache_sans_alerte_csv_garde_les_en_tetes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, horloge: HorlogeFixe
) -> None:
    """Sur une base sans aucune alerte, le fichier CSV contient quand même la ligne d'en-têtes."""
    monkeypatch.chdir(tmp_path)

    code = executer(["--db", str(tmp_path / "test.db"), "--format", "csv"], horloge)

    assert code == 0
    fichier = tmp_path / "exports" / "alertes_2026-11-26.csv"
    assert fichier.read_text(encoding="utf-8-sig").splitlines() == [
        "niveau;medicament;numero_lot;date_peremption;quantite;message"
    ]


def test_tache_fichier_qui_n_est_pas_une_base(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, horloge: HorlogeFixe
) -> None:
    """Un fichier qui n'est pas une base SQLite donne le code 1, sans trace d'erreur."""
    monkeypatch.chdir(tmp_path)
    faux = tmp_path / "faux.db"
    faux.write_text("ceci n'est pas une base", encoding="utf-8")

    assert executer(["--db", str(faux)], horloge) == 1


def test_main_quitte_avec_le_code(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Main transmet le code de executer à sys.exit."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["infirmerie-alertes", "--db", "absente.db"])

    with pytest.raises(SystemExit) as arret:
        main()

    assert arret.value.code == 1
