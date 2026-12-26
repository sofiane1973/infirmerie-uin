# Infirmerie UIN

## Présentation

L'infirmerie de l'Université Islamique du Niger reçoit chaque jour des étudiants et des membres du
personnel, et doit garder la trace de chaque consultation et de chaque médicament remis. Cette
application en mode texte tient les dossiers des patients, enregistre les consultations et délivre
les médicaments en prenant d'abord les lots qui périment le plus tôt (FEFO). Elle signale aussi
les lots périmés, les stocks bas et les péremptions proches, à l'écran comme dans une tâche
automatique lancée chaque matin.

## Prérequis

- [uv](https://docs.astral.sh/uv/getting-started/installation/), qui gère Python et les
  dépendances.
- Python 3.14 : s'il n'est pas déjà installé, `uv sync` le télécharge.
- Un terminal d'au moins 80 colonnes sur 24 lignes.

## Installation

```shell
git clone https://github.com/sofiane1973/infirmerie-uin.git
cd infirmerie-uin
uv sync
```

## Données de démonstration

```shell
uv run python scripts/charger_donnees.py
```

Le script crée la base `data/infirmerie.db` et y importe les fichiers fictifs de `data/` :
32 patients, 10 médicaments et 21 lots. Le bilan de chaque import s'affiche. Si la base existe
déjà, le script s'arrête : supprimez `data/infirmerie.db` pour repartir de zéro.

Les dates de péremption des lots sont calculées à partir du jour où les fichiers ont été générés.
Pour garder des alertes visibles le jour de la démonstration, régénérez les fichiers puis rechargez
la base :

```shell
uv run python scripts/generer_donnees.py
uv run python scripts/charger_donnees.py
```

Le fichier `data/patients_avec_erreurs.csv` sert à montrer un import tolérant : depuis l'écran
Import / export, ses trois lignes fautives sont rejetées avec leur numéro et leur cause, les
autres sont importées.

## Lancement

```shell
uv run infirmerie
```

Saisissez votre nom d'agent, puis naviguez avec le menu de gauche (flèches et Entrée).

| Touche | Action |
|---|---|
| F1 | Aide |
| Échap | Retour à l'écran précédent |
| Ctrl+Q | Quitter |
| N | Nouveau patient, nouvelle consultation ou nouveau médicament, selon l'écran |
| Entrée | Ouvrir la ligne choisie (dossier du patient) |
| E | Modifier le patient ou le médicament affiché |
| C | Nouvelle consultation depuis le dossier du patient |
| L | Réception d'un lot (écran Médicaments) |
| Page précédente, Page suivante | Pages de la liste des patients |
| R, M | Actualiser les alertes, marquer les lots périmés (écran Alertes) |

Par défaut, l'application utilise `data/infirmerie.db`. La variable d'environnement
`INFIRMERIE_DB` permet d'ouvrir une autre base :

```shell
# Windows (PowerShell)
$env:INFIRMERIE_DB = "C:\chemin\autre.db"
uv run infirmerie

# Linux ou macOS
INFIRMERIE_DB=/chemin/autre.db uv run infirmerie
```

Le journal de l'application est écrit dans `logs/infirmerie.log`, jamais à l'écran.

## Tâche automatique des alertes

```shell
uv run infirmerie-alertes --db data/infirmerie.db
```

La commande passe les lots périmés à l'état EXPIRED, puis écrit la liste des alertes (lots
périmés, stocks sous le seuil, péremptions proches) dans un fichier, sans ouvrir l'application.

| Option | Rôle | Par défaut |
|---|---|---|
| `--db CHEMIN` | Base SQLite à vérifier ; elle doit exister | obligatoire |
| `--jours N` | Fenêtre des péremptions proches, en jours | 30 |
| `--format csv\|json` | Format du fichier écrit | json |
| `--sortie CHEMIN` | Fichier à écrire | `exports/alertes_<AAAA-MM-JJ>.<format>` |
| `--verbeux` | Affiche aussi les messages de détail | désactivé |

