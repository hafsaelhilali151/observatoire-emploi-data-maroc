"""Tests du contrat Pydantic : ce que le LLM renvoie doit être refusé s'il est incohérent."""
import pytest
from pydantic import ValidationError

from extraction.schemas import ExtractionArticle, Poste


def poste(**modifs) -> dict:
    base = dict(
        titre="Data Engineer", famille="Data Engineer", entreprise="ACME", villes=["Casablanca"],
        niveau="non_precise", experience_min_ans=None, experience_max_ans=None, diplome="Bac+5",
        type_contrat="CDI", competences=["Python", "SQL"],
    )
    return {**base, **modifs}


def test_poste_valide():
    p = Poste(**poste())
    assert p.famille == "Data Engineer"


@pytest.mark.parametrize("champ, valeur", [
    ("famille", "Data Wizard"),        # hors liste fermée
    ("niveau", "expert"),              # hors liste fermée
    ("type_contrat", "intérim"),       # hors liste fermée
    ("experience_min_ans", -1),        # négatif
    ("experience_min_ans", 45),        # absurde
])
def test_valeurs_refusees(champ, valeur):
    with pytest.raises(ValidationError):
        Poste(**poste(**{champ: valeur}))


def test_experience_max_inferieure_au_min_refusee():
    with pytest.raises(ValidationError):
        Poste(**poste(experience_min_ans=5, experience_max_ans=2))


def test_listes_nettoyees_sans_doublons_ni_vides():
    p = Poste(**poste(villes=[" Casablanca", "casablanca", ""], competences=["Python", "python ", "SQL"]))
    assert p.villes == ["Casablanca"]
    assert p.competences == ["Python", "SQL"]


@pytest.mark.parametrize("xp, attendu", [(0, "junior"), (2, "junior"), (3, "confirme"), (5, "confirme"), (6, "senior")])
def test_niveau_calcule_depuis_experience(xp, attendu):
    # même si le LLM a écrit autre chose, la règle fixe l'emporte
    assert Poste(**poste(niveau="senior" if attendu != "senior" else "junior", experience_min_ans=xp)).niveau == attendu


def test_stage_reste_stage_meme_avec_experience():
    assert Poste(**poste(niveau="stage", experience_min_ans=1)).niveau == "stage"


def test_niveau_du_llm_garde_sans_chiffre():
    assert Poste(**poste(niveau="senior", experience_min_ans=None)).niveau == "senior"


def test_article_multi_postes():
    article = ExtractionArticle.model_validate({"postes": [poste(), poste(titre="Juriste", famille="Hors Data")]})
    assert len(article.postes) == 2


def test_json_tronque_refuse():
    # cas réel rencontré : réponse coupée par la limite de tokens
    with pytest.raises(ValidationError):
        ExtractionArticle.model_validate_json('{"postes":[{"titre":"Data')
