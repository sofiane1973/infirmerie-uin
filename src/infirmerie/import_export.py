"""Import et export de fichiers CSV et JSON.

Les fichiers CSV utilisent le point-virgule et l'encodage utf-8-sig (contrat, section 11.2).
Un import ne s'arrête pas sur une ligne fausse : il la note dans son rapport et continue.
"""

import csv
import json
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum
from pathlib import Path
from typing import Final

from infirmerie.erreurs import DonneeInvalide, ErreurMetier, Introuvable
from infirmerie.modeles import (
    CategoriePatient,
    Conditionnement,
    Dosage,
    Medicament,
    Patient,
    StatutPatient,
)
from infirmerie.services import CatalogueService, PatientService, Registre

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


def _entier(texte: str, colonne: str) -> int:
    """Convertit le texte d'une colonne en nombre entier, avec un message français."""
    try:
        return int(texte.strip())
    except ValueError:
        raise DonneeInvalide(f"La colonne {colonne} doit contenir un nombre.") from None


def _decimal(texte: str, colonne: str) -> float:
    """Convertit le texte d'une colonne en nombre décimal (« 2.5 »), avec un message français."""
    try:
        return float(texte.strip())
    except ValueError:
        raise DonneeInvalide(f"La colonne {colonne} doit contenir un nombre.") from None


def _medicament(ligne: dict[str, str]) -> Medicament:
    """Construit un Medicament à partir d'une ligne de medicaments.csv."""
    nom_conditionnement = _texte(ligne, "conditionnement_nom")
    unites = _texte(ligne, "conditionnement_unites")
    conditionnement = None
    if nom_conditionnement is not None and unites is not None:
        conditionnement = Conditionnement(
            nom_conditionnement, _entier(unites, "conditionnement_unites")
        )
    elif nom_conditionnement is not None or unites is not None:
        raise DonneeInvalide("Le conditionnement exige un nom et un nombre d'unités.")
    return Medicament(
        ligne["nom"],
        ligne["forme"],
        Dosage(
            _decimal(ligne["dosage_valeur"], "dosage_valeur"),
            ligne["dosage_unite"].strip(),
            _texte(ligne, "dosage_par"),
        ),
        ligne["unite_reference"],
        seuil_minimal=_entier(ligne["seuil_minimal"] or "0", "seuil_minimal"),
        conditionnement=conditionnement,
    )


def importer_medicaments(chemin: Path, service: CatalogueService) -> RapportImport:
    """Importe les médicaments d'un fichier CSV dans le catalogue.

    Args:
        chemin: Fichier au format de data/medicaments.csv.
        service: Catalogue qui refuse les doublons.

    Returns:
        Le rapport : lignes lues, médicaments importés et lignes rejetées avec leur cause.

    Raises:
        DonneeInvalide: Si le fichier n'existe pas ou si ses en-têtes sont différents.
    """
    return _importer(
        chemin, EN_TETES_MEDICAMENTS, lambda ligne: service.ajouter_medicament(_medicament(ligne))
    )


_CleMedicament = tuple[str, str, float, str]


def _cle(nom: str, forme: str, valeur: float, unite: str) -> _CleMedicament:
    """Clé qui désigne un médicament dans lots.csv : nom, forme et dosage, sans la casse."""
    return (nom.strip().casefold(), forme.strip().casefold(), valeur, unite.strip())


def importer_lots(chemin: Path, service: CatalogueService, agent: str) -> RapportImport:
    """Reçoit en stock les lots d'un fichier CSV.

    Le médicament de chaque lot est retrouvé par son nom, sa forme et son dosage. La date de
    réception est celle du jour : c'est ``recevoir_lot`` qui la fixe.

    Args:
        chemin: Fichier au format de data/lots.csv.
        service: Catalogue qui reçoit les lots et trace leur mouvement de réception.
        agent: Nom inscrit sur les mouvements de réception.

    Returns:
        Le rapport : lignes lues, lots reçus et lignes rejetées avec leur cause.

    Raises:
        DonneeInvalide: Si le fichier n'existe pas ou si ses en-têtes sont différents.
    """
    index: dict[_CleMedicament, int] = {
        _cle(m.nom, m.forme, m.dosage.valeur, m.dosage.unite): m.id
        for m in service.lister()
        if m.id is not None
    }

    def recevoir(ligne: dict[str, str]) -> None:
        """Reçoit le lot d'une ligne de lots.csv."""
        valeur = _decimal(ligne["dosage_valeur"], "dosage_valeur")
        cle = _cle(ligne["medicament"], ligne["forme"], valeur, ligne["dosage_unite"])
        if cle not in index:
            raise Introuvable(
                f"Médicament inconnu : {ligne['medicament'].strip()} {valeur:g} "
                f"{ligne['dosage_unite'].strip()}."
            )
        service.recevoir_lot(
            index[cle],
            ligne["numero_lot"],
            _entier(ligne["nb_conditionnements"], "nb_conditionnements"),
            ligne["peremption"],
            agent,
        )

    return _importer(chemin, EN_TETES_LOTS, recevoir)


# --- Personne B ---

Ligne = dict[str, str | int | None]


class EtatExport(StrEnum):
    """État que l'on peut exporter."""

    STOCK = "stock"
    DELIVRANCES = "delivrances"
    ALERTES = "alertes"


