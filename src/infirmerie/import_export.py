"""Import et export de fichiers CSV et JSON.

Les fichiers CSV utilisent le point-virgule et l'encodage utf-8-sig (contrat, section 11.2).
Un import ne s'arrête pas sur une ligne fausse : il la note dans son rapport et continue.
"""

import csv
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Final

from infirmerie.erreurs import DonneeInvalide, ErreurMetier
from infirmerie.modeles import CategoriePatient, Patient, StatutPatient
from infirmerie.services import PatientService

# --- Personne A ---
EN_TETES_PATIENTS: Final = (
    "matricule",
    "nom",
    "prenom",
    "categorie",
    "filiere",
    "niveau",
    "fonction",
    "statut",
    "telephone",
    "contact_urgence",
    "informations",
)
EN_TETES_MEDICAMENTS: Final = (
    "nom",
    "forme",
    "dosage_valeur",
    "dosage_unite",
    "dosage_par",
    "unite_reference",
    "conditionnement_nom",
    "conditionnement_unites",
    "seuil_minimal",
)
EN_TETES_LOTS: Final = (
    "medicament",
    "forme",
    "dosage_valeur",
    "dosage_unite",
    "numero_lot",
    "nb_conditionnements",
    "peremption",
)


@dataclass(frozen=True)
class Rejet:
    """Ligne refusée pendant un import, avec la raison du refus.

    Attributes:
        ligne: Numéro de la ligne dans le fichier ; l'en-tête est la ligne 1.
        cause: Message en français, prêt à être affiché.
    """

    ligne: int
    cause: str


@dataclass
class RapportImport:
    """Bilan d'un import : lignes lues, lignes importées et lignes rejetées."""

    fichier: str
    lues: int = 0
    importees: int = 0
    rejets: list[Rejet] = field(default_factory=list)


def _lire(chemin: Path, en_tetes: tuple[str, ...]) -> Iterator[tuple[int, dict[str, str]]]:
    """Lit un fichier CSV ligne par ligne, après avoir vérifié ses en-têtes.

    Args:
        chemin: Fichier à lire.
        en_tetes: En-têtes attendus, dans l'ordre.

    Yields:
        Le numéro de chaque ligne dans le fichier, et ses valeurs rangées par en-tête.

    Raises:
        DonneeInvalide: Si le fichier n'existe pas ou si ses en-têtes sont différents.
    """
    if not chemin.is_file():
        raise DonneeInvalide(f"Fichier introuvable : {chemin.name}.")
    with chemin.open(encoding="utf-8-sig", newline="") as fichier:
        lecteur = csv.DictReader(fichier, delimiter=";", restval="")
        if tuple(lecteur.fieldnames or ()) != en_tetes:
            raise DonneeInvalide(
                f"En-têtes inattendus dans {chemin.name} : la première ligne doit être "
                f"{';'.join(en_tetes)}."
            )
        for ligne in lecteur:
            yield lecteur.line_num, ligne


def _importer(
    chemin: Path, en_tetes: tuple[str, ...], traiter: Callable[[dict[str, str]], object]
) -> RapportImport:
    """Applique ``traiter`` à chaque ligne du fichier et note les lignes refusées.

    Chaque ligne est traitée seule : une ligne fausse n'empêche pas d'importer les autres.
    """
    rapport = RapportImport(chemin.name)
    for numero, ligne in _lire(chemin, en_tetes):
        rapport.lues += 1
        try:
            if None in ligne:  # csv range les valeurs en trop sous la clé None
                raise DonneeInvalide("La ligne contient trop de colonnes.")
            traiter(ligne)
        except (ErreurMetier, ValueError, KeyError) as erreur:
            rapport.rejets.append(Rejet(numero, str(erreur)))
        else:
            rapport.importees += 1
    return rapport


def _texte(ligne: dict[str, str], cle: str) -> str | None:
    """Renvoie la valeur d'une colonne sans espaces autour ; une valeur vide devient None."""
    return ligne[cle].strip() or None


def _categorie(texte: str) -> CategoriePatient:
    """Convertit « ETUDIANT » ou « PERSONNEL » en CategoriePatient, avec un message français."""
    valeur = texte.strip().upper()
    if not valeur:
        raise DonneeInvalide("La catégorie est obligatoire : ETUDIANT ou PERSONNEL.")
    try:
        return CategoriePatient(valeur)
    except ValueError:
        raise DonneeInvalide(
            f"Catégorie inconnue : {texte}. Valeurs admises : ETUDIANT, PERSONNEL."
        ) from None


def _statut(texte: str) -> StatutPatient:
    """Convertit « ACTIF » ou « INACTIF » en StatutPatient ; une valeur vide donne ACTIF."""
    valeur = texte.strip().upper()
    if not valeur:
        return StatutPatient.ACTIF
    try:
        return StatutPatient(valeur)
    except ValueError:
        raise DonneeInvalide(
            f"Statut inconnu : {texte}. Valeurs admises : ACTIF, INACTIF."
        ) from None


def _patient(ligne: dict[str, str]) -> Patient:
    """Construit un Patient à partir d'une ligne de patients.csv."""
    return Patient(
        ligne["matricule"],
        ligne["nom"],
        ligne["prenom"],
        _categorie(ligne["categorie"]),
        filiere=_texte(ligne, "filiere"),
        niveau=_texte(ligne, "niveau"),
        fonction=_texte(ligne, "fonction"),
        statut=_statut(ligne["statut"]),
        telephone=_texte(ligne, "telephone"),
        contact_urgence=_texte(ligne, "contact_urgence"),
        informations=_texte(ligne, "informations"),
    )


def importer_patients(chemin: Path, service: PatientService) -> RapportImport:
    """Importe les patients d'un fichier CSV ; chaque patient a sa propre transaction.

    Args:
        chemin: Fichier au format de data/patients.csv.
        service: Service qui vérifie et enregistre chaque patient.

    Returns:
        Le rapport : lignes lues, patients importés et lignes rejetées avec leur cause.

    Raises:
        DonneeInvalide: Si le fichier n'existe pas ou si ses en-têtes sont différents.
    """
    return _importer(chemin, EN_TETES_PATIENTS, lambda ligne: service.ajouter(_patient(ligne)))


# --- Personne B ---
