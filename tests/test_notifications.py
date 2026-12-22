"""Tests des notifications : mise en forme, dédoublonnage, découpage (sans Telegram ni base)."""
from datetime import date

from notifications import nouvelles_offres as no
from notifications.telegram import decouper


def offre(i: int, **modifs) -> dict:
    base = dict(id=i, titre=f"Data Engineer {i}", entreprise="ACME", famille="Data Engineer", niveau="junior",
                villes=["Casablanca"], competences=["Python", "SQL"], url=f"https://ex.ma/{i}/",
                publie_le="2026-12-20")
    return {**base, **modifs}


def test_message_contient_les_infos_utiles():
    msg = no.formater([offre(1)], aujourd_hui=date(2026, 12, 21))
    assert "1 nouvelle offre Data/IA" in msg and "lundi 21 déc." in msg
    assert "Data Engineer 1" in msg and "ACME" in msg and "Casablanca" in msg
    assert "Junior" in msg and "Python · SQL" in msg
    assert 'href="https://ex.ma/1/"' in msg


def test_pluriel_et_limite_d_offres():
    msg = no.formater([offre(i) for i in range(20)], aujourd_hui=date(2026, 12, 21))
    assert "20 nouvelles offres" in msg
    assert "… et 5 autres offres" in msg        # au-delà de 15, renvoi vers le dashboard
    assert "Data Engineer 16" not in msg


def test_html_echappe():
    # un titre contenant du HTML ne doit pas casser le message ni injecter de balise
    msg = no.formater([offre(1, titre="R&D <b>IA</b>", entreprise=None)], aujourd_hui=date(2026, 12, 21))
    assert "R&amp;D &lt;b&gt;IA&lt;/b&gt;" in msg
    assert "Entreprise non précisée" in msg


def test_dedoublonnage_garde_tous_les_identifiants():
    lignes = [offre(1, titre="Data Analyst"), offre(2, titre="data analyst "), offre(3, titre="Data Scientist")]
    groupes = no.dedoublonner(lignes)
    assert len(groupes) == 2
    assert groupes[0]["ids"] == [1, 2]   # le doublon sera aussi marqué comme envoyé


def test_decoupage_des_longs_messages():
    texte = "\n\n".join(f"bloc {i} " + "x" * 300 for i in range(40))
    morceaux = decouper(texte, limite=1000)
    assert all(len(m) <= 1000 for m in morceaux)
    assert "".join(morceaux).count("bloc") == 40   # aucun bloc perdu


def test_filtres_par_defaut(monkeypatch):
    monkeypatch.delenv("NOTIF_NIVEAUX", raising=False)
    monkeypatch.setenv("NOTIF_VILLES", "Casablanca, Rabat")
    f = no.filtres()
    assert f["niveaux"] == ["stage", "junior", "non_precise"]
    assert f["villes"] == ["Casablanca", "Rabat"]
    assert f["familles"] == []


def test_identifiants_nettoyes(monkeypatch):
    # cas réel : un secret GitHub collé avec deux retours à la ligne à la fin
    from scraper.db import env
    monkeypatch.setenv("POSTGRES_HOST", "ep-exemple.neon.tech\n\n")
    assert env("POSTGRES_HOST") == "ep-exemple.neon.tech"
