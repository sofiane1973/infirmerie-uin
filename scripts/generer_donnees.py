"""Génère les fichiers CSV de démonstration dans data/.

Toutes les données sont fictives : noms inventés, téléphones de la forme +227 90 00 00 01.
``random.seed(42)`` redonne toujours les mêmes patients. Les péremptions sont calculées à partir
de la date du jour : relancé la veille de la soutenance, le script garde des alertes visibles.

Usage : uv run python scripts/generer_donnees.py
"""

import csv
import random
from collections.abc import Iterable, Sequence
from pathlib import Path

from infirmerie.horloge import HorlogeSysteme
from infirmerie.import_export import EN_TETES_LOTS, EN_TETES_MEDICAMENTS, EN_TETES_PATIENTS
from infirmerie.modeles import NIVEAUX, code_filiere

DOSSIER = Path(__file__).resolve().parent.parent / "data"
FILIERES = (
    "Informatique",
    "Gestion",
    "Droit",
    "Économie",
    "Sciences islamiques",
    "Lettres arabes",
)
PRENOMS = (
    "Abdoulaye", "Aïchatou", "Boubacar", "Fati", "Habsatou", "Ibrahim", "Kadidja", "Mahamane",
    "Mariama", "Moussa", "Nafissa", "Ousmane", "Rakia", "Salamatou", "Souleymane", "Yacouba",
    "Zalika", "Hamidou", "Balkissa", "Issa",
)  # fmt: skip
NOMS = (
    "Abdou", "Adamou", "Alio", "Amadou", "Boukari", "Djibo", "Hamadou", "Harouna", "Idrissa",
    "Kané", "Laouali", "Mamane", "Oumarou", "Sani", "Seydou", "Tahirou", "Yahaya", "Zakari",
)  # fmt: skip
PERSONNEL = (
    ("PER-2304011", "Garba", "Hamani", "Vigile"),
    ("PER-2210457", "Saidou", "Boubacar", "Vigile"),
    ("PER-2109032", "Hassane", "Ramatou", "Enseignante"),
    ("PER-2301278", "Mounkaila", "Idrissa", "Enseignant"),
    ("PER-2402116", "Adamou", "Zeinabou", "Secrétaire"),
    ("PER-2205390", "Abdou", "Seyni", "Agent d'entretien"),
)
INFORMATIONS = ("", "", "", "Allergie à la pénicilline", "Asthme", "Drépanocytose")
# Matricules réservés aux exemples du contrat et au fichier d'erreurs : jamais tirés au sort.
RESERVES = {"2304096", "2405023", "2304099", "2203345", "2304150"}

MEDICAMENTS = (
    ("Paracétamol", "comprimé", "500", "mg", "", "comprimé", "plaquette", "10", "20"),
    ("Paracétamol", "sirop", "120", "mg", "5 ml", "flacon", "", "", "5"),
    ("Ibuprofène", "comprimé", "400", "mg", "", "comprimé", "plaquette", "10", "20"),
    ("Amoxicilline", "gélule", "500", "mg", "", "gélule", "boîte", "12", "24"),
    ("Métronidazole", "comprimé", "250", "mg", "", "comprimé", "plaquette", "10", "20"),
    ("Sels de réhydratation orale", "sachet", "20.5", "g", "", "sachet", "", "", "30"),
    ("Artéméther-luméfantrine", "comprimé", "20", "mg", "", "comprimé", "plaquette", "6", "12"),
    ("Chlorhexidine", "solution", "0.5", "%", "", "flacon", "", "", "5"),
    ("Loratadine", "comprimé", "10", "mg", "", "comprimé", "plaquette", "10", "10"),
    ("Oméprazole", "gélule", "20", "mg", "", "gélule", "boîte", "14", "14"),
)
# (indice du médicament, numéro de lot, conditionnements reçus, péremption en mois à partir
# du mois courant). 0 : périme à la fin de ce mois-ci ; -1 : déjà périmé.
LOTS = (
    (0, "PARA-24X", 1, -2),
    (0, "PARA-25A", 8, 4),
    (0, "PARA-25B", 4, 9),
    (0, "PARA-25C", 3, 0),
    (1, "SIRP-2501", 12, 8),
    (2, "IBU-2400", 2, -1),
    (2, "IBU-2501", 1, 6),
    (3, "AMOX-2501", 2, 0),
    (3, "AMOX-2502", 3, 12),
    (4, "METRO-2401", 5, -1),
    (4, "METRO-2502", 1, 10),
    (5, "SRO-2501", 50, 5),
    (5, "SRO-2502", 20, 0),
    (6, "ARTE-2501", 10, 7),
    (6, "ARTE-2502", 4, 2),
    (7, "CHX-2501", 8, 14),
    (7, "CHX-2502", 4, 3),
    (8, "LORA-2501", 3, 11),
    (8, "LORA-2502", 2, 20),
    (9, "OME-2501", 4, 9),
    (9, "OME-2502", 2, 15),
)
PATIENTS_AVEC_ERREURS = (
    ("LET-2405023", "Abdoulaye", "Hadiza", "ETUDIANT", "Lettres arabes", "L1", "", "ACTIF"),
    ("UIN-INFO-123-0426", "Sani", "Moussa", "ETUDIANT", "Informatique", "L1", "", "ACTIF"),
    ("INF-2203345", "Ali", "Mariama", "ETUDIANT", "Droit", "L3", "", "ACTIF"),
    ("PER-2304099", "Oumarou", "Moussa", "PERSONNEL", "", "", "Secrétaire", "ACTIF"),
    ("PER-2304150", "Harouna", "Ibrahim", "PERSONNEL", "", "", "", "ACTIF"),
)


