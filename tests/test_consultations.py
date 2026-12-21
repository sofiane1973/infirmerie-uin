"""Tests des consultations : issues, modèle Consultation, dépôt et service."""

from datetime import datetime

import pytest

from infirmerie.erreurs import DonneeInvalide
from infirmerie.modeles import Consultation, IssueConsultation, Orientation, PremiersSoins

MATIN = datetime(2026, 11, 26, 10, 0)


def test_premiers_soins_vides_refuses() -> None:
    """Une description de premiers soins faite d'espaces est refusée."""
    with pytest.raises(DonneeInvalide, match="Décrivez les premiers soins"):
        PremiersSoins("  ")


def test_orientation_sans_etablissement() -> None:
    """RG18 : une orientation sans établissement est refusée."""
    with pytest.raises(DonneeInvalide, match="établissement d'orientation"):
        Orientation("")


@pytest.mark.parametrize("motif", ["", "   ", "x" * 201], ids=["vide", "espaces", "201"])
def test_motif_vide_ou_trop_long_refuse(motif: str) -> None:
    """Le motif est obligatoire et fait 200 caractères au plus."""
    with pytest.raises(DonneeInvalide, match="Le motif est obligatoire"):
        Consultation(1, MATIN, motif, IssueConsultation.MEDICAMENT, "Aïssata Maïga")


@pytest.mark.parametrize(
    ("issue", "detail", "message"),
    [
        (IssueConsultation.PREMIERS_SOINS, Orientation("CHU"), "Décrivez les premiers soins"),
        (IssueConsultation.ORIENTATION, None, "établissement d'orientation"),
        (IssueConsultation.MEDICAMENT, PremiersSoins("Pansement"), "n'a pas de détail"),
    ],
    ids=["soins-avec-orientation", "orientation-sans-detail", "medicament-avec-soins"],
)
def test_detail_incoherent_avec_issue_refuse(
    issue: IssueConsultation, detail: PremiersSoins | Orientation | None, message: str
) -> None:
    """Le détail doit correspondre à l'issue de la consultation."""
    with pytest.raises(DonneeInvalide, match=message):
        Consultation(1, MATIN, "Chute", issue, "Aïssata Maïga", detail=detail)


def test_issue_medicament_sans_detail() -> None:
    """Une consultation Médicament se crée sans détail."""
    consultation = Consultation(1, MATIN, " Céphalées ", IssueConsultation.MEDICAMENT, "Aïssata")

    assert consultation.motif == "Céphalées"
    assert consultation.detail is None
