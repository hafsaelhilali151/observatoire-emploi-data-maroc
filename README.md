# Observatoire de l'emploi Data/IA au Maroc

[![CI](https://github.com/hafsaelhilali151/observatoire-emploi-data-maroc/actions/workflows/ci.yml/badge.svg)](https://github.com/hafsaelhilali151/observatoire-emploi-data-maroc/actions/workflows/ci.yml)

Plateforme qui **collecte chaque jour les offres d'emploi Data/IA publiées au Maroc**, les **structure avec un LLM**, calcule les **tendances du marché** (compétences, villes, niveaux) et propose un **assistant RAG** qui répond à des questions comme :

> *« Quelles compétences pour un Data Engineer junior à Casablanca ? »*

**Stack :** Python · Requests/BeautifulSoup · PostgreSQL + pgvector · Claude (API Anthropic) · Pydantic · dbt · Airflow 3 · FastAPI · React + Recharts · LangChain · Docker

![Tableau de bord](docs/images/tableau-de-bord.png)

---

## En chiffres

| | |
|---|---|
| Annonces collectées | **205** (1 951 postes extraits, dont **400 postes Data/IA**) |
| Coût de l'extraction LLM | **≈ 0,33 $** pour tout le corpus (Claude Haiku 5.5) |
| Fidélité de l'extraction | **100 %** des villes et **95 %** des compétences retrouvées dans le texte source |
| Tests de données (dbt) | **34**, exécutés à chaque run du pipeline |
| Tests de code (pytest) | **37** (contrat Pydantic, parsing du scraper, filtres du RAG, API, notifications) |
| Intégration continue | GitHub Actions : lint + tests Python, dbt sur une base neuve, lint + build du front |
| Pipeline | quotidien (Airflow), **idempotent** : 0 doublon et 0 appel LLM quand rien n'est nouveau |

---

## Architecture

```mermaid
flowchart LR
    A[Dreamjob.ma<br/>catégorie Data] -->|Requests + BeautifulSoup| B[(raw.job_offers)]
    B -->|Claude + Pydantic| C[(enriched.job_postings<br/>1 article → N postes)]
    C -->|dbt| D[(analytics_marts<br/>tables de faits + KPIs)]
    C -->|embeddings locaux| E[(rag.posting_embeddings<br/>pgvector)]
    D --> F[API FastAPI]
    E --> F
    F --> G[Dashboard React<br/>+ assistant RAG]
    H{{Airflow<br/>tous les jours à 7h}} -.orchestre.-> B & C & D & E
```

Tout le stockage est dans **un seul PostgreSQL**, organisé en couches :

| Schéma | Contenu | Écrit par |
|---|---|---|
| `raw` | annonces brutes, telles que scrapées (principe **ELT**) | scraper |
| `enriched` | postes extraits par le LLM, validés par Pydantic + journal d'extraction | extraction |
| `analytics_*` | staging → intermediate → marts (tables de faits, KPIs) | dbt |
| `rag` | un vecteur par poste Data/IA (index HNSW) | indexeur |

---

## Les étapes du pipeline

### 1. Collecte — [`scraper/`](scraper/)
- Scraper de la catégorie *Data* de Dreamjob.ma (site statique → Requests + BeautifulSoup suffisent).
- **Choix de la source selon le `robots.txt`** : Rekrute interdit ses pages de recherche aux robots, Emploi.ma bloque les scripts (Cloudflare) → écartés. Aucune protection anti-bot n'est contournée, LinkedIn n'est pas scrapé (CGU).
- Idempotent : `url UNIQUE` + `ON CONFLICT DO NOTHING`, et les URLs déjà en base ne sont pas re-téléchargées.

### 2. Extraction IA — [`extraction/`](extraction/)
- Claude lit chaque annonce et renvoie un JSON (poste, famille, ville, niveau, expérience, diplôme, compétences) en **sorties structurées**.
- **Validation Pydantic** : familles et niveaux en liste fermée, cohérence de l'expérience, nettoyage des doublons. Une réponse invalide est journalisée en erreur, jamais écrite en base.
- **Le LLM extrait, le code décide** : quand l'expérience est chiffrée, le niveau est calculé par une règle fixe (0-2 ans junior, 3-5 confirmé, 6+ senior).
- Un article peut contenir jusqu'à 70 postes : un article → N lignes.

### 3. Transformation — [`dbt/`](dbt/)
- `staging` (typage) → `intermediate` (postes Data des 24 derniers mois, dépliage par compétence et ville) → `marts`.
- **Tables de faits** au grain poste × ville (× compétence) : l'API compte `count(distinct posting_id)` et ne compte jamais deux fois un poste multi-villes.
- **Seed** `referentiel_competences` pour unifier les variantes (« PySpark » → « Apache Spark »).

### 4. Orchestration — [`airflow/`](airflow/)

```
scraper_dreamjob → extraction_llm → reprise_erreurs_llm → ┬→ dbt_build
                                                         ├→ indexation_rag
                                                         └→ notification_telegram
```
- Tous les jours à 7h (Africa/Casablanca), 2 reprises automatiques, `max_active_runs=1`, plafond d'articles envoyés au LLM.
- dbt tourne dans un **environnement Python séparé** dans l'image (conflits de dépendances avec Airflow).

![DAG Airflow](docs/images/airflow-dag.png)

### 5. API et dashboard — [`api/`](api/) · [`web/`](web/)
- FastAPI en **lecture seule** sur les marts, requêtes **paramétrées** (filtres et recherche).
- React + Recharts : tableau de bord, compétences, villes, offres, assistant, méthodologie. Modes clair/sombre, mobile.

| Compétences | Villes |
|---|---|
| ![Compétences](docs/images/competences.png) | ![Villes](docs/images/villes.png) |

![Offres avec recherche](docs/images/offres.png)

### 6. Assistant RAG hybride — [`rag/`](rag/)

Une question est traitée en 4 temps :

1. **Filtres par règles** (poste, niveau, ville) — gratuit, instantané, sans erreur de LLM
2. **Chiffres en SQL** sur les tables dbt (répartition par métier, par niveau, top compétences)
3. **Offres proches** par similarité vectorielle (pgvector), avec repli si les filtres sont trop stricts
4. **Réponse rédigée par Claude** (LangChain) à partir de ces seules données, avec citations `[1]`, `[2]`…

Pourquoi hybride : la recherche vectorielle trouve des exemples mais **compte mal** — les chiffres viennent du SQL. Les embeddings sont calculés **en local** (modèle multilingue via fastembed) : aucun coût, données qui restent sur la machine.

### 7. Alertes Telegram — [`notifications/`](notifications/)

Chaque matin, après la collecte, un résumé des **nouvelles offres juniors et stages Data/IA** est envoyé sur Telegram (titre, entreprise, ville, niveau, compétences, lien). Filtres configurables dans `.env`, offres de moins de 30 jours uniquement, **jamais deux fois la même offre** (table `notifications.offres_envoyees`), et aucun message quand rien n'est nouveau.

---

## Choix techniques et limites

**Les tendances sont exprimées en part des postes** (ex. « 48 % des postes de décembre demandent Python ») plutôt qu'en volume : la collecte a démarré en octobre, donc les mois partiels seraient trompeurs en nombre absolu. Le dashboard affiche la taille de chaque échantillon et refuse de tracer une tendance sous 10 postes.

**Limites connues :**
- Une seule source pour l'instant (Dreamjob.ma) ; LinkedIn et les sites carrières ne sont pas couverts.
- 43 % des postes Data n'indiquent pas de niveau d'expérience.
- Les salaires ne sont presque jamais publiés : l'assistant le dit et n'en invente pas.

---

## Lancer le projet

**Prérequis :** Docker Desktop, Python 3.13, Node.js 24+, une clé API Anthropic.

```bash
# 1. Configuration
cp .env.example .env            # puis renseigner ANTHROPIC_API_KEY

# 2. Base PostgreSQL + Airflow
docker compose up -d            # Airflow : http://localhost:8080

# 3. Environnement Python
python -m venv .venv
.venv\Scripts\activate          # Windows (macOS/Linux : source .venv/bin/activate)
pip install -r requirements.txt

# 4. Premier remplissage (ensuite, Airflow le fait chaque jour)
python -m scraper.dreamjob --pages 15
python -m extraction.extract --limit 300
python -m rag.indexer
cd dbt && dotenv -f ../.env run -- dbt build --profiles-dir . && cd ..

# Tests et lint
pip install -r requirements-dev.txt
pytest -q && ruff check .

# 5. API (terminal 1) et dashboard (terminal 2)
uvicorn api.main:app --reload --reload-dir api --reload-dir rag --port 8000
npm --prefix web install && npm --prefix web run dev     # http://localhost:5173
```

---

## Structure du dépôt

```
├── scraper/        collecte (Requests + BeautifulSoup) et accès base
├── extraction/     extraction LLM + schémas Pydantic
├── dbt/            modèles staging / intermediate / marts, seed, tests
├── rag/            embeddings, indexation pgvector, chaîne RAG
├── notifications/  résumé quotidien des nouvelles offres sur Telegram
├── api/            API FastAPI
├── web/            dashboard React + Recharts
├── airflow/        Dockerfile et DAG quotidien
├── sql/            migrations (schémas raw, enriched, rag, base airflow)
├── tests/          tests pytest (sans base ni appel réseau)
├── .github/        CI GitHub Actions
└── docker-compose.yml
```
