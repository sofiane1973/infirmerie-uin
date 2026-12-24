"""Fixtures communes à tous les tests."""

from collections.abc import Iterator
from datetime import date, datetime
from pathlib import Path

import pytest

from infirmerie.horloge import HorlogeFixe
from infirmerie.modeles import (
    CategoriePatient,
    Conditionnement,
    Consultation,
    Dosage,
    IssueConsultation,
    Lot,
    Medicament,
    Patient,
)
from infirmerie.services import ConsultationService, PatientService, Registre, creer_registre
from infirmerie.stockage import DepotSqlite


@pytest.fixture
def horloge() -> HorlogeFixe:
    """Horloge arrêtée au 26/11/2026 à 10 h."""
    return HorlogeFixe(datetime(2026, 11, 26, 10, 0))


@pytest.fixture
def depot(tmp_path: Path) -> Iterator[DepotSqlite]:
    """Base SQLite temporaire avec son schéma, fermée après le test."""
    depot = DepotSqlite(tmp_path / "test.db")
    depot.creer_schema()
    yield depot
    depot.fermer()


# --- Personne A ---
@pytest.fixture
def patient_amina(depot: DepotSqlite, horloge: HorlogeFixe) -> Patient:
    """Étudiante enregistrée : INF-2304096, Amina Ibrahim, Informatique, L2."""
    return PatientService(depot, horloge).ajouter(
        Patient(
            "INF-2304096",
            "Ibrahim",
            "Amina",
            CategoriePatient.ETUDIANT,
            filiere="Informatique",
            niveau="L2",
        )
    )


@pytest.fixture
def patient_personnel(depot: DepotSqlite, horloge: HorlogeFixe) -> Patient:
    """Personnel enregistré : PER-2304011, Hamani Garba, Vigile."""
    return PatientService(depot, horloge).ajouter(
        Patient("PER-2304011", "Garba", "Hamani", CategoriePatient.PERSONNEL, fonction="Vigile")
    )


@pytest.fixture
def consultation_amina(
    depot: DepotSqlite, horloge: HorlogeFixe, patient_amina: Patient
) -> Consultation:
    """Consultation d'Amina le 26/11/2026 à 10 h : « Céphalées », issue Médicament."""
    assert patient_amina.id is not None
    return ConsultationService(depot, horloge).creer(
        patient_amina.id, "Céphalées", IssueConsultation.MEDICAMENT, "Aïssata Maïga"
    )


@pytest.fixture
def registre(depot: DepotSqlite, horloge: HorlogeFixe) -> Registre:
    """Tous les services sur la base temporaire, horloge au 26/11/2026 à 10 h."""
    return creer_registre(depot, horloge)


# --- Personne B ---


@pytest.fixture
def paracetamol(depot: DepotSqlite) -> Medicament:
    """Paracétamol 500 mg en comprimés, plaquettes de 10, seuil d'alerte de 20."""
    return depot.ajouter_medicament(
        Medicament(
            nom="Paracétamol",
            forme="comprimé",
            dosage=Dosage(500, "mg"),
            unite_reference="comprimé",
            seuil_minimal=20,
            conditionnement=Conditionnement("plaquette", 10),
        )
    )


@pytest.fixture
def lots_paracetamol(depot: DepotSqlite, paracetamol: Medicament) -> list[Lot]:
    """Trois lots : PARA-24X périmé, PARA-25A et PARA-25B délivrables (118 au total)."""
    assert paracetamol.id is not None
    lots = [
        Lot(paracetamol.id, "PARA-24X", 100, date(2026, 1, 15), date(2026, 10, 31), 10),
        Lot(paracetamol.id, "PARA-25A", 120, date(2026, 6, 2), date(2027, 4, 30), 78),
        Lot(paracetamol.id, "PARA-25B", 40, date(2026, 11, 2), date(2027, 9, 30), 40),
    ]
    return [depot.ajouter_lot(lot) for lot in lots]
