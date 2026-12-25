"""Statistiques de l'infirmerie : tableaux pandas et graphiques matplotlib."""

from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from infirmerie.erreurs import DonneeInvalide  # noqa: E402
from infirmerie.modeles import (  # noqa: E402
    Consultation,
    IssueConsultation,
    LigneHistoriqueDelivrance,
)

COLONNES_SEMAINES = ["annee", "semaine", "libelle", "nombre"]


def consultations_par_semaine(consultations: list[Consultation]) -> pd.DataFrame:
    """Compte les consultations par semaine ISO.

    Args:
        consultations: Consultations de la période.

    Returns:
        Un tableau aux colonnes annee, semaine, libelle (« 2026-S48 ») et nombre.
    """
    if not consultations:
        return pd.DataFrame(columns=COLONNES_SEMAINES)
    lignes = []
    for consultation in consultations:
        iso = consultation.date_heure.isocalendar()
        lignes.append({"annee": iso.year, "semaine": iso.week})
    df = pd.DataFrame(lignes)
    resultat = df.groupby(["annee", "semaine"]).size().reset_index(name="nombre")
    resultat["libelle"] = [
        f"{annee}-S{semaine:02d}"
        for annee, semaine in zip(resultat["annee"], resultat["semaine"], strict=True)
    ]
    return resultat[COLONNES_SEMAINES]


def top_medicaments(lignes: list[LigneHistoriqueDelivrance], n: int = 5) -> pd.DataFrame:
    """Classe les médicaments par quantité délivrée.

    Raises:
        DonneeInvalide: Si n est inférieur à 1.
    """
    if n < 1:
        raise DonneeInvalide("Le nombre de médicaments doit être au moins 1.")
    if not lignes:
        return pd.DataFrame(columns=["medicament", "quantite"])
    df = pd.DataFrame(
        {
            "medicament": [f"{ligne.libelle_medicament} {ligne.dosage}" for ligne in lignes],
            "quantite": [ligne.quantite for ligne in lignes],
        }
    )
    total = df.groupby("medicament")["quantite"].sum().reset_index()
    total = total.sort_values(["quantite", "medicament"], ascending=[False, True])
    return total.head(n).reset_index(drop=True)


def repartition_issues(consultations: list[Consultation]) -> pd.DataFrame:
    """Compte les consultations par issue, les trois issues étant toujours présentes."""
    compte = Counter(consultation.issue for consultation in consultations)
    return pd.DataFrame(
        {
            "issue": [issue.value for issue in IssueConsultation],
            "nombre": [compte[issue] for issue in IssueConsultation],
        }
    )


def graphique_consultations(df: pd.DataFrame, chemin: Path) -> Path:
    """Dessine les consultations par semaine en barres et enregistre un PNG.

    Raises:
        DonneeInvalide: Si le tableau est vide.
    """
    if df.empty:
        raise DonneeInvalide("Aucune donnée sur la période.")
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.bar(df["libelle"], df["nombre"], color="#2E5597")
    ax.set_title("Consultations par semaine")
    ax.set_xlabel("Semaine")
    ax.set_ylabel("Nombre de consultations")
    fig.tight_layout()
    chemin.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(chemin, dpi=120)
    plt.close(fig)
    return chemin


def graphique_top_medicaments(df: pd.DataFrame, chemin: Path) -> Path:
    """Dessine les médicaments les plus délivrés en barres horizontales et enregistre un PNG.

    Raises:
        DonneeInvalide: Si le tableau est vide.
    """
    if df.empty:
        raise DonneeInvalide("Aucune donnée sur la période.")
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.barh(df["medicament"], df["quantite"], color="#2E5597")
    ax.invert_yaxis()
    ax.set_title("Médicaments les plus délivrés")
    ax.set_xlabel("Quantité délivrée (unités de référence)")
    ax.set_ylabel("Médicament")
    fig.tight_layout()
    chemin.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(chemin, dpi=120)
    plt.close(fig)
    return chemin
