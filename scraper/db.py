"""Connexion à PostgreSQL et insertion des offres brutes."""
import os

import psycopg
from dotenv import load_dotenv

load_dotenv()  # lit le fichier .env


def env(nom: str) -> str | None:
    """Variable d'environnement sans espaces ni retours à la ligne parasites
    (erreur fréquente quand on colle une valeur dans un secret GitHub)."""
    valeur = os.getenv(nom)
    return valeur.strip() if valeur else valeur


def get_conn() -> psycopg.Connection:
    """Connexion à la base choisie par OBSERVATOIRE_BASE (dans .env) :
    - "neon"  : la base de production dans le cloud (variables NEON_*), celle que le pipeline
                quotidien met à jour : le dashboard affiche ainsi toujours les données à jour ;
    - absent  : les variables POSTGRES_* (base locale Docker, ou ce que fournit Airflow / la CI).
    """
    if (env("OBSERVATOIRE_BASE") or "").lower() == "neon":
        return psycopg.connect(
            host=env("NEON_HOST"),
            port="5432",
            dbname=env("NEON_DB"),
            user=env("NEON_USER"),
            password=env("NEON_PASSWORD"),
            sslmode="require",
        )
    return psycopg.connect(
        host=env("POSTGRES_HOST"),
        port=env("POSTGRES_PORT"),
        dbname=env("POSTGRES_DB"),
        user=env("POSTGRES_USER"),
        password=env("POSTGRES_PASSWORD"),
        # "require" pour Neon (connexion chiffrée obligatoire), "prefer" par défaut pour la base locale
        sslmode=env("POSTGRES_SSLMODE") or "prefer",
    )


def url_exists(conn: psycopg.Connection, url: str) -> bool:
    """Évite de re-télécharger une offre déjà en base (moins de requêtes vers le site)."""
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM raw.job_offers WHERE url = %s", (url,))
        return cur.fetchone() is not None


def insert_offer(conn: psycopg.Connection, offer: dict) -> bool:
    """Insère une offre. Retourne False si l'URL existait déjà (pas de doublon)."""
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO raw.job_offers
              (source, url, title, company, location_raw, description,
               published_at, categories, texte_complet)
            VALUES (%(source)s, %(url)s, %(title)s, %(company)s,
                    %(location_raw)s, %(description)s, %(published_at)s,
                    %(categories)s, %(texte_complet)s)
            ON CONFLICT (url) DO NOTHING
            """,
            {"texte_complet": True, **offer},
        )
        return cur.rowcount == 1


def completer_offer(conn: psycopg.Connection, offer: dict) -> None:
    """Remplace le résumé RSS d'une annonce par son texte complet, puis efface son journal
    d'extraction : elle sera ré-extraite par le LLM avec tout le texte."""
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE raw.job_offers
            SET title = %(title)s, location_raw = %(location_raw)s, description = %(description)s,
                published_at = coalesce(%(published_at)s, published_at), categories = %(categories)s,
                texte_complet = true
            WHERE url = %(url)s
            RETURNING id
            """,
            offer,
        )
        ligne = cur.fetchone()
        if ligne:
            cur.execute("DELETE FROM enriched.extraction_log WHERE offer_id = %s", (ligne[0],))
