"""Tests des limites du chatbot public (aucun appel à Claude ni à la base)."""
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from api import limites, main


def test_sous_les_limites_ok():
    limites.verifier(limites.LIMITE_VISITEUR - 1, limites.LIMITE_JOUR - 1)  # ne lève rien


@pytest.mark.parametrize("n_visiteur, n_total", [
    (limites.LIMITE_VISITEUR, 0),       # ce visiteur a épuisé son quota
    (0, limites.LIMITE_JOUR),           # le site entier a épuisé le sien
])
def test_limites_atteintes(n_visiteur, n_total):
    with pytest.raises(HTTPException) as e:
        limites.verifier(n_visiteur, n_total)
    assert e.value.status_code == 429


def test_empreinte_ne_contient_pas_l_ip():
    e = limites.empreinte("196.200.1.2")
    assert e == limites.empreinte("196.200.1.2")      # stable : même visiteur, même empreinte
    assert "196.200" not in e and len(e) == 32        # l'IP n'apparaît jamais en clair


def test_restantes():
    assert limites.restantes(2, 10) == limites.LIMITE_VISITEUR - 2
    assert limites.restantes(0, limites.LIMITE_JOUR) == 0


class FausseConn:
    def __enter__(self): return self
    def __exit__(self, *a): return False


def test_chat_refuse_avant_tout_appel_llm(monkeypatch):
    monkeypatch.setattr(main, "get_conn", lambda: FausseConn())
    monkeypatch.setattr(limites, "compter", lambda conn, v: (limites.LIMITE_VISITEUR, 0))
    appel_llm = []
    monkeypatch.setattr("rag.chatbot.repondre", lambda q: appel_llm.append(q))
    r = TestClient(main.app).post("/api/chat", json={"question": "Quelles compétences en data ?"},
                                  headers={"x-forwarded-for": "196.200.1.2"})
    assert r.status_code == 429
    assert appel_llm == []   # le quota est vérifié AVANT l'appel payant


def test_ip_reelle_derriere_le_proxy():
    class Req:
        headers = {"x-forwarded-for": "196.200.1.2, 10.0.0.1"}
        client = None
    assert limites.adresse_ip(Req()) == "196.200.1.2"