class FormatExport(StrEnum):
    """Format d'un fichier exporté."""

    CSV = "csv"
    JSON = "json"


EN_TETES_EXPORT_STOCK: Final = (
    "medicament",
    "dosage",
    "numero_lot",
    "date_reception",
    "date_peremption",
    "quantite_restante",
    "unite",
    "etat",
)
EN_TETES_EXPORT_DELIVRANCES: Final = (
    "date_heure",
    "matricule",
    "medicament",
    "dosage",
    "numero_lot",
    "quantite",
    "unite",
)
EN_TETES_EXPORT_ALERTES: Final = (
    "niveau",
    "medicament",
    "numero_lot",
    "date_peremption",
    "quantite",
    "message",
)


def ecrire_lignes(
    lignes: list[Ligne],
    chemin: Path,
    format_fichier: FormatExport,
    en_tetes: Sequence[str] | None = None,
) -> Path:
    """Écrit des lignes dans un fichier CSV ou JSON.

    Args:
        lignes: Une ligne par dictionnaire ; toutes les lignes ont les mêmes clés.
        chemin: Fichier à écrire ; son dossier est créé au besoin.
        format_fichier: CSV (séparateur « ; ») ou JSON.
        en_tetes: En-têtes CSV à écrire même si ``lignes`` est vide.

    Returns:
        Le chemin du fichier écrit.
    """
    chemin.parent.mkdir(parents=True, exist_ok=True)
    if format_fichier == FormatExport.JSON:
        texte = json.dumps(lignes, ensure_ascii=False, indent=2)
        chemin.write_text(texte, encoding="utf-8")
        return chemin
    with chemin.open("w", encoding="utf-8-sig", newline="") as fichier:
        champs = list(en_tetes) if en_tetes is not None else (list(lignes[0]) if lignes else [])
        if champs:
            ecrivain = csv.DictWriter(fichier, fieldnames=champs, delimiter=";")
            ecrivain.writeheader()
            ecrivain.writerows(lignes)
    return chemin


def exporter(
    etat: EtatExport,
    format_fichier: FormatExport,
    dossier: Path,
    registre: Registre,
    debut: date | None = None,
    fin: date | None = None,
) -> Path:
    """Exporte un état dans le fichier <etat>_<AAAA-MM-JJ>.<format>.

    Args:
        etat: Stock par lot, historique des délivrances ou alertes.
        format_fichier: CSV ou JSON.
        dossier: Dossier de destination, créé au besoin.
        registre: Services de l'application.
        debut: Début des délivrances exportées ; None : depuis toujours.
        fin: Fin des délivrances exportées ; None : aujourd'hui.

    Returns:
        Le chemin du fichier écrit.

    Raises:
        DonneeInvalide: Si le début est après la fin.
    """
    aujourd_hui = registre.horloge.aujourd_hui()
    if etat == EtatExport.STOCK:
        lignes = _lignes_stock(registre)
        en_tetes: Sequence[str] = EN_TETES_EXPORT_STOCK
    elif etat == EtatExport.DELIVRANCES:
        lignes = _lignes_delivrances(
            registre,
            date.min if debut is None else debut,
            aujourd_hui if fin is None else fin,
        )
        en_tetes = EN_TETES_EXPORT_DELIVRANCES
    else:
        lignes = _lignes_alertes(registre)
        en_tetes = EN_TETES_EXPORT_ALERTES
    chemin = dossier / f"{etat.value}_{aujourd_hui.isoformat()}.{format_fichier.value}"
    return ecrire_lignes(lignes, chemin, format_fichier, en_tetes=en_tetes)


def _lignes_stock(registre: Registre) -> list[Ligne]:
    lignes: list[Ligne] = []
    for medicament in registre.catalogue.lister():
        if medicament.id is None:
            continue
        for lot in registre.catalogue.lots(medicament.id):
            lignes.append(
                {
                    "medicament": medicament.nom,
                    "dosage": medicament.dosage.libelle,
                    "numero_lot": lot.numero_lot,
                    "date_reception": lot.date_reception.isoformat(),
                    "date_peremption": lot.date_peremption.isoformat(),
                    "quantite_restante": lot.quantite_restante,
                    "unite": medicament.unite_reference,
                    "etat": lot.etat.value,
                }
            )
    return lignes


def _lignes_delivrances(registre: Registre, debut: date, fin: date) -> list[Ligne]:
    return [
        {
            "date_heure": ligne.date_heure.isoformat(timespec="seconds"),
            "matricule": ligne.matricule,
            "medicament": ligne.libelle_medicament,
            "dosage": ligne.dosage,
            "numero_lot": ligne.numero_lot,
            "quantite": ligne.quantite,
            "unite": ligne.unite,
        }
        for ligne in registre.delivrances.lignes_entre(debut, fin)
    ]


def _lignes_alertes(registre: Registre) -> list[Ligne]:
    return [
        {
            "niveau": alerte.niveau.value,
            "medicament": alerte.medicament,
            "numero_lot": alerte.numero_lot,
            "date_peremption": (
                None if alerte.date_peremption is None else alerte.date_peremption.isoformat()
            ),
            "quantite": alerte.quantite,
            "message": alerte.message,
        }
        for alerte in registre.alertes.toutes()
    ]
