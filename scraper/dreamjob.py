"""Scraper Dreamjob.ma - catégorie "Data".

Pourquoi Dreamjob : son robots.txt autorise tous les robots (User-agent: *),
alors que Rekrute interdit ses pages de recherche et qu'Emploi.ma bloque
les scripts via Cloudflare.

Site statique (WordPress) -> Requests + BeautifulSoup suffisent.

Lancer avec :  python -m scraper.dreamjob --pages 3
"""
import argparse
import re
import time

import requests
from bs4 import BeautifulSoup

from scraper.db import get_conn, insert_offer, url_exists

SOURCE = "dreamjob"
LIST_URL = "https://www.dreamjob.ma/fonction/data/page/{page}/"
HEADERS = {"User-Agent": "ObservatoireEmploiBot/0.1 (projet etudiant)"}
DELAY_SECONDS = 1.5  # politesse : une requête toutes les 1,5 s

# --- Sélecteurs CSS (trouvés avec F12) ---
SEL_LIST_LINKS = ".jnews_category_content_wrapper article.jeg_post h3.jeg_post_title a"
SEL_TITLE = "h1.jeg_post_title"
SEL_PUBLISHED = 'meta[property="article:published_time"]'
SEL_CATEGORIES = ".jeg_meta_category a"
SEL_CONTENT = ".content-inner"
SEL_CONTENT_NOISE = ".code-block, .jeg_post_source, .jeg_post_tags, script, style"

session = requests.Session()
session.headers.update(HEADERS)


def fetch(url: str) -> BeautifulSoup | None:
    resp = session.get(url, timeout=20)
    if resp.status_code == 404:  # page au-delà de la dernière -> fin de pagination
        return None
    resp.raise_for_status()
    return BeautifulSoup(resp.content, "html.parser")


def get_offer_links(page: int) -> list[str]:
    soup = fetch(LIST_URL.format(page=page))
    if soup is None:
        return []
    return [a["href"] for a in soup.select(SEL_LIST_LINKS)]


def parse_offer(url: str) -> dict:
    soup = fetch(url)
    if soup is None:
        raise ValueError("page introuvable (404)")

    title = soup.select_one(SEL_TITLE)
    published = soup.select_one(SEL_PUBLISHED)
    categories = [a.get_text(strip=True) for a in soup.select(SEL_CATEGORIES)]

    # Villes : déduites des catégories "Offres d'Emploi à Casablanca"
    cities = [m.group(1) for c in categories if (m := re.match(r"Offres d.Emploi à (.+)", c))]

    # Description : on retire pubs / sources / tags, puis un bloc de texte par ligne
    content = soup.select_one(SEL_CONTENT)
    description = None
    if content:
        for noise in content.select(SEL_CONTENT_NOISE):
            noise.decompose()
        blocks = content.select("p, li, h2, h3, h4")
        description = "\n".join(b.get_text(" ", strip=True) for b in blocks) or None

    return {
        "source": SOURCE,
        "url": url,
        "title": title.get_text(" ", strip=True) if title else None,
        "company": None,  # pas de champ dédié : le LLM l'extraira en phase 2
        "location_raw": ", ".join(cities) or None,
        "description": description,
        "published_at": published["content"] if published else None,
        "categories": " | ".join(categories) or None,
    }


def main(max_pages: int) -> None:
    new, skipped, errors = 0, 0, 0
    with get_conn() as conn:
        for page in range(1, max_pages + 1):
            links = get_offer_links(page)
            if not links:
                print(f"Page {page} vide : fin de la pagination")
                break
            print(f"Page {page} : {len(links)} offres")
            time.sleep(DELAY_SECONDS)

            for link in links:
                if url_exists(conn, link):  # déjà en base : on ne re-télécharge pas
                    skipped += 1
                    continue
                try:
                    if insert_offer(conn, parse_offer(link)):
                        new += 1
                except Exception as e:  # une offre cassée ne bloque pas tout le run
                    errors += 1
                    print(f"  Erreur sur {link}: {e}")
                time.sleep(DELAY_SECONDS)
            conn.commit()  # on valide page par page

    print(f"Terminé : {new} nouvelles, {skipped} déjà en base, {errors} erreurs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Scraper Dreamjob.ma (catégorie Data)")
    parser.add_argument("--pages", type=int, default=3, help="nombre de pages de liste à parcourir")
    main(parser.parse_args().pages)
