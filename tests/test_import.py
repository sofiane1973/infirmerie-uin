"""Tests de l'import CSV : patients, médicaments et lots."""

from pathlib import Path

import pytest

from infirmerie.erreurs import DonneeInvalide
from infirmerie.horloge import HorlogeFixe
from infirmerie.import_export import importer_patients
from infirmerie.services import PatientService
from infirmerie.stockage import DepotSqlite

EN_TETE_PATIENTS = (
    "matricule;nom;prenom;categorie;filiere;niveau;fonction;statut;telephone;contact_urgence;"
    "informations"
)
AMINA = "INF-2304096;Ibrahim;Amina;ETUDIANT;Informatique;L2;;ACTIF;;;"
HAMANI = "PER-2304011;Garba;Hamani;PERSONNEL;;;Vigile;ACTIF;;;"
MOUSSA = "ECO-2304120;Moussa;Issa;ETUDIANT;Économie;M1;;ACTIF;+227 90 00 00 07;;Asthme"


@pytest.fixture
def patients(depot: DepotSqlite, horloge: HorlogeFixe) -> PatientService:
    """Service des patients sur la base temporaire."""
    return PatientService(depot, horloge)


def _fichier(dossier: Path, *lignes: str) -> Path:
    """Écrit un fichier CSV dans le dossier temporaire du test et renvoie son chemin."""
    chemin = dossier / "import.csv"
    chemin.write_text("\n".join(lignes) + "\n", encoding="utf-8")
    return chemin


def test_import_patients_valides(tmp_path: Path, patients: PatientService) -> None:
    """Deux étudiants et un membre du personnel : trois lignes lues, trois importées."""
    rapport = importer_patients(
        _fichier(tmp_path, EN_TETE_PATIENTS, AMINA, HAMANI, MOUSSA), patients
    )

    assert (rapport.lues, rapport.importees, rapport.rejets) == (3, 3, [])


def test_import_signale_les_lignes_invalides(tmp_path: Path, patients: PatientService) -> None:
    """L'ancien format en ligne 3 et un préfixe faux en ligne 5 sont rejetés, le reste importé."""
    chemin = _fichier(
        tmp_path,
        EN_TETE_PATIENTS,
        AMINA,
        "UIN-INFO-123-0426;Sani;Moussa;ETUDIANT;Informatique;L1;;ACTIF;;;",
        HAMANI,
        "INF-2304200;Ali;Mariama;ETUDIANT;Droit;L3;;ACTIF;;;",
        MOUSSA,
    )

    rapport = importer_patients(chemin, patients)

    assert rapport.importees == 3
    assert [rejet.ligne for rejet in rapport.rejets] == [3, 5]
    assert "Matricule invalide" in rapport.rejets[0].cause
    assert "doit commencer par DRO-" in rapport.rejets[1].cause


def test_import_ligne_incomplete_rejetee(tmp_path: Path, patients: PatientService) -> None:
    """Une ligne réduite au matricule est rejetée avec une cause lisible."""
    rapport = importer_patients(_fichier(tmp_path, EN_TETE_PATIENTS, "INF-2304096"), patients)

    [rejet] = rapport.rejets
    assert rejet.ligne == 2
    assert "obligatoire" in rejet.cause


def test_import_fichier_absent(tmp_path: Path, patients: PatientService) -> None:
    """Un fichier qui n'existe pas est signalé."""
    with pytest.raises(DonneeInvalide, match="Fichier introuvable : absent.csv"):
        importer_patients(tmp_path / "absent.csv", patients)


def test_import_en_tetes_inattendus(tmp_path: Path, patients: PatientService) -> None:
    """Un fichier séparé par des virgules n'a pas les en-têtes attendus."""
    chemin = _fichier(tmp_path, EN_TETE_PATIENTS.replace(";", ","), AMINA.replace(";", ","))

    with pytest.raises(DonneeInvalide, match="En-têtes inattendus"):
        importer_patients(chemin, patients)


def test_import_matricule_en_double_rejete(tmp_path: Path, patients: PatientService) -> None:
    """Le même matricule deux fois : la seconde ligne est rejetée."""
    rapport = importer_patients(_fichier(tmp_path, EN_TETE_PATIENTS, AMINA, AMINA), patients)

    assert rapport.importees == 1
    [rejet] = rapport.rejets
    assert rejet.ligne == 3
    assert "déjà utilisé" in rejet.cause
