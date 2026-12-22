"""Chatbot RAG hybride de l'observatoire.

Pour une question comme « Quelles compétences pour un Data Engineer junior à Casablanca ? » :
1. FILTRES   : on détecte poste / niveau / ville par des règles (rapide, gratuit, sans erreur de LLM)
2. CHIFFRES  : on calcule les compétences les plus demandées avec ces filtres (tables dbt)
3. EXEMPLES  : on cherche les offres les plus proches du sens de la question (pgvector), avec les filtres
4. RÉPONSE   : Claude rédige à partir de ces chiffres et de ces offres UNIQUEMENT, en citant [1], [2]...

Pourquoi hybride : un RAG « pur » sait trouver des exemples mais compte mal. Les chiffres viennent du SQL.
"""
import os
import re
import unicodedata
from functools import lru_cache

from langchain_anthropic import ChatAnthropic
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from scraper.db import get_conn

MODELE_LLM = "claude-opus-5-5"
NB_SOURCES = 6
MARTS = "analytics_marts"


# ---------- 1. Détection des filtres par règles ----------

def normaliser(texte: str) -> str:
    """minuscules, sans accents : « Fès » -> « fes », « Confirmé » -> « confirme »"""
    return unicodedata.normalize("NFKD", texte.lower()).encode("ascii", "ignore").decode()


SYNONYMES_FAMILLE = {
    "Data Engineer": ["data engineer", "ingenieur data", "ingenieur de donnees", "data engineering"],
    "Data Scientist": ["data scientist", "data science", "scientifique des donnees"],
    "Data Analyst": ["data analyst", "analyste de donnees", "analyste data", "data analyste"],
    "BI Developer": ["bi developer", "developpeur bi", "business intelligence", "power bi developer"],
    "ML Engineer": ["ml engineer", "machine learning engineer", "ingenieur machine learning"],
    "AI Engineer": ["ai engineer", "ingenieur ia", "ingenieur en ia", "ia engineer", "llm engineer"],
    "MLOps / DataOps": ["mlops", "dataops", "llmops"],
    "Data Architect": ["data architect", "architecte data", "architecte de donnees"],
}
SYNONYMES_NIVEAU = {
    "stage": ["stage", "stagiaire", "pfe", "alternance"],
    "junior": ["junior", "debutant", "jeune diplome", "premier emploi"],
    "confirme": ["confirme", "intermediaire"],
    "senior": ["senior", "expert", "experimente", "lead"],
}


@lru_cache(maxsize=1)
def villes_connues() -> list[str]:
    with get_conn() as conn:
        rows = conn.execute(f"select distinct ville from {MARTS}.fct_postes where ville <> 'Non précisée'").fetchall()
    return [r[0] for r in rows]


def detecter_filtres(question: str) -> dict:
    q = f" {normaliser(question)} "
    trouve = lambda synonymes: any(re.search(rf"\b{re.escape(s)}\b", q) for s in synonymes)  # noqa: E731
    return {
        "famille": next((f for f, syn in SYNONYMES_FAMILLE.items() if trouve(syn)), None),
        "niveau": next((n for n, syn in SYNONYMES_NIVEAU.items() if trouve(syn)), None),
        "ville": next((v for v in villes_connues() if trouve([normaliser(v)])), None),
    }


def where_sql(filtres: dict, alias: str = "") -> tuple[str, dict]:
    conds, params = ["true"], {}
    for col in ("famille", "niveau", "ville"):
        if filtres.get(col):
            conds.append(f"{alias}{col} = %({col})s")
            params[col] = filtres[col]
    return " and ".join(conds), params


# ---------- 2. Chiffres (tables dbt) ----------

def statistiques(filtres: dict) -> dict:
    where, params = where_sql(filtres)
    with get_conn() as conn:
        total = conn.execute(
            f"select count(distinct posting_id) from {MARTS}.fct_postes where {where}", params
        ).fetchone()[0]
        top = conn.execute(
            f"""select competence, count(distinct posting_id) from {MARTS}.fct_postes_competences
                where {where} group by 1 order by 2 desc, 1 limit 12""",
            params,
        ).fetchall()
        # Répartitions : indispensables pour les questions d'orientation ("quel métier recrute le plus ?")
        familles = conn.execute(
            f"""select famille, count(distinct posting_id) from {MARTS}.fct_postes
                where {where} group by 1 order by 2 desc, 1""",
            params,
        ).fetchall()
        niveaux = conn.execute(
            f"""select niveau, count(distinct posting_id) from {MARTS}.fct_postes
                where {where} group by 1 order by 2 desc, 1""",
            params,
        ).fetchall()
    return {
        "total": total,
        "competences": [{"competence": c, "nb": n} for c, n in top],
        "familles": [{"famille": f, "nb": n} for f, n in familles],
        "niveaux": [{"niveau": v, "nb": n} for v, n in niveaux],
    }


