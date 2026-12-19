"""Contrat de données : ce que le LLM DOIT renvoyer pour chaque article.

Règle d'or : on ne fait jamais confiance à la sortie d'un LLM.
Pydantic vérifie les types, les valeurs autorisées et la cohérence.
Si la validation échoue, l'offre est marquée en erreur (pas de donnée fausse en base).
"""
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

# Valeurs fermées (enum) : le LLM ne peut pas inventer de nouvelle catégorie
FamillePoste = Literal[
    "Data Engineer",
    "Data Scientist",
    "Data Analyst",
    "BI Developer",
    "ML Engineer",
    "AI Engineer",
    "MLOps / DataOps",
    "Data Architect",
    "Big Data Developer",
    "Data Manager / Gouvernance",
    "Autre Data",
    "Hors Data",  # ex : le juriste dans un article qui contient aussi un poste data
]
Niveau = Literal["stage", "junior", "confirme", "senior", "non_precise"]
TypeContrat = Literal["CDI", "CDD", "stage", "freelance", "anapec", "non_precise"]


class Poste(BaseModel):
    """Un poste précis. Un article Dreamjob peut en contenir plusieurs."""

    titre: str = Field(description="Intitulé du poste tel qu'écrit dans l'offre")
    famille: FamillePoste = Field(description="Catégorie normalisée du poste")
    entreprise: str | None = Field(description="Nom de l'entreprise qui recrute")
    villes: list[str] = Field(description="Villes du Maroc, nom officiel en français (ex: Casablanca)")
    niveau: Niveau = Field(
        description="stage ; junior = 0-2 ans ; confirme = 3-5 ans ; senior = 6 ans et plus"
    )
    experience_min_ans: int | None = Field(ge=0, le=30, description="Années d'expérience minimum demandées")
    experience_max_ans: int | None = Field(ge=0, le=40, description="Années d'expérience maximum, si indiqué")
    diplome: str | None = Field(description="Niveau de diplôme, ex: 'Bac+5'")
    type_contrat: TypeContrat
    competences: list[str] = Field(
        description="Compétences TECHNIQUES uniquement (outils, langages, méthodes), "
        "nom canonique : 'Python', 'SQL', 'Power BI', 'Apache Spark', 'Azure'..."
    )

    @field_validator("competences", "villes")
    @classmethod
    def nettoyer_liste(cls, valeurs: list[str]) -> list[str]:
        """Supprime espaces, éléments vides et doublons (sans tenir compte de la casse)."""
        vus, resultat = set(), []
        for v in (x.strip() for x in valeurs):
            if v and v.lower() not in vus:
                vus.add(v.lower())
                resultat.append(v)
        return resultat

    @model_validator(mode="after")
    def experience_coherente(self) -> "Poste":
        if (
            self.experience_min_ans is not None
            and self.experience_max_ans is not None
            and self.experience_max_ans < self.experience_min_ans
        ):
            raise ValueError("experience_max_ans < experience_min_ans")
        return self

    @model_validator(mode="after")
    def niveau_depuis_experience(self) -> "Poste":
        """Règle déterministe : si l'expérience est chiffrée, c'est le CODE qui fixe le niveau.
        Le LLM ne décide du niveau que lorsqu'il n'y a pas de chiffre (ex: 'stage', 'senior' dans le titre)."""
        xp = self.experience_min_ans
        if xp is not None and self.niveau != "stage":
            self.niveau = "junior" if xp <= 2 else "confirme" if xp <= 5 else "senior"
        return self


class ExtractionArticle(BaseModel):
    """Réponse complète du LLM pour un article."""

    postes: list[Poste] = Field(description="Tous les postes décrits dans l'article")
