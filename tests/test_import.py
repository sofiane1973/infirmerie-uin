"""Tests de l'import CSV : patients, médicaments et lots."""

from pathlib import Path

import pytest

from infirmerie.erreurs import DonneeInvalide
from infirmerie.horloge import HorlogeFixe
from infirmerie.import_export import importer_lots, importer_medicaments, importer_patients
from infirmerie.modeles import Medicament
from infirmerie.services import CatalogueService, PatientService
from infirmerie.stockage import DepotSqlite

EN_TETE_PATIENTS = (
    "matricule;nom;prenom;categorie;filiere;niveau;fonction;statut;telephone;contact_urgence;"
    "informations"
)
AMINA = "INF-2304096;Ibrahim;Amina;ETUDIANT;Informatique;L2;;ACTIF;;;"
HAMANI = "PER-2304011;Garba;Hamani;PERSONNEL;;;Vigile;ACTIF;;;"
MOUSSA = "ECO-2304120;Moussa;Issa;ETUDIANT;Économie;M1;;ACTIF;+227 90 00 00 07;;Asthme"


EN_TETE_MEDICAMENTS = (
    "nom;forme;dosage_valeur;dosage_unite;dosage_par;unite_reference;conditionnement_nom;"
    "conditionnement_unites;seuil_minimal"
)
EN_TETE_LOTS = (
    "medicament;forme;dosage_valeur;dosage_unite;numero_lot;nb_conditionnements;peremption"
)


@pytest.fixture
def catalogue(depot: DepotSqlite, horloge: HorlogeFixe) -> CatalogueService:
    """Catalogue des médicaments sur la base temporaire, horloge au 26/11/2026."""
    return CatalogueService(depot, horloge)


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


def test_import_medicaments_conditionnement(tmp_path: Path, catalogue: CatalogueService) -> None:
    """Un médicament en plaquettes de 10 et un sirop sans conditionnement sont importés."""
    chemin = _fichier(
        tmp_path,
        EN_TETE_MEDICAMENTS,
        "Paracétamol;comprimé;500;mg;;comprimé;plaquette;10;20",
        "Paracétamol sirop;sirop;120;mg;5 ml;flacon;;;5",
    )

    rapport = importer_medicaments(chemin, catalogue)

    assert (rapport.importees, rapport.rejets) == (2, [])
    comprime, sirop = catalogue.lister()
    assert comprime.conditionnement is not None
    assert comprime.conditionnement.unites == 10
    assert sirop.conditionnement is None
    assert sirop.dosage.libelle == "120 mg/5 ml"


def test_import_lot_medicament_inconnu(tmp_path: Path, catalogue: CatalogueService) -> None:
    """Un lot d'un médicament absent du catalogue est rejeté avec son numéro de ligne."""
    chemin = _fichier(tmp_path, EN_TETE_LOTS, "Amoxicilline;gélule;500;mg;AMOX-1;3;06/2027")

    rapport = importer_lots(chemin, catalogue, "import")

    assert rapport.importees == 0
    [rejet] = rapport.rejets
    assert rejet.ligne == 2
    assert rejet.cause == "Médicament inconnu : Amoxicilline 500 mg."


def test_import_lot_converti_en_unites(
    tmp_path: Path, catalogue: CatalogueService, paracetamol: Medicament
) -> None:
    """12 plaquettes de 10 donnent un lot de 120 comprimés."""
    assert paracetamol.id is not None
    chemin = _fichier(tmp_path, EN_TETE_LOTS, "paracétamol;Comprimé;500;mg;PARA-26C;12;04/2028")

    rapport = importer_lots(chemin, catalogue, "import")

    assert rapport.importees == 1
    [lot] = catalogue.lots(paracetamol.id)
    assert lot.quantite_initiale == 120
