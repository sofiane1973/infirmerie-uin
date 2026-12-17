"""Tests des patients : code de filière, matricule, modèle Patient et dépôt."""

import pytest

from infirmerie.erreurs import DonneeInvalide, PatientInconnu
from infirmerie.horloge import HorlogeFixe
from infirmerie.modeles import CategoriePatient, Patient, code_filiere
from infirmerie.services import PatientService
from infirmerie.stockage import DepotSqlite


@pytest.mark.parametrize(
    ("filiere", "code"),
    [("Informatique", "INF"), ("Économie", "ECO"), ("Génie civil", "GEN")],
)
def test_code_filiere_trois_premieres_lettres(filiere: str, code: str) -> None:
    """Le code est fait des trois premières lettres, sans accents, en majuscules."""
    assert code_filiere(filiere) == code


def test_code_filiere_trop_courte_refusee() -> None:
    """Une filière de moins de trois lettres est refusée."""
    with pytest.raises(DonneeInvalide, match="au moins trois lettres"):
        code_filiere("IA")


def test_code_filiere_per_reserve() -> None:
    """Le code PER est réservé au personnel."""
    with pytest.raises(DonneeInvalide, match="réservé au personnel"):
        code_filiere("Perfectionnement")


def test_etudiant_valide_est_cree() -> None:
    """Le matricule et le niveau sont mis en majuscules ; nom complet et rattachement."""
    patient = Patient(
        " inf-2304096 ",
        "Ibrahim",
        "Amina",
        CategoriePatient.ETUDIANT,
        filiere="Informatique",
        niveau="l2",
    )

    assert patient.matricule == "INF-2304096"
    assert patient.nom_complet == "Amina Ibrahim"
    assert patient.rattachement == "Informatique L2"


def test_personnel_valide_est_cree() -> None:
    """Un membre du personnel a une fonction, ni filière ni niveau."""
    patient = Patient(
        "PER-2304011",
        "Garba",
        "Hamani",
        CategoriePatient.PERSONNEL,
        fonction="Vigile",
        filiere="  ",
    )

    assert patient.filiere is None
    assert patient.niveau is None
    assert patient.rattachement == "Vigile"


@pytest.mark.parametrize(
    "matricule", ["UIN-INFO-123-0426", "INF2304096", "INF-230409", "IN-2304096"]
)
def test_matricule_mal_forme_refuse(matricule: str) -> None:
    """Le matricule a la forme trois lettres, un tiret, sept chiffres."""
    with pytest.raises(DonneeInvalide, match="Matricule invalide"):
        Patient(
            matricule,
            "Ibrahim",
            "Amina",
            CategoriePatient.ETUDIANT,
            filiere="Informatique",
            niveau="L2",
        )


def test_prefixe_autre_que_la_filiere_refuse() -> None:
    """Un étudiant en Droit ne peut pas avoir un matricule INF-."""
    with pytest.raises(DonneeInvalide, match="doit commencer par DRO-"):
        Patient(
            "INF-2304096",
            "Ibrahim",
            "Amina",
            CategoriePatient.ETUDIANT,
            filiere="Droit",
            niveau="L2",
        )


def test_personnel_sans_prefixe_per_refuse() -> None:
    """Le matricule d'un membre du personnel commence par PER-."""
    with pytest.raises(DonneeInvalide, match="doit commencer par PER-"):
        Patient("INF-2304011", "Garba", "Hamani", CategoriePatient.PERSONNEL, fonction="Vigile")


@pytest.mark.parametrize(
    ("matricule", "categorie", "filiere", "niveau", "fonction", "message"),
    [
        (
            "INF-2304096",
            CategoriePatient.ETUDIANT,
            "Informatique",
            None,
            None,
            "obligatoires pour un étudiant",
        ),
        (
            "INF-2304096",
            CategoriePatient.ETUDIANT,
            "Informatique",
            "L2",
            "Vigile",
            "n'a pas de fonction",
        ),
        (
            "PER-2304011",
            CategoriePatient.PERSONNEL,
            "Informatique",
            None,
            "Vigile",
            "ni filière ni niveau",
        ),
    ],
)
def test_champs_incoherents_refuses(
    matricule: str,
    categorie: CategoriePatient,
    filiere: str | None,
    niveau: str | None,
    fonction: str | None,
    message: str,
) -> None:
    """Étudiant sans niveau, étudiant avec fonction, personnel avec filière : refusés."""
    with pytest.raises(DonneeInvalide, match=message):
        Patient(
            matricule,
            "Ibrahim",
            "Amina",
            categorie,
            filiere=filiere,
            niveau=niveau,
            fonction=fonction,
        )


