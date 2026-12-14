"""Tests des patients : code de filière, matricule et modèle Patient."""

import pytest

from infirmerie.erreurs import DonneeInvalide
from infirmerie.modeles import CategoriePatient, Patient, code_filiere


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
