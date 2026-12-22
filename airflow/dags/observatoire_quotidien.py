"""DAG quotidien de l'observatoire : scraping -> extraction LLM -> dbt + indexation RAG + notification.

Chaque étape est IDEMPOTENTE (on peut la relancer sans créer de doublon) :
- scraping   : ON CONFLICT (url) DO NOTHING, et les URLs déjà en base ne sont pas re-téléchargées
- extraction : seuls les articles absents de enriched.extraction_log sont envoyés au LLM
- dbt        : reconstruit les vues et tables à partir des données, puis lance les tests

Le code du projet est monté dans le conteneur sous /opt/project.
"""
from datetime import timedelta

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

PROJET = "/opt/project"
DBT = "/home/airflow/dbt-venv/bin/dbt"

with DAG(
    dag_id="observatoire_quotidien",
    description="Collecte Dreamjob, extraction LLM et tables de tendances dbt",
    # 8h : une heure APRÈS GitHub Actions (7h), pour ne jamais tourner en même temps.
    # Sur le PC, le site autorise les pages complètes : ce run complète les résumés RSS du cloud.
    schedule="0 8 * * *",
    start_date=pendulum.datetime(2026, 12, 1, tz="Africa/Casablanca"),
    catchup=False,          # on ne rejoue pas les jours passés : le scraper récupère déjà les dernières pages
    max_active_runs=1,      # jamais deux exécutions en parallèle (elles écriraient dans les mêmes tables)
    default_args={
        "retries": 2,
        "retry_delay": timedelta(minutes=10),  # le site ou l'API peut être indisponible un moment
    },
    tags=["observatoire", "etl"],
    doc_md=__doc__,
) as dag:

    scraper = BashOperator(
        task_id="scraper_dreamjob",
        bash_command=f"cd {PROJET} && python -m scraper.dreamjob --pages 3",
        execution_timeout=timedelta(minutes=30),
    )

    extraction = BashOperator(
        task_id="extraction_llm",
        # --limit plafonne le coût d'une exécution (sécurité si le scraper ramène beaucoup d'articles)
        bash_command=f"cd {PROJET} && python -m extraction.extract --limit 100",
        execution_timeout=timedelta(minutes=60),
    )

    reprise_erreurs = BashOperator(
        task_id="reprise_erreurs_llm",
        # 2e chance pour les articles en erreur (réponse tronquée, coupure réseau...)
        bash_command=f"cd {PROJET} && python -m extraction.extract --retry-errors --limit 20",
        execution_timeout=timedelta(minutes=30),
    )

    dbt_build = BashOperator(
        task_id="dbt_build",
        # build = seeds + modèles + tests ; si un test échoue, la tâche échoue et on est alerté
        bash_command=f"cd {PROJET}/dbt && {DBT} build --profiles-dir . --target-path /tmp/dbt-target",
        execution_timeout=timedelta(minutes=15),
    )

    indexation_rag = BashOperator(
        task_id="indexation_rag",
        # vectorise les nouveaux postes pour le chatbot (modèle local, sans coût)
        bash_command=f"cd {PROJET} && python -m rag.indexer",
        execution_timeout=timedelta(minutes=30),
    )

    notification = BashOperator(
        task_id="notification_telegram",
        # résumé des nouvelles offres juniors/stages Data/IA (jamais deux fois la même offre)
        bash_command=f"cd {PROJET} && python -m notifications.nouvelles_offres",
        execution_timeout=timedelta(minutes=10),
    )

    # dbt, l'indexation et la notification ne dépendent pas les uns des autres : ils tournent en parallèle
    scraper >> extraction >> reprise_erreurs >> [dbt_build, indexation_rag, notification]
