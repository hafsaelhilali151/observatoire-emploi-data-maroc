"""Tests du repli RSS : quand le site refuse les pages (403), on lit le flux prévu pour les robots."""
import pytest

from extraction.extract import build_user_message
from scraper import dreamjob

FLUX = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel>
  <item>
    <title>Le CMI embauche 5 ingénieurs en data à Casablanca</title>
    <link>https://www.dreamjob.ma/emploi/cmi-data/</link>
    <pubDate>Mon, 21 Dec 2026 13:45:59 +0000</pubDate>
    <category><![CDATA[Data]]></category>
    <category><![CDATA[Offres d'Emploi à Casablanca]]></category>
    <description><![CDATA[<p>Le CMI recrute un Responsable Data Factory &#38; un Chef de Projet.</p>
      <p>L'article Le CMI embauche est apparu en premier sur Dreamjob.ma</p>]]></description>
  </item>
  <item><title>Sans lien</title><link></link></item>
</channel></rss>""".encode()


class FausseReponse:
    def __init__(self, status, contenu=b""):
        self.status_code, self.content = status, contenu

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


def test_lecture_du_flux():
    offres = dreamjob.parse_flux(FLUX)
    assert len(offres) == 1                                  # l'article sans lien est ignoré
    o = offres[0]
    assert o["url"] == "https://www.dreamjob.ma/emploi/cmi-data/"
    assert o["location_raw"] == "Casablanca"                 # ville déduite des catégories
    assert o["published_at"].startswith("2026-12-21T13:45:59")
    assert o["texte_complet"] is False                       # simple résumé
    assert "Responsable Data Factory & un Chef de Projet" in o["description"]
    assert "apparu en premier" not in o["description"]       # mention automatique retirée


def test_refus_403_signale(monkeypatch):
    monkeypatch.setattr(dreamjob.session, "get", lambda url, timeout: FausseReponse(403))
    with pytest.raises(dreamjob.AccesRefuse):
        dreamjob.fetch("https://www.dreamjob.ma/fonction/data/page/1/")


def test_completion_s_arrete_au_premier_refus(monkeypatch):
    appels = []

    class FausseConn:
        def execute(self, sql, params):
            class R:
                def fetchall(self):
                    return [("https://ex.ma/1/",), ("https://ex.ma/2/",), ("https://ex.ma/3/",)]
            return R()

        def commit(self):
            pass

    def parse_refuse(url):
        appels.append(url)
        raise dreamjob.AccesRefuse(url)

    monkeypatch.setattr(dreamjob, "parse_offer", parse_refuse)
    monkeypatch.setattr(dreamjob.time, "sleep", lambda s: None)
    assert dreamjob.completer(FausseConn()) == 0
    assert appels == ["https://ex.ma/1/"]   # on n'insiste pas après un refus


def test_llm_prevenu_qu_il_s_agit_d_un_resume():
    base = {"title": "T", "categories": "Data", "location_raw": "Rabat", "description": "résumé"}
    assert "RÉSUMÉ" in build_user_message({**base, "texte_complet": False})
    assert "RÉSUMÉ" not in build_user_message({**base, "texte_complet": True})


def test_refus_total_tolere_en_cloud(monkeypatch, capsys):
    # pages ET flux refusés : avec --tolerer-refus, la collecte s'arrête proprement (pas d'échec)
    class FausseConn:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def rollback(self): pass

    def refuse(*a, **k):
        raise dreamjob.AccesRefuse("refus")

    monkeypatch.setattr(dreamjob, "get_conn", lambda: FausseConn())
    monkeypatch.setattr(dreamjob, "collecter_pages", refuse)
    monkeypatch.setattr(dreamjob, "collecter_flux", refuse)
    dreamjob.main(3, tolerer_refus=True)
    assert "collecte ignorée" in capsys.readouterr().out
    with pytest.raises(dreamjob.AccesRefuse):   # sans l'option, l'erreur reste visible
        dreamjob.main(3, tolerer_refus=False)
