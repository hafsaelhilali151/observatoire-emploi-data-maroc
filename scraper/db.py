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
    return psycopg.connect(
        host=env("POSTGRES_HOST"),
        port=env("POSTGRES_PORT"),
        dbname=env("POSTGRES_DB"),
        user=env("POSTGRES_USER"),
        password=env("POSTGRES_PASSWORD"),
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
               published_at, categories)
            VALUES (%(source)s, %(url)s, %(title)s, %(company)s,
                    %(location_raw)s, %(description)s, %(published_at)s,
                    %(categories)s)
            ON CONFLICT (url) DO NOTHING
            """,
            offer,
        )
        return cur.rowcount == 1
