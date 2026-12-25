"""Tests des tableaux et des graphiques de statistiques."""

from datetime import datetime
from pathlib import Path

import pytest

from infirmerie.erreurs import DonneeInvalide
from infirmerie.modeles import Consultation, IssueConsultation, LigneHistoriqueDelivrance
from infirmerie.statistiques import (
    COLONNES_SEMAINES,
    consultations_par_semaine,
    graphique_consultations,
    graphique_top_medicaments,
    repartition_issues,
    top_medicaments,
)


def _consultation(jour: int, mois: int = 11) -> Consultation:
    """Consultation « Médicament » du jour donné de 2026, à 10 h."""
    return Consultation(
        1,
        datetime(2026, mois, jour, 10, 0),
        "Céphalées",
        IssueConsultation.MEDICAMENT,
        "Aïssata Maïga",
    )


def _ligne(libelle: str, quantite: int) -> LigneHistoriqueDelivrance:
    """Ligne d'historique de 500 mg, délivrée le 26/11/2026."""
    return LigneHistoriqueDelivrance(
        datetime(2026, 11, 26, 10, 0),
        "INF-2304096",
        1,
        libelle,
        "500 mg",
        "L1",
        quantite,
        "comprimé",
    )


def test_consultations_par_semaine() -> None:
    """Le lundi 30/11 commence la semaine 49."""
    consultations = [_consultation(j) for j in (23, 24, 26, 29, 30)] + [_consultation(1, 12)]
    df = consultations_par_semaine(consultations)
    assert list(df["libelle"]) == ["2026-S48", "2026-S49"]
    assert list(df["nombre"]) == [4, 2]


def test_consultations_par_semaine_vide() -> None:
    """Une liste vide donne un tableau vide avec les quatre colonnes."""
    df = consultations_par_semaine([])
    assert df.empty
    assert list(df.columns) == COLONNES_SEMAINES


def test_top_medicaments_ordre() -> None:
    """Paracétamol (30 + 20) passe avant Amoxicilline (40), Ibuprofène est écarté."""
    lignes = [
        _ligne("Paracétamol", 30),
        _ligne("Paracétamol", 20),
        _ligne("Ibuprofène", 12),
        _ligne("Amoxicilline", 40),
    ]
    df = top_medicaments(lignes, n=2)
    assert list(df["medicament"]) == ["Paracétamol 500 mg", "Amoxicilline 500 mg"]
    assert list(df["quantite"]) == [50, 40]


def test_top_medicaments_n_invalide() -> None:
    """Un n inférieur à 1 est refusé."""
    with pytest.raises(DonneeInvalide):
        top_medicaments([], n=0)


def test_repartition_issues() -> None:
    """Les trois issues sont toujours présentes, même à zéro."""
    df = repartition_issues([_consultation(26)])
    assert list(df["issue"]) == ["MEDICAMENT", "PREMIERS_SOINS", "ORIENTATION"]
    assert list(df["nombre"]) == [1, 0, 0]


def test_graphique_cree_un_png(tmp_path: Path) -> None:
    """Le graphique des consultations est un vrai fichier PNG."""
    df = consultations_par_semaine([_consultation(26)])
    chemin = graphique_consultations(df, tmp_path / "g" / "c.png")
    assert chemin.read_bytes()[:4] == b"\x89PNG"


def test_graphique_vide_refuse() -> None:
    """Un tableau vide ne donne pas de graphique."""
    with pytest.raises(DonneeInvalide):
        graphique_consultations(consultations_par_semaine([]), Path("inutile.png"))


def test_graphique_top_medicaments(tmp_path: Path) -> None:
    """Le graphique du top des médicaments est un vrai fichier PNG."""
    df = top_medicaments([_ligne("Paracétamol", 30), _ligne("Ibuprofène", 12)])
    chemin = graphique_top_medicaments(df, tmp_path / "t.png")
    assert chemin.read_bytes()[:4] == b"\x89PNG"
