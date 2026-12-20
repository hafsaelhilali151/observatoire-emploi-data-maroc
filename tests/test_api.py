"""Tests de l'API sans base de données : on remplace la fonction `query` par une fausse."""
import pytest
from fastapi.testclient import TestClient

from api import main


@pytest.fixture
def client(monkeypatch):
    appels = []

    def fausse_query(sql, params=None):
        appels.append((sql, params or {}))
        if "as n from" in sql:  # requête du total
            return [{"n": 4}]
        return [{"competence": "Python", "nb_postes": 2}, {"competence": "SQL", "nb_postes": 1}]

    monkeypatch.setattr(main, "query", fausse_query)
    c = TestClient(main.app)
    c.appels = appels
    return c


def test_competences_calcule_la_part(client):
    r = client.get("/api/competences", params={"famille": "Data Engineer", "limit": 2})
    assert r.status_code == 200
    body = r.json()
    assert body["total_postes"] == 4
    assert body["competences"][0] == {"competence": "Python", "nb_postes": 2, "part": 0.5}


def test_filtres_transmis_en_parametres_et_non_dans_le_sql(client):
    injection = "x' or 1=1 --"
    client.get("/api/competences", params={"ville": injection})
    sql, params = client.appels[-1]
    assert injection not in sql            # la valeur n'est jamais collée dans la requête
    assert params["ville"] == injection    # elle passe comme paramètre lié


def test_limite_validee(client):
    assert client.get("/api/competences", params={"limit": 500}).status_code == 422


def test_chat_question_trop_courte():
    assert TestClient(main.app).post("/api/chat", json={"question": "x"}).status_code == 422