Codes de retour : 0 si la vérification réussit, 1 en cas d'erreur (base introuvable, fichier qui
n'est pas une base SQLite, écriture impossible), 2 si les arguments sont invalides. Le journal est
écrit dans `logs/alertes.log` et affiché dans le terminal.

Pour lancer la vérification tous les jours à 7 h :

```shell
# Windows (PowerShell) : remplacez C:\infirmerie-uin par le dossier du projet
schtasks /create /tn InfirmerieAlertes /sc daily /st 07:00 `
  /tr "uv run --directory C:\infirmerie-uin infirmerie-alertes --db data\infirmerie.db"

# Linux ou macOS (crontab -e) : remplacez /chemin/infirmerie-uin par le dossier du projet
0 7 * * * cd /chemin/infirmerie-uin && uv run infirmerie-alertes --db data/infirmerie.db
```

## Tests et contrôles

```shell
uv run ruff check
uv run ruff format --check
uv run mypy src
uv run pytest
```

Mesure de la couverture des tests, avec les lignes non testées de chaque module :

```shell
uv run pytest --cov=infirmerie --cov-report=term-missing
```

## Structure du projet

```text
src/infirmerie/
├── main.py              point d'entrée : ouvre la base et lance l'interface (uv run infirmerie)
├── erreurs.py           erreurs métier (ErreurMetier et ses sous-classes)
├── horloge.py           horloge injectable : date du jour réelle ou fixe dans les tests
├── modeles.py           entités et règles de validation (patient, consultation, médicament, lot…)
├── stockage.py          dépôt SQLite : schéma, requêtes paramétrées, transactions
├── services.py          règles de gestion : patients, consultations, catalogue, FEFO, alertes
├── import_export.py     import CSV tolérant aux erreurs, export CSV et JSON
├── statistiques.py      tableaux pandas et graphiques matplotlib (PNG)
├── alertes_auto.py      tâche automatique (uv run infirmerie-alertes)
├── affichage.py         application Textual : démarrage, accueil, menu
└── ui/
    ├── base.py                  écran de base : bandeau, menu, contenu, zone d'erreur
    ├── contexte.py              services et nom de l'agent partagés par les écrans
    ├── formatage.py             mise en forme des dates, des issues et des quantités
    ├── confirmation.py          fenêtre de confirmation
    ├── ecrans_patients.py       liste des patients, formulaire, dossier
    ├── ecrans_consultations.py  consultations du jour, nouvelle consultation
    ├── ecran_delivrance.py      délivrance avec aperçu FEFO, historique des délivrances
    ├── ecrans_stock.py          médicaments, lots, réception d'un lot
    ├── ecrans_import_export.py  import CSV, export CSV ou JSON
    ├── ecrans_alertes.py        alertes
    ├── ecrans_statistiques.py   statistiques et graphiques
    └── styles.tcss              styles de l'interface
```

Les autres dossiers : `tests/` (tests pytest), `scripts/` (génération et chargement des données
de démonstration), `data/` (fichiers CSV fictifs), `docs/` (scénario de démonstration). La
conception (diagramme de classes, schéma de la base, choix techniques) est décrite dans
[CONCEPTION.md](CONCEPTION.md), et le déroulé de la démonstration dans
[docs/demonstration.md](docs/demonstration.md).

## Auteurs

Projet réalisé en binôme :

- **Dan Mouché Sofiane** (Personne A) : socle du projet (uv, erreurs, horloge), patients,
  consultations, alertes, import CSV et données de démonstration, tâche automatique, socle de
  l'interface, écrans Patients et Consultations, README.
- **SITA Aicha** (Personne B) : stockage SQLite, médicaments et lots, délivrance FEFO, export CSV
  et JSON, statistiques et graphiques, écrans Médicaments, Délivrance, Import / export, Alertes et
  Statistiques, fenêtre de confirmation, CONCEPTION.md.

Chaque fonctionnalité a été développée sur sa propre branche, puis relue par l'autre membre avant
d'être fusionnée.
