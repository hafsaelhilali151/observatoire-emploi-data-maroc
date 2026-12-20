"""Tests du parsing Dreamjob sur une page HTML d'exemple (aucun appel réseau)."""
from bs4 import BeautifulSoup

from scraper import dreamjob

PAGE_LISTE = """
<div class="jnews_category_content_wrapper">
  <article class="jeg_post"><h3 class="jeg_post_title"><a href="https://ex.ma/offre-1/">Offre 1</a></h3></article>
  <article class="jeg_post"><h3 class="jeg_post_title"><a href="https://ex.ma/offre-2/">Offre 2</a></h3></article>
</div>
<div class="widget"><article class="jeg_post"><h3 class="jeg_post_title"><a href="https://ex.ma/pub/">Pub</a></h3></article></div>
"""

PAGE_OFFRE = """
<html><head><meta property="article:published_time" content="2026-12-18T15:45:23+00:00"></head><body>
<h1 class="jeg_post_title">ACME recrute un Data Engineer à Casablanca</h1>
<div class="jeg_meta_category">
  <a href="#">Data</a><a href="#">Offres d'Emploi à Casablanca</a><a href="#">Offres d'Emploi à Rabat</a>
</div>
<div class="content-inner">
  <p>ACME recrute un Data Engineer.</p>
  <ul><li>Python</li><li>SQL</li></ul>
  <div class="code-block"><p>PUBLICITÉ</p></div>
  <div class="jeg_post_tags"><a>tag</a></div>
</div></body></html>
"""


def test_liens_de_la_liste_sans_les_widgets(monkeypatch):
    monkeypatch.setattr(dreamjob, "fetch", lambda url: BeautifulSoup(PAGE_LISTE, "html.parser"))
    assert dreamjob.get_offer_links(1) == ["https://ex.ma/offre-1/", "https://ex.ma/offre-2/"]


def test_page_vide_fin_de_pagination(monkeypatch):
    monkeypatch.setattr(dreamjob, "fetch", lambda url: None)  # 404
    assert dreamjob.get_offer_links(99) == []


def test_parse_offre(monkeypatch):
    monkeypatch.setattr(dreamjob, "fetch", lambda url: BeautifulSoup(PAGE_OFFRE, "html.parser"))
    offre = dreamjob.parse_offer("https://ex.ma/offre-1/")

    assert offre["title"] == "ACME recrute un Data Engineer à Casablanca"
    assert offre["published_at"] == "2026-12-18T15:45:23+00:00"
    assert offre["location_raw"] == "Casablanca, Rabat"          # villes déduites des catégories
    assert "Python" in offre["description"] and "SQL" in offre["description"]
    assert "PUBLICITÉ" not in offre["description"]              # blocs de pub retirés
    assert offre["source"] == "dreamjob" and offre["url"] == "https://ex.ma/offre-1/"
