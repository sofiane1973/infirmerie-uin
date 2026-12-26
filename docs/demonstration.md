# Scénario de démonstration

Ce scénario montre les fonctions principales de l'application dans l'ordre d'une journée à
l'infirmerie. Les commandes sont à lancer depuis le dossier du projet, dans un terminal d'au moins
80 colonnes sur 24 lignes.

## 1. Préparer les données

```shell
uv run python scripts/generer_donnees.py
uv run python scripts/charger_donnees.py
```

Si la base existe déjà, le second script s'arrête : supprimer `data/infirmerie.db`, puis le
relancer. Le bilan s'affiche : 32 patients, 10 médicaments et 21 lots importés, aucune ligne
rejetée.

## 2. Démarrer l'application

```shell
uv run infirmerie
```

- Valider sans nom : le message « Saisissez votre nom pour commencer. » s'affiche.
- Saisir un nom d'agent, puis valider.
- L'accueil résume la journée : consultations du jour, lots périmés, stocks bas et péremptions
  dans les 30 jours.

## 3. Patients

- Menu 2 (Patients), taper `2304096` dans la recherche : Amina Ibrahim (INF-2304096) apparaît.
  Entrée ouvre son dossier : identité, synthèse et historique des consultations.
- Échap, puis rechercher `PER-2304011` : Hamani Garba, membre du personnel (vigile). Pour le
  personnel, le matricule commence par PER- et la fonction remplace la filière et le niveau.

## 4. Consultation et délivrance

- Dans le dossier d'Amina Ibrahim, touche C : la nouvelle consultation s'ouvre avec la patiente
  déjà choisie.
- Motif `Céphalées`, issue Médicament, puis Enregistrer : l'écran de délivrance s'ouvre.
- Choisir Paracétamol 500 mg, quantité `12`, puis Ajouter. L'aperçu FEFO prend le lot qui périme
  le plus tôt parmi les lots utilisables : PARA-25C. Le lot PARA-24X, déjà périmé, est ignoré.
- Délivrer, puis Confirmer : « Délivrance enregistrée. », et retour au dossier, qui montre la
  nouvelle consultation.
- Menu 4 (Délivrances) : la délivrance apparaît dans l'historique (« 12 comprimés »).

## 5. Une saisie invalide n'arrête pas l'application

- Menu 2, touche N. Catégorie Étudiant, matricule `INF-1234567`, nom et prénom au choix, filière
  `Droit`, niveau L1. Sous le matricule, l'aide indique déjà « Préfixe attendu : DRO- ».
- Enregistrer : le message « Le matricule d'un étudiant en Droit doit commencer par DRO-. » s'affiche sous le
  formulaire, qui reste ouvert. Rien n'est enregistré.
- Menu 6 (Import / export) : importer `data/patients_avec_erreurs.csv`. Le rapport indique 5
  lignes lues, 2 importées et 3 rejetées, chaque rejet avec son numéro de ligne et sa cause.

## 6. Alertes et statistiques

- Menu 7 (Alertes) : les alertes sont triées par urgence (périmé, stock bas, péremption proche).
  Le filtre limite la liste à un niveau. La touche M, après confirmation, passe les lots périmés
  à l'état EXPIRED.
- Menu 8 (Statistiques) : consultations par semaine, médicaments les plus délivrés et répartition
  des issues sur les 30 derniers jours. Le bouton « Graphiques PNG » écrit les graphiques dans
  `exports/`.
- Ctrl+Q pour quitter.

## 7. Tâche automatique

```shell
uv run infirmerie-alertes --db data/infirmerie.db
echo $LASTEXITCODE    # PowerShell ; sous Linux ou macOS : echo $?
```

- Le code de retour vaut 0.
- Le fichier `exports/alertes_<date du jour>.json` contient les alertes.
- Le journal `logs/alertes.log` contient le résumé, par exemple « 8 alerte(s) : 3 PERIME, 2 STOCK,
  3 DELAI. ».
- Avec une base qui n'existe pas (`--db data/absente.db`), le code vaut 1 ; avec `--jours -1`,
  il vaut 2.

## 8. Tests et historique

```shell
uv run pytest
uv run pytest --cov=infirmerie --cov-report=term-missing
git log --oneline --graph --all
git shortlog -sn --no-merges
```

- Tous les tests passent. La couverture dépasse 80 % sur `modeles.py` et `services.py`.
- L'historique montre une branche par fonctionnalité et les commits des deux membres du binôme.
  Sur GitHub, l'onglet Pull requests (filtre Closed) montre les relectures croisées.
