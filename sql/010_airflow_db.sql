-- Base séparée pour les métadonnées d'Airflow (historique des exécutions, état des tâches).
-- On ne mélange pas ces tables techniques avec les données de l'observatoire.
CREATE DATABASE airflow;