def ecrire(nom: str, en_tetes: Sequence[str], lignes: Iterable[Sequence[str]]) -> None:
    """Écrit un fichier CSV de data/ : point-virgule et utf-8-sig (contrat, section 11.2)."""
    with (DOSSIER / nom).open("w", encoding="utf-8-sig", newline="") as fichier:
        ecrivain = csv.writer(fichier, delimiter=";")
        ecrivain.writerow(en_tetes)
        ecrivain.writerows(lignes)


def numero_unique(deja_pris: set[str]) -> str:
    """Tire un numéro de matricule de 7 chiffres qui n'a pas encore servi."""
    while True:
        numero = f"{random.choice(('22', '23', '24', '25'))}{random.randint(0, 99999):05d}"
        if numero not in deja_pris:
            deja_pris.add(numero)
            return numero


def patients() -> list[list[str]]:
    """Renvoie 32 patients : 26 étudiants, dont Amina Ibrahim, et 6 membres du personnel."""
    pris = set(RESERVES) | {matricule[4:] for matricule, *_ in PERSONNEL}
    lignes = [["INF-2304096", "Ibrahim", "Amina", "ETUDIANT", "Informatique", "L2", "", "ACTIF"]]
    for i in range(1, 26):
        filiere = FILIERES[i % len(FILIERES)]
        matricule = f"{code_filiere(filiere)}-{numero_unique(pris)}"
        nom, prenom = random.choice(NOMS), random.choice(PRENOMS)
        lignes.append([matricule, nom, prenom, "ETUDIANT", filiere, NIVEAUX[i % 5], "", "ACTIF"])
    for matricule, nom, prenom, fonction in PERSONNEL:
        lignes.append([matricule, nom, prenom, "PERSONNEL", "", "", fonction, "ACTIF"])
    for numero, ligne in enumerate(lignes, start=1):
        telephone = f"+227 90 00 00 {numero:02d}"
        urgence = f"+227 96 00 00 {numero:02d}" if numero % 3 == 0 else ""
        ligne += [telephone, urgence, random.choice(INFORMATIONS)]
    return lignes


def mois_de_peremption(decalage: int) -> str:
    """Renvoie la péremption « MM/AAAA » située ``decalage`` mois après le mois courant."""
    aujourd_hui = HorlogeSysteme().aujourd_hui()
    rang = aujourd_hui.year * 12 + aujourd_hui.month - 1 + decalage
    return f"{rang % 12 + 1:02d}/{rang // 12}"


def lots() -> list[list[str]]:
    """Renvoie les lots, chacun désigné par le nom, la forme et le dosage de son médicament."""
    lignes = []
    for indice, numero_lot, conditionnements, decalage in LOTS:
        nom, forme, valeur, unite = MEDICAMENTS[indice][:4]
        peremption = mois_de_peremption(decalage)
        lignes.append([nom, forme, valeur, unite, numero_lot, str(conditionnements), peremption])
    return lignes


def main() -> None:
    """Écrit les quatre fichiers de démonstration."""
    random.seed(42)
    DOSSIER.mkdir(exist_ok=True)
    ecrire("patients.csv", EN_TETES_PATIENTS, patients())
    ecrire("medicaments.csv", EN_TETES_MEDICAMENTS, MEDICAMENTS)
    ecrire("lots.csv", EN_TETES_LOTS, lots())
    ecrire(
        "patients_avec_erreurs.csv",
        EN_TETES_PATIENTS,
        [[*ligne, "", "", ""] for ligne in PATIENTS_AVEC_ERREURS],
    )


if __name__ == "__main__":
    main()
