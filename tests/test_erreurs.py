"""Tests de la hiérarchie des erreurs métier."""

import pytest

from infirmerie.erreurs import (
    DonneeInvalide,
    ErreurMetier,
    Introuvable,
    LotNonDelivrable,
    LotPerime,
    MotifRequis,
    PatientInconnu,
    QuantiteInvalide,
    StockInsuffisant,
)


@pytest.mark.parametrize(
    "classe",
    [
        DonneeInvalide,
        Introuvable,
        PatientInconnu,
        QuantiteInvalide,
        StockInsuffisant,
        LotPerime,
        LotNonDelivrable,
        MotifRequis,
    ],
)
def test_erreurs_heritent_de_erreur_metier(classe: type[Exception]) -> None:
    """Toutes les erreurs du projet descendent de ErreurMetier."""
    assert issubclass(classe, ErreurMetier)


def test_patient_inconnu_est_un_introuvable() -> None:
    """Un patient inconnu est un cas particulier d'identifiant introuvable."""
    assert issubclass(PatientInconnu, Introuvable)


def test_erreur_porte_son_message() -> None:
    """Le message passé à l'erreur est celui que l'interface affichera."""
    assert str(StockInsuffisant("Stock insuffisant.")) == "Stock insuffisant."
