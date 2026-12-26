# Conception Infirmerie UIN

Projet intégrateur Python (Bachelor 3, Université Islamique du Niger, Sujet 5 : Santé, l'infirmerie).
Binôme Groupe Élégance : **Dan Mouché Sofiane** (`sofiane1973`, Personne A) et **SITA Aicha** (`aichasita-tech`, Personne B).

## 1. Architecture en couches

Le projet adopte une disposition `src/` gérée avec `uv` et des modules plats :

- `src/infirmerie/main.py` : point d'entrée (`uv run infirmerie`), ouvre SQLite (`INFIRMERIE_DB` ou `data/infirmerie.db`), configure `logs/infirmerie.log`, crée le schéma et lance `InfirmerieApp`.
- `src/infirmerie/erreurs.py` : hiérarchie `ErreurMetier` (`DonneeInvalide`, `Introuvable`, `PatientInconnu`, `QuantiteInvalide`, `StockInsuffisant`, `LotPerime`, `LotNonDelivrable`, `MotifRequis`).
- `src/infirmerie/horloge.py` : horloge injectable (`Horloge`, `HorlogeSysteme`, `HorlogeFixe`) pour tester la péremption à date fixe.
- `src/infirmerie/modeles.py` : entités, objets valeur et validations métier (ni `sqlite3`, ni `textual`, ni `print`/`input`).
- `src/infirmerie/stockage.py` : `DepotAbstrait` et `DepotSqlite` (`PRAGMA foreign_keys = ON`, requêtes paramétrées `?`, transactions `BEGIN IMMEDIATE` / `COMMIT` / `ROLLBACK` avec `isolation_level=None`).
- `src/infirmerie/services.py` : règles métier, `Registre` (`PatientService`, `ConsultationService`, `AlerteService`, `CatalogueService`, `allouer_fefo`, `DelivranceService`).
- `src/infirmerie/import_export.py` : import CSV tolérant (`;`, `utf-8-sig`) et export CSV/JSON (`stock`, `delivrances`, `alertes`), en-têtes CSV conservés sur base vide.
- `src/infirmerie/statistiques.py` : calculs `pandas` et graphiques `matplotlib` (backend `Agg`, export PNG).
- `src/infirmerie/alertes_auto.py` : tâche automatique `uv run infirmerie-alertes` (`argparse`, `logging` dans `logs/alertes.log`, codes 0, 1 et 2).
- `src/infirmerie/affichage.py` et `src/infirmerie/ui/` : interface Textual isolée des règles métier (`EcranDemarrage`, `EcranAccueil`, `EcranPatients`, `EcranConsultations`, `EcranDelivrances`, `EcranIssueMedicament`, `EcranMedicaments`, `EcranImportExport`, `EcranAlertes`, `EcranStatistiques`, `FenetreConfirmation`).

Règle de dépendance : `ui/` et `alertes_auto.py` passent par les services ; les services dépendent de `DepotAbstrait` et `modeles.py` ; seuls `main.py`, `alertes_auto.py` et `scripts/charger_donnees.py` instancient `DepotSqlite`.

## 2. Schéma SQLite (9 tables)

```mermaid
erDiagram
    patient ||--o{ consultation : patient_id
    consultation ||--o| premiers_soins : consultation_id
    consultation ||--o| orientation : consultation_id
    consultation ||--o{ delivrance : consultation_id
    delivrance ||--o{ ligne_delivrance : delivrance_id
    medicament ||--o{ lot : medicament_id
    medicament ||--o{ ligne_delivrance : medicament_id
    lot ||--o{ ligne_delivrance : lot_id
    lot ||--o{ mouvement_stock : lot_id
```

Index : `idx_consultation_patient`, `idx_lot_fefo`. Version : `PRAGMA user_version = 1`.
Entités : `Patient`, `Consultation`, `PremiersSoins`, `Orientation`, `Medicament`, `Dosage`, `Conditionnement`, `Lot`, `MouvementStock`, `Delivrance`, `LigneDelivrance`, `Alerte`.


### Diagramme de classes

```mermaid
classDiagram
    class Patient
    class Consultation
    class Medicament
    class Lot
    class Delivrance
    class LigneDelivrance
    class Registre
    class PatientService
    class ConsultationService
    class AlerteService
    class CatalogueService
    class DelivranceService
    class DepotAbstrait
    class DepotSqlite
    Patient "1" --> "*" Consultation
    Consultation "1" --> "*" Delivrance
    Delivrance "1" --> "*" LigneDelivrance
    Medicament "1" --> "*" Lot
    Medicament "1" --> "*" LigneDelivrance
    Lot "1" --> "*" LigneDelivrance
    Registre --> PatientService
    Registre --> ConsultationService
    Registre --> AlerteService
    Registre --> CatalogueService
    Registre --> DelivranceService
    PatientService --> DepotAbstrait
    ConsultationService --> DepotAbstrait
    AlerteService --> DepotAbstrait
    CatalogueService --> DepotAbstrait
    DelivranceService --> DepotAbstrait
    DepotSqlite --|> DepotAbstrait
```

## 3. Règles clés

- **Patients** : matricule unique `^[A-Z]{3}-\d{7}$`, préfixe filière ou `PER-`.
- **Consultations** : patient existant (RG01), 3 issues exclusives, établissement obligatoire pour orientation (RG18).
- **Stock / péremption** : entiers en unité de référence ; `MM/AAAA` donne le dernier jour du mois ; périmé si `date_peremption < aujourd_hui` (RG04).
- **FEFO / atomicité** : tri `(date_peremption, date_reception, id)`, refus si stock insuffisant (RG03), lots périmés/indisponibles/vides exclus (RG04, RG06), transaction `BEGIN IMMEDIATE`.
- **Alertes** : `PERIME`, `STOCK`, `DELAI` (30 jours par défaut).

## 4. Choix techniques et écarts

- **Choix de Textual** : bibliothèque hors liste de base, retenue pour offrir une interface terminal claire et isolée des règles métier dans `src/infirmerie/ui/`, avec l'accord de l'enseignant.
- Pile : Python `>=3.14`, `uv`, `textual>=8.2.8`, `pandas>=3.1.2`, `matplotlib>=3.11.2`, `ruff` (Google, ligne 100), `mypy --strict`, `pytest`.
- Modules plats conformes au plan de développement ; `pandas-stubs` et `pytest-cov` absents de `pyproject.toml` ; bonus (authentification, inventaire, corrections, quarantaine/retrait, signalements) hors périmètre livré.