NIVEAUX_LIBELLES = {"stage": "stage", "junior": "junior (0-2 ans)", "confirme": "confirmé (3-5 ans)",
                    "senior": "senior (6 ans et +)", "non_precise": "niveau non précisé dans l'annonce"}


# ---------- 3. Exemples (recherche vectorielle ou plein texte + filtres) ----------

# "vecteurs" (par défaut) : similarité de sens via pgvector, modèle d'embeddings local (~440 Mo de RAM).
# "texte" : recherche plein texte de PostgreSQL en français, sans modèle -> tient dans un hébergement
#           gratuit à 512 Mo (Render). Les filtres, les chiffres SQL et la rédaction par Claude ne changent pas.
MODE_RECHERCHE = os.getenv("RAG_RECHERCHE", "vecteurs").strip().lower()


def rechercher(question: str, filtres: dict, k: int = NB_SOURCES) -> list[dict]:
    if MODE_RECHERCHE == "texte":
        return rechercher_texte(question, filtres, k)
    return rechercher_vecteurs(question, filtres, k)


def rechercher_texte(question: str, filtres: dict, k: int) -> list[dict]:
    """Plein texte : les mots de la question (racinisés en français) sont cherchés dans les fiches des postes.
    Les mots sont reliés par OU (« outil | data | analyst ») puis classés par pertinence (ts_rank)."""
    where, params = where_sql(filtres, alias="f.")
    with get_conn() as conn:
        rows = conn.execute(
            f"""
            with q as (
                select nullif(replace(plainto_tsquery('french', %(q)s)::text, '&', '|'), '')::tsquery as requete
            ),
            candidats as (
                select distinct on (e.contenu)
                       e.contenu, f.titre, f.entreprise, f.url, f.publie_le::date as publie_le,
                       1 - least(ts_rank(to_tsvector('french', e.contenu), q.requete) * 10, 1) as distance
                from rag.posting_embeddings e
                join {MARTS}.fct_postes f on f.posting_id = e.posting_id
                cross join q
                where {where}
                  and (q.requete is null or to_tsvector('french', e.contenu) @@ q.requete)
                order by e.contenu, distance
            )
            select * from candidats order by distance, publie_le desc limit %(k)s
            """,
            {**params, "q": question, "k": k},
        ).fetchall()
    cols = ["contenu", "titre", "entreprise", "url", "publie_le", "distance"]
    return [dict(zip(cols, r, strict=True)) for r in rows]


def rechercher_vecteurs(question: str, filtres: dict, k: int) -> list[dict]:
    # imports différés : le modèle d'embeddings n'est chargé que si ce mode est utilisé
    from pgvector.psycopg import register_vector

    from rag.embeddings import vectoriser

    vecteur = vectoriser([question])[0]
    where, params = where_sql(filtres, alias="f.")
    with get_conn() as conn:
        register_vector(conn)
        rows = conn.execute(
            f"""
            with candidats as (
                select distinct on (e.contenu)            -- une même offre publiée 2 fois -> 1 seule source
                       e.contenu, f.titre, f.entreprise, f.url, f.publie_le::date as publie_le,
                       e.embedding <=> %(v)s as distance
                from rag.posting_embeddings e
                join {MARTS}.fct_postes f on f.posting_id = e.posting_id
                where {where}
                order by e.contenu, distance
            )
            select * from candidats order by distance limit %(k)s
            """,
            {**params, "v": vecteur, "k": k},
        ).fetchall()
    cols = ["contenu", "titre", "entreprise", "url", "publie_le", "distance"]
    return [dict(zip(cols, r, strict=True)) for r in rows]


def rechercher_avec_repli(question: str, filtres: dict) -> tuple[list[dict], dict]:
    """Si les filtres sont trop stricts (< 3 offres), on les relâche : niveau, puis ville."""
    actifs = dict(filtres)
    sources = rechercher(question, actifs)
    for cle in ("niveau", "ville"):
        if len(sources) >= 3 or not actifs.get(cle):
            break
        actifs[cle] = None
        sources = rechercher(question, actifs)
    return sources, actifs


