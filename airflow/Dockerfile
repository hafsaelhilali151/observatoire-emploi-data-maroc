# Image Airflow + dépendances du pipeline de l'observatoire
FROM apache/airflow:3.0.2

# 1) Dépendances du scraper et de l'extraction LLM, installées À CÔTÉ d'Airflow.
#    On ré-épingle apache-airflow pour que pip ne puisse pas le mettre à jour par accident.
RUN pip install --no-cache-dir \
      "apache-airflow==3.0.2" \
      requests beautifulsoup4 "psycopg[binary]" python-dotenv anthropic pydantic \
      fastembed pgvector

# Dossier du cache du modèle d'embeddings (un volume Docker y est monté : téléchargé une seule fois)
RUN mkdir -p /home/airflow/.cache/fastembed

# 2) dbt dans un environnement Python SÉPARÉ : ses dépendances entrent en conflit
#    avec celles d'Airflow. Les tâches l'appellent via /home/airflow/dbt-venv/bin/dbt.
#    (dossier personnel de l'utilisateur "airflow" : il n'a pas le droit d'écrire dans /opt)
RUN python -m venv /home/airflow/dbt-venv \
 && /home/airflow/dbt-venv/bin/pip install --no-cache-dir "dbt-core==1.12.8" "dbt-postgres==1.11.0" \
 && (/home/airflow/dbt-venv/bin/pip uninstall -y dbt-state || true)
