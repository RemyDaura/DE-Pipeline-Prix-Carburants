# Pipeline des prix des carburants en France

![Pipeline quotidien](https://github.com/RemyDaura/DE-Pipeline-Prix-Carburants/actions/workflows/pipeline.yml/badge.svg)

Pipeline de données automatisé qui récupère chaque matin les prix des carburants des ~9 800 stations-service françaises, les charge dans BigQuery, les nettoie et les teste avec dbt, puis les publie dans un tableau de bord Data Studio.

**[Voir le tableau de bord](https://datastudio.google.com/reporting/77d153bb-1926-4ad1-a366-4deee23bc762)** - mis à jour chaque jour vers 6 h 30.

Le pipeline publie aussi chaque matin la [documentation dbt](https://remydaura.github.io/DE-Pipeline-Prix-Carburants/) et un [relevé du jour](https://remydaura.github.io/DE-Pipeline-Prix-Carburants/releve.json), affiché sur la page d'accueil de [mon portfolio](https://remydaura.github.io).

| Évolution | Départements | Marseille |
| :---: | :---: | :---: |
| ![Évolution](docs/evolution.png) | ![Départements](docs/departements.png) | ![Marseille](docs/marseille.png) |

---

## Le problème

Les prix à la pompe changent tous les jours et varient fortement d'un département à l'autre. Les données sont publiques, mais brutes : un instantané qui écrase le précédent, des stations qui ne mettent plus leurs prix à jour, des erreurs de saisie et des champs manquants.

Ce projet transforme ce flux en un historique fiable et testé, pour répondre à trois questions :

- Comment évolue le prix moyen de chaque carburant, en France et dans les Bouches-du-Rhône ?
- Quels départements sont les plus chers ou les moins chers par rapport à la moyenne nationale ?
- Quelles sont les stations les moins chères autour de Marseille aujourd'hui ?

## Architecture

```mermaid
flowchart LR
    A[API data.economie.gouv.fr] --> B[Cloud Run Job : extraire.py + charger.py]
    B --> C[Fichier Parquet]
    C --> D[(BigQuery : raw)]
    D --> E[dbt : staging]
    E --> F[dbt : intermediate]
    F --> G[dbt : marts]
    G --> H[Data Studio]
    G --> J[publier.py : releve.json]
    J --> K[GitHub Pages : relevé et docs dbt]
    K --> L[Portfolio]
    S[Cloud Scheduler, 6 h 00] -.-> B
    I[GitHub Actions, 6 h 17] -.-> E
```

| Étape | Outil | Ce qu'elle fait |
| --- | --- | --- |
| Ingestion | Python (requests, pandas) | Télécharge toutes les stations, garde 24 colonnes, ajoute l'heure d'extraction, écrit un fichier Parquet |
| Chargement | BigQuery (load job) | Ajoute le fichier à une table brute partitionnée par jour, sans jamais modifier l'existant |
| Staging | dbt (vue) | Garde le dernier relevé du jour par station, passe à une ligne par station et par carburant, convertit les types, complète les départements manquants |
| Intermediate | dbt (vue) | Étiquette chaque prix : récent ou périmé, normal ou suspect |
| Marts | dbt (tables) | Prix par jour, département et carburant ; classement des stations des Bouches-du-Rhône |
| Exécution de l'ingestion | Cloud Run Jobs + Cloud Scheduler | Lance l'image Docker de l'ingestion chaque matin à 6 h, sous un compte de service limité à BigQuery, avec une nouvelle tentative en cas d'échec |
| Transformation et publication | GitHub Actions + cron-job.org | Lance tests, dbt et publication chaque matin à 6 h 17, déclenché par un service externe via l'API GitHub ; le test de fraîcheur de dbt signale une ingestion manquée |
| Conteneur | Docker + Artifact Registry | Image de l'ingestion, reconstruite par GitHub Actions à chaque changement de code puis déployée sur le job Cloud Run |
| Restitution | Data Studio | Tableau de bord public en 3 pages |
| Publication | Python + GitHub Pages | Calcule le relevé du jour et l'historique des 30 derniers jours (moyennes France et Bouches-du-Rhône), compte les tests passés, vérifie le contrat de données, puis publie le tout avec la documentation dbt |


Le graphe des modèles dbt, généré par `dbt docs` :

![Lignage dbt](docs/lineage.png)

## Stack

Python 3.12 · pandas · pyarrow · pytest · Google BigQuery · dbt Core 1.12 · Cloud Run Jobs · Cloud Scheduler · Artifact Registry · GitHub Actions · Docker · Terraform · Data Studio · ruff

## Qualité des données

La qualité est contrôlée à chaque run, et un test bloquant arrête le pipeline avant que des données fausses n'arrivent dans le tableau de bord.

**Tests Python (pytest)** : sélection des colonnes, aplatissement des champs imbriqués, arrêt immédiat si la source supprime une colonne ; pour le relevé publié, comptage des tests dbt, ordre des carburants et contrat de données (prix entre 0,30 et 4,00 €, aucun carburant manquant, historique trié qui se termine le jour du relevé). Le code est aussi vérifié par le linter `ruff` à chaque run.

**Tests dbt** (15 tests) :

| Test | Niveau | Ce qu'il vérifie |
| --- | --- | --- |
| `not_null` | Bloquant | Identifiant, jour, carburant, prix et date de mise à jour toujours renseignés |
| `accepted_values` | Bloquant | Seulement les 6 carburants connus (Gazole, SP95, SP98, E10, E85, GPLc) |
| Une ligne par station, carburant et jour | Bloquant | Le dédoublonnage fonctionne même si le pipeline tourne plusieurs fois dans la journée |
| Prix entre 0,30 et 4,00 €/L | Bloquant | Aucune valeur impossible (erreur de format, prix en centimes) |
| Une ligne par jour, département et carburant | Bloquant | Pas de doublon dans le mart départemental |
| Prix à moins de 40 % de la médiane nationale | Avertissement | Signale les saisies douteuses sans bloquer le pipeline |
| Fraîcheur de la source | Avertissement / erreur | Prévient si aucune station n'a publié de nouveau prix du gazole depuis 24 h (flux bloqué), échoue après 48 h |

**Ce que les tests ont permis de trouver**, sur le premier relevé (3 novembre 2026, 30 470 prix) :

- **17 prix suspects**, par exemple de l'E85 affiché à 1,99 € alors que la moyenne nationale est d'environ 0,90 €.
- **4 stations sans département ni ville** dans la source. Leur département est retrouvé à partir du code postal, et une colonne `departement_deduit_du_cp` garde la trace de la correction.
- **Des prix périmés** : 16 % des prix n'avaient pas été mis à jour depuis plus de 7 jours, et 5,6 % depuis plus de 30 jours. Le seuil retenu est de 30 jours, choisi à partir de la distribution réelle de l'ancienneté des prix.

## Choix techniques et limites

- **Conçu pour le bac à sable BigQuery (gratuit, sans carte bancaire).** Conséquences : chargement par load job (le streaming et le DML sont interdits), marts recréés en entier à chaque run plutôt qu'en incrémental (`MERGE` est interdit), et un historique glissant d'environ 60 jours, car les partitions expirent automatiquement.
- **Un coût surveillé.** Cloud Run et Cloud Scheduler demandent un compte de facturation, ajouté pour cette étape. Le pipeline reste dans les offres gratuites (un seul job planifié, une exécution courte par jour, un registre qui ne garde que les 3 dernières images), et une alerte de budget prévient par mail dès le premier centime. Les choix du bac à sable sont conservés : la partie BigQuery et dbt fonctionne toujours sur un projet sans carte.
- **La table brute garde tout.** Si le pipeline tourne deux fois le même jour, les deux relevés sont conservés, et c'est la couche staging qui ne garde que le plus récent. Rien n'est jamais modifié ni supprimé à la main.
- **Les calculs sont faits dans l'entrepôt, pas dans l'outil de visualisation.** Les moyennes nationales et les écarts au national sont calculés dans dbt, à partir des sommes exactes, pour éviter les erreurs d'arrondi et les moyennes de moyennes.
- **Les règles métier sont paramétrables.** Le seuil de 30 jours est une variable dbt (`jours_max_depuis_maj` dans `dbt_project.yml`).
- **L'infrastructure est décrite en code.** Les datasets BigQuery, le compte de service du pipeline et ses deux rôles sont décrits avec Terraform (`terraform/`). Créés d'abord à la main, ils ont été importés sans être recréés : `terraform plan` confirme que le code et le cloud sont identiques. Les datasets et le compte de service sont protégés contre toute destruction (`prevent_destroy`).
- **Aucune clé, nulle part.** En local, l'authentification passe par gcloud. Dans GitHub Actions, elle passe par Workload Identity Federation : à chaque run, GitHub fournit un jeton signé que Google échange contre un accès temporaire (une heure) au compte de service du pipeline, limité à BigQuery. Seuls les runs de ce dépôt, sur la branche `main`, sont acceptés. L'ancienne clé du compte de service a été supprimée.
- **Couverture** : les données disponibles couvrent 96 départements métropolitains.
- **Un déclencheur externe.** Le planificateur intégré de GitHub Actions ne lançait pas les runs programmés de ce dépôt (aucun run en plus d'une heure de test, avec un workflow valide). Le pipeline est donc déclenché chaque matin par cron-job.org, via l'API GitHub, avec un jeton limité au lancement des workflows de ce seul dépôt.
## Structure du dépôt

```text
.
├── .github/workflows/pipeline.yml   Tests, dbt et publication, chaque matin
├── .github/workflows/image.yml      Construction de l'image d'ingestion et déploiement sur Cloud Run
├── ingestion/
│   ├── explorer.py                  Aperçu des champs de l'API
│   ├── extraire.py                  Téléchargement et écriture Parquet
│   ├── charger.py                   Chargement dans BigQuery
│   └── publier.py                   Relevé du jour publié sur GitHub Pages
├── tests/                           Tests Python (extraction, relevé)
├── dbt/
│   ├── models/staging/              Nettoyage et dédoublonnage
│   ├── models/intermediate/         Étiquetage des prix
│   ├── models/marts/                Tables du tableau de bord
│   └── tests/                       Tests SQL sur mesure
├── ci/profiles.yml                  Profil dbt de GitHub Actions (sans secret)
├── terraform/                       Infrastructure Google Cloud : datasets, comptes de service, connexion sans clé, Cloud Run, planification
├── Dockerfile                       Image de l'ingestion (extraction puis chargement)
├── requirements-ingestion.txt       Dépendances de l'ingestion
└── requirements.txt                 Dépendances complètes (ingestion, tests, dbt)
```

## Lancer le projet

Prérequis : Python 3.12, Git, Google Cloud CLI et un projet Google Cloud avec BigQuery.

```bash
git clone https://github.com/RemyDaura/DE-Pipeline-Prix-Carburants.git
cd DE-Pipeline-Prix-Carburants
python -m venv .venv
source .venv/bin/activate          # Windows : .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

gcloud auth application-default login
cd terraform
terraform init
terraform apply -var="projet=VOTRE_PROJET"   # datasets raw, analytics, dbt_dev et compte de service
cd ..
export GCP_PROJECT_ID=VOTRE_PROJET # Windows : $env:GCP_PROJECT_ID = "VOTRE_PROJET"

python -m pytest
python -m ingestion.extraire
python -m ingestion.charger

cd dbt
dbt build
```

Le profil dbt local (`~/.dbt/profiles.yml`) se crée avec `dbt init` : méthode `oauth`, dataset `dbt_dev`, location `EU`.

Avec Docker, pour l'ingestion seule (extraction puis chargement, avec les identifiants gcloud locaux) :

```bash
docker build -t carburants-ingestion .
docker run --rm -e GCP_PROJECT_ID=VOTRE_PROJET \
  -e GOOGLE_APPLICATION_CREDENTIALS=/adc.json \
  -v "$HOME/.config/gcloud/application_default_credentials.json:/adc.json:ro" \
  carburants-ingestion
```

En production, la même image tourne sur Cloud Run : `gcloud run jobs execute ingestion --region europe-west1 --wait` la lance à la demande.

## Prochaines étapes

- Ajouter un assistant qui répond en langage naturel aux questions sur les prix, en générant du SQL sur les marts.

## Source des données

[Prix des carburants en France - Flux instantané - v2](https://www.data.gouv.fr/fr/datasets/6407d088d4e23dc662022e2c), publié par la DGCCRF et diffusé par les Ministères économiques et financiers, sous [Licence Ouverte / Open Licence version 2.0](https://www.etalab.gouv.fr/licence-ouverte-open-licence/).

## Auteur

Rémy D'Aura, data analyst en spécialisation data engineering · [Portfolio](https://remydaura.github.io) · [LinkedIn](https://www.linkedin.com/in/r%C3%A9my-d-aura/)