# ---------- 4. Réponse rédigée par Claude (chaîne LangChain) ----------

PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "Tu es l'assistant carrière d'un observatoire de l'emploi Data/IA au Maroc. "
     "Tu réponds en français, de façon concrète et structurée (paragraphe court + liste à puces). "
     "Tu t'appuies UNIQUEMENT sur les CHIFFRES et les OFFRES fournis ci-dessous : n'invente aucune "
     "compétence, entreprise ou chiffre. Quand tu t'appuies sur une offre, cite-la avec son numéro [1], [2]... "
     "Si l'échantillon est petit (moins de 10 postes), dis-le clairement. "
     "Les salaires ne sont pas disponibles dans les données : ne donne jamais de montant. "
     "Si les données ne permettent pas de répondre, dis-le."),
    ("human",
     "Question : {question}\n\n"
     "Filtres appliqués : {filtres}\n"
     "{note_repli}\n"
     "CHIFFRES (offres Data/IA des 24 derniers mois) : {total} postes correspondent.\n"
     "Répartition par métier (nombre de postes) :\n{familles}\n"
     "Répartition par niveau d'expérience (nombre de postes) :\n{niveaux}\n"
     "Compétences les plus demandées (nombre de postes) :\n{competences}\n\n"
     "OFFRES LES PLUS PERTINENTES :\n{offres}"),
])


@lru_cache(maxsize=1)
def chaine():
    llm = ChatAnthropic(
        model=MODELE_LLM,
        max_tokens=4000,
        output_config={"effort": "low"},  # réponse courte et factuelle : pas besoin de réfléchir longtemps
    )
    return PROMPT | llm | StrOutputParser()


def libelle_filtres(f: dict) -> str:
    morceaux = [f"poste = {f['famille']}" if f.get("famille") else None,
                f"niveau = {f['niveau']}" if f.get("niveau") else None,
                f"ville = {f['ville']}" if f.get("ville") else None]
    return ", ".join(m for m in morceaux if m) or "aucun (tout le marché)"


def repondre(question: str) -> dict:
    filtres = detecter_filtres(question)
    stats = statistiques(filtres)
    sources, filtres_sources = rechercher_avec_repli(question, filtres)
    releches = [k for k in filtres if filtres[k] and not filtres_sources[k]]

    reponse = chaine().invoke({
        "question": question,
        "filtres": libelle_filtres(filtres),
        "note_repli": (f"Attention : trop peu d'offres avec tous les filtres, les exemples ont été cherchés "
                       f"sans le filtre {' ni '.join(releches)}.") if releches else "",
        "total": stats["total"],
        "competences": "\n".join(f"- {c['competence']} : {c['nb']}" for c in stats["competences"]) or "- aucune",
        "familles": "\n".join(f"- {f['famille']} : {f['nb']}" for f in stats["familles"]) or "- aucune",
        "niveaux": "\n".join(f"- {NIVEAUX_LIBELLES.get(n['niveau'], n['niveau'])} : {n['nb']}"
                             for n in stats["niveaux"]) or "- aucun",
        "offres": "\n\n".join(f"[{i}] {s['contenu']}" for i, s in enumerate(sources, 1)) or "aucune",
    })
    return {
        "question": question,
        "reponse": reponse,
        "filtres": filtres,
        "filtres_releches": releches,
        "statistiques": stats,
        "mode_recherche": MODE_RECHERCHE,
        "sources": [{"numero": i, "titre": s["titre"], "entreprise": s["entreprise"], "url": s["url"],
                     "publie_le": str(s["publie_le"]), "similarite": round(1 - float(s["distance"]), 2)}
                    for i, s in enumerate(sources, 1)],
    }


if __name__ == "__main__":
    import sys

    resultat = repondre(" ".join(sys.argv[1:]) or "Quelles compétences pour un Data Engineer junior à Casablanca ?")
    print("Filtres :", resultat["filtres"], "| relâchés :", resultat["filtres_releches"])
    print(resultat["reponse"])
    for s in resultat["sources"]:
        print(f"[{s['numero']}] {s['titre']} - {s['entreprise']} ({s['similarite']}) {s['url']}")
