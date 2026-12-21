"""Tests de la tâche automatique infirmerie-alertes."""

import logging
from pathlib import Path

import pytest

from infirmerie.alertes_auto import _configurer_journal, _creer_parseur, _fermer_journal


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