def test_nom_vide_refuse() -> None:
    """Un nom fait d'espaces est refusé."""
    with pytest.raises(DonneeInvalide, match="Le nom est obligatoire"):
        Patient(
            "INF-2304096",
            "   ",
            "Amina",
            CategoriePatient.ETUDIANT,
            filiere="Informatique",
            niveau="L2",
        )


@pytest.mark.parametrize(
    "patient",
    [
        Patient(
            "INF-2304096",
            "Ibrahim",
            "Amina",
            CategoriePatient.ETUDIANT,
            filiere="Informatique",
            niveau="L2",
            telephone="90 12 34 56",
            informations="Allergie à la pénicilline",
        ),
        Patient(
            "PER-2304011",
            "Garba",
            "Hamani",
            CategoriePatient.PERSONNEL,
            fonction="Vigile",
            contact_urgence="Fati Garba, 96 11 22 33",
        ),
    ],
    ids=["etudiant", "personnel"],
)
def test_patient_relu_a_l_identique(depot: DepotSqlite, patient: Patient) -> None:
    """Un patient enregistré puis relu a les mêmes valeurs, None compris."""
    depot.ajouter_patient(patient)
    assert patient.id is not None

    relu = depot.trouver_patient(patient.id)

    assert relu is not None
    assert vars(relu) == vars(patient)


@pytest.mark.usefixtures("patient_amina", "patient_personnel")
def test_recherche_par_nom_partiel(depot: DepotSqlite) -> None:
    """« ami » et « 2304096 » trouvent Amina ; un texte vide trouve tout le monde."""
    assert [p.prenom for p in depot.rechercher_patients("ami", 20, 0)] == ["Amina"]
    assert [p.prenom for p in depot.rechercher_patients("2304096", 20, 0)] == ["Amina"]
    assert depot.compter_patients("ami") == 1
    assert depot.compter_patients("") == 2


def test_modifier_patient_inexistant(depot: DepotSqlite, patient_amina: Patient) -> None:
    """Modifier un patient dont l'id n'existe pas lève PatientInconnu."""
    patient_amina.id = 999

    with pytest.raises(PatientInconnu):
        depot.modifier_patient(patient_amina)


@pytest.fixture
def service(depot: DepotSqlite, horloge: HorlogeFixe) -> PatientService:
    """Service des patients sur la base temporaire."""
    return PatientService(depot, horloge)


@pytest.mark.usefixtures("patient_amina")
def test_matricule_en_double_refuse(service: PatientService) -> None:
    """Un second patient avec le matricule d'Amina est refusé : un seul patient reste en base."""
    issa = Patient(
        "INF-2304096",
        "Moussa",
        "Issa",
        CategoriePatient.ETUDIANT,
        filiere="Informatique",
        niveau="L1",
    )

    with pytest.raises(DonneeInvalide, match="INF-2304096 est déjà utilisé"):
        service.ajouter(issa)

    assert service.rechercher().total == 1


def test_modification_enregistree(service: PatientService, patient_amina: Patient) -> None:
    """Amina passe de L2 à L3 : la base renvoie L3."""
    assert patient_amina.id is not None

    patient_amina.niveau = "L3"
    service.modifier(patient_amina)

    assert service.consulter(patient_amina.id).niveau == "L3"


@pytest.mark.usefixtures("patient_amina")
def test_matricule_deja_pris_a_la_modification(service: PatientService) -> None:
    """Donner à un patient le matricule d'un autre est refusé, et rien ne change en base."""
    issa = service.ajouter(
        Patient(
            "INF-2304097",
            "Moussa",
            "Issa",
            CategoriePatient.ETUDIANT,
            filiere="Informatique",
            niveau="L1",
        )
    )
    assert issa.id is not None

    issa.matricule = "INF-2304096"
    with pytest.raises(DonneeInvalide, match="déjà utilisé"):
        service.modifier(issa)

    assert service.consulter(issa.id).matricule == "INF-2304097"


def test_consulter_patient_inconnu(service: PatientService) -> None:
    """Consulter un id qui n'existe pas lève PatientInconnu."""
    with pytest.raises(PatientInconnu, match="enregistrez-le d'abord"):
        service.consulter(999)


def test_rechercher_renvoie_une_page(service: PatientService) -> None:
    """25 patients, 20 par page : la page 2 contient les 5 derniers."""
    for i in range(25):
        service.ajouter(
            Patient(
                f"INF-{2304100 + i}",
                f"Patient{i:02d}",
                "Test",
                CategoriePatient.ETUDIANT,
                filiere="Informatique",
                niveau="L1",
            )
        )

    page = service.rechercher(page=2)

    assert len(page.patients) == 5
    assert page.total == 25
    assert page.nb_pages == 2
