"""Tests de la partie déterministe du RAG : détection des filtres et texte indexé (sans base ni LLM)."""
import pytest

from rag import chatbot
from rag.indexer import construire_contenu


@pytest.fixture(autouse=True)
def villes(monkeypatch):
    # évite d'interroger la base : liste de villes figée pour les tests
    monkeypatch.setattr(chatbot, "villes_connues", lambda: ["Casablanca", "Rabat", "Fès", "Tanger"])


@pytest.mark.parametrize("question, attendu", [
    ("Quelles compétences pour un Data Engineer junior à Casablanca ?",
     {"famille": "Data Engineer", "niveau": "junior", "ville": "Casablanca"}),
    ("Je cherche un stage PFE en data science à Rabat",
     {"famille": "Data Scientist", "niveau": "stage", "ville": "Rabat"}),
    ("ingénieur IA à Fès",                       # accents ignorés : « Fès » == « fes »
     {"famille": "AI Engineer", "niveau": None, "ville": "Fès"}),
    ("Power BI ou Tableau ?",
     {"famille": None, "niveau": None, "ville": None}),
])
def test_detection_des_filtres(question, attendu):
    assert chatbot.detecter_filtres(question) == attendu


def test_pas_de_faux_positif_sur_un_mot_partiel():
    # « seniorité » ne doit pas déclencher le niveau senior, ni « Rabattre » la ville Rabat
    assert chatbot.detecter_filtres("parlons de seniorité et de rabattre les coûts") == \
        {"famille": None, "niveau": None, "ville": None}


def test_where_sql_parametre():
    where, params = chatbot.where_sql({"famille": "Data Engineer", "niveau": None, "ville": "Rabat"}, alias="f.")
    assert where == "true and f.famille = %(famille)s and f.ville = %(ville)s"
    assert params == {"famille": "Data Engineer", "ville": "Rabat"}   # valeurs jamais concaténées au SQL


def test_contenu_indexe():
    texte = construire_contenu({
        "titre": "Data Analyst", "famille": "Data Analyst", "entreprise": None, "villes": ["Rabat"],
        "niveau": "junior", "experience_min_ans": 1, "diplome": None, "type_contrat": "CDI",
        "competences": ["SQL", "Power BI"], "publie_le": "2026-12-01",
    })
    assert "Poste : Data Analyst (Data Analyst)" in texte
    assert "Entreprise : non précisée" in texte
    assert "Niveau : junior (0-2 ans)" in texte
    assert "Compétences : SQL, Power BI" in texte
    assert "Diplôme" not in texte   # champ vide -> ligne omise


def test_mode_texte_sans_modele_d_embeddings(monkeypatch):
    # hébergement à 512 Mo : en mode « texte », le modèle d'embeddings ne doit jamais être chargé
    appels = []
    monkeypatch.setattr(chatbot, "MODE_RECHERCHE", "texte")
    monkeypatch.setattr(chatbot, "rechercher_texte", lambda q, f, k: appels.append("texte") or [])
    monkeypatch.setattr(chatbot, "rechercher_vecteurs", lambda q, f, k: appels.append("vecteurs") or [])
    chatbot.rechercher("Quels outils pour un Data Analyst ?", {})
    assert appels == ["texte"]
