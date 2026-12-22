"""Scraper Dreamjob.ma - catégorie "Data".

Pourquoi Dreamjob : son robots.txt autorise tous les robots (User-agent: *),
alors que Rekrute interdit ses pages de recherche et qu'Emploi.ma bloque
les scripts via Cloudflare.

Deux modes de collecte :
1. PAGES HTML (mode normal) : liste des offres puis page complète de chaque offre.
2. FLUX RSS (repli automatique) : si le site refuse l'accès aux pages (HTTP 403, par
   exemple depuis les serveurs d'un cloud), on lit le flux RSS, le canal prévu pour les
   lectures automatiques. Il ne donne qu'un résumé : l'annonce est marquée
   texte_complet = false, puis complétée plus tard depuis une connexion autorisée.
On ne contourne jamais un refus du site (pas de faux navigateur, pas de proxy).

Lancer avec :  python -m scraper.dreamjob --pages 3
"""
import argparse
import html
import re
import time
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

import requests
from bs4 import BeautifulSoup

from scraper.db import completer_offer, get_conn, insert_offer, url_exists

SOURCE = "dreamjob"
LIST_URL = "https://www.dreamjob.ma/fonction/data/page/{page}/"
FEED_URL = "https://www.dreamjob.ma/fonction/data/feed/"
HEADERS = {"User-Agent": "ObservatoireEmploiBot/0.1 (projet etudiant)"}
DELAY_SECONDS = 1.5  # politesse : une requête toutes les 1,5 s
MAX_COMPLETIONS = 30  # annonces RSS complétées par exécution

# --- Sélecteurs CSS (trouvés avec F12) ---
SEL_LIST_LINKS = ".jnews_category_content_wrapper article.jeg_post h3.jeg_post_title a"
SEL_TITLE = "h1.jeg_post_title"
SEL_PUBLISHED = 'meta[property="article:published_time"]'
SEL_CATEGORIES = ".jeg_meta_category a"
SEL_CONTENT = ".content-inner"
SEL_CONTENT_NOISE = ".code-block, .jeg_post_source, .jeg_post_tags, script, style"

session = requests.Session()
session.headers.update(HEADERS)


class AccesRefuse(Exception):
    """Le site refuse l'accès (HTTP 403) : on respecte ce refus et on change de canal."""


def fetch(url: str) -> BeautifulSoup | None:
    resp = session.get(url, timeout=20)
    if resp.status_code == 404:  # page au-delà de la dernière -> fin de pagination
        return None
    if resp.status_code == 403:
        raise AccesRefuse(url)
    resp.raise_for_status()
    return BeautifulSoup(resp.content, "html.parser")


def villes_depuis(categories: list[str]) -> str | None:
    """Villes déduites des catégories « Offres d'Emploi à Casablanca »."""
    villes = [m.group(1) for c in categories if (m := re.match(r"Offres d.Emploi à (.+)", c))]
    return ", ".join(villes) or None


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
        "company": None,  # pas de champ dédié : le LLM l'extraira
        "location_raw": villes_depuis(categories),
        "description": description,
        "published_at": published["content"] if published else None,
        "categories": " | ".join(categories) or None,
        "texte_complet": True,
    }


# ---------- Flux RSS ----------

def parse_flux(xml_bytes: bytes) -> list[dict]:
    """Transforme le flux RSS en annonces (résumé seulement : texte_complet = false)."""
    offres = []
    for item in ET.fromstring(xml_bytes).iter("item"):
        categories = [c.text.strip() for c in item.findall("category") if c.text]
        resume = BeautifulSoup(item.findtext("description") or "", "html.parser").get_text(" ")
        resume = re.sub(r"L.article .* est apparu en premier sur .*$", "", html.unescape(resume))
        date = item.findtext("pubDate")
        offres.append({
            "source": SOURCE,
            "url": (item.findtext("link") or "").strip(),
            "title": (item.findtext("title") or "").strip() or None,
            "company": None,
            "location_raw": villes_depuis(categories),
            "description": " ".join(resume.split()) or None,
            "published_at": parsedate_to_datetime(date).isoformat() if date else None,
            "categories": " | ".join(categories) or None,
            "texte_complet": False,
        })
    return [o for o in offres if o["url"]]


def collecter_flux(conn) -> tuple[int, int]:
    resp = session.get(FEED_URL, timeout=20)
    if resp.status_code == 403:
        raise AccesRefuse(FEED_URL)
    resp.raise_for_status()
    new = skipped = 0
    for offre in parse_flux(resp.content):
        if insert_offer(conn, offre):
            new += 1
        else:
            skipped += 1
    conn.commit()
    return new, skipped


# ---------- Collecte normale + repli ----------

def collecter_pages(conn, max_pages: int) -> tuple[int, int, int]:
    new = skipped = errors = 0
    for page in range(1, max_pages + 1):
        links = get_offer_links(page)  # lève AccesRefuse si le site refuse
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
            except AccesRefuse:
                raise
            except Exception as e:  # une offre cassée ne bloque pas tout le run
                errors += 1
                print(f"  Erreur sur {link}: {e}")
            time.sleep(DELAY_SECONDS)
        conn.commit()  # on valide page par page
    return new, skipped, errors


def completer(conn, limite: int = MAX_COMPLETIONS) -> int:
    """Remplace les résumés RSS par le texte complet quand le site l'autorise.
    Au premier refus (403), on s'arrête : inutile d'insister."""
    urls = [r[0] for r in conn.execute(
        "select url from raw.job_offers where not texte_complet and source = %s "
        "order by published_at desc limit %s", (SOURCE, limite)).fetchall()]
    faites = 0
    for url in urls:
        try:
            completer_offer(conn, parse_offer(url))
            conn.commit()
            faites += 1
        except AccesRefuse:
            print("Texte complet inaccessible depuis cette connexion : complétion reportée.")
            break
        except Exception as e:
            print(f"  Complétion impossible pour {url}: {e}")
        time.sleep(DELAY_SECONDS)
    return faites


def main(max_pages: int, tolerer_refus: bool = False) -> None:
    with get_conn() as conn:
        try:
            new, skipped, errors = collecter_pages(conn, max_pages)
            print(f"Pages HTML : {new} nouvelles, {skipped} déjà en base, {errors} erreurs")
        except AccesRefuse:
            conn.rollback()
            print("Le site refuse l'accès aux pages (403) : repli sur le flux RSS.")
            try:
                new, skipped = collecter_flux(conn)
                print(f"Flux RSS : {new} nouvelles (résumé), {skipped} déjà en base")
            except AccesRefuse:
                if not tolerer_refus:
                    raise
                # Cas connu : le site bloque les serveurs cloud. La collecte se fait depuis le PC
                # (connexion autorisée) ; les étapes suivantes traitent ce qu'il a déjà collecté.
                print("Le site refuse aussi le flux RSS depuis cette connexion : collecte ignorée.")
                return
        completees = completer(conn)
        if completees:
            print(f"{completees} annonce(s) RSS complétée(s) avec leur texte intégral")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Scraper Dreamjob.ma (catégorie Data)")
    parser.add_argument("--pages", type=int, default=3, help="nombre de pages de liste à parcourir")
    parser.add_argument("--tolerer-refus", action="store_true",
                        help="ne pas échouer si le site refuse tout accès (ex. depuis un serveur cloud)")
    args = parser.parse_args()
    main(args.pages, args.tolerer_refus)
