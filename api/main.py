"""API de l'observatoire : expose les tables marts (dbt) au dashboard React.

Règle : l'API ne lit QUE le schéma analytics_marts (jamais raw/enriched).
Les calculs lourds sont faits par dbt ; l'API ne fait que filtrer et agréger.

Lancer avec :  uvicorn api.main:app --reload --port 8000
Documentation interactive :  http://localhost:8000/docs
"""
import os

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from psycopg.rows import dict_row
from pydantic import BaseModel, Field

from api import limites
from scraper.db import get_conn

app = FastAPI(title="Observatoire de l'emploi Data/IA au Maroc", version="0.1.0")

# Origines autorisées à appeler l'API : le front local (Vite, port 5173) + le site en ligne
# (variable ALLOWED_ORIGINS sur l'hébergeur, ex. https://observatoire.vercel.app)
ORIGINES = ["http://localhost:5173", "http://127.0.0.1:5173"] + [
    # le navigateur envoie l'origine sans "/" final : on le retire pour que la comparaison réussisse
    o.strip().rstrip("/") for o in os.getenv("ALLOWED_ORIGINS", "").split(",") if o.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=ORIGINES,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

MARTS = "analytics_marts"


def query(sql: str, params: dict | None = None) -> list[dict]:
    with get_conn() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, params or {})
        return cur.fetchall()


def filtres_sql(famille: str | None, niveau: str | None, ville: str | None,
                alias: str = "") -> tuple[str, dict]:
    """Construit un WHERE paramétré (jamais de concaténation de valeurs -> pas d'injection SQL).
    `alias` préfixe les colonnes (ex : "f." quand la table est aliasée dans une jointure)."""
    conditions, params = ["true"], {}
    for col, val in (("famille", famille), ("niveau", niveau), ("ville", ville)):
        if val:
            conditions.append(f"{alias}{col} = %({col})s")
            params[col] = val
    return " and ".join(conditions), params


# Paramètres de filtre communs à plusieurs routes
Famille = Query(None, description="ex : Data Engineer")
Niveau = Query(None, description="stage | junior | confirme | senior | non_precise")
Ville = Query(None, description="ex : Casablanca")


@app.get("/api/kpis")
def kpis():
    """Chiffres clés de la page d'accueil."""
    return query(f"select * from {MARTS}.mart_kpis")[0]


@app.get("/api/filtres")
def filtres():
    """Valeurs disponibles pour les listes déroulantes, triées par nombre de postes."""
    def valeurs(col: str) -> list[str]:
        rows = query(
            f"select {col} as v from {MARTS}.fct_postes group by 1 order by count(distinct posting_id) desc, 1"
        )
        return [r["v"] for r in rows]

    return {"familles": valeurs("famille"), "niveaux": valeurs("niveau"), "villes": valeurs("ville")}


@app.get("/api/competences")
def competences(famille: str | None = Famille, niveau: str | None = Niveau,
                ville: str | None = Ville, limit: int = Query(15, ge=1, le=50)):
    """Top des compétences demandées, avec la part des postes filtrés qui les demandent."""
    where, params = filtres_sql(famille, niveau, ville)
    total = query(f"select count(distinct posting_id) as n from {MARTS}.fct_postes where {where}", params)[0]["n"]
    rows = query(
        f"""
        select competence, count(distinct posting_id) as nb_postes
        from {MARTS}.fct_postes_competences
        where {where}
        group by 1 order by 2 desc, 1
        limit %(limit)s
        """,
        {**params, "limit": limit},
    )
    for r in rows:
        r["part"] = round(r["nb_postes"] / total, 3) if total else 0
    return {"total_postes": total, "competences": rows}


@app.get("/api/tendances")
def tendances(famille: str | None = Famille, niveau: str | None = Niveau,
              ville: str | None = Ville, mois: int = Query(6, ge=2, le=24),
              top: int = Query(5, ge=1, le=8)):
    """Évolution mensuelle des `top` compétences les plus demandées sur les `mois` derniers mois.

    `part` = part des postes du mois qui demandent la compétence. Contrairement au simple
    comptage, elle ne dépend pas du volume d'annonces collectées (mois partiels comparables).
    """
    where, params = filtres_sql(famille, niveau, ville)
    params.update(mois=mois, top=top)
    rows = query(
        f"""
        with dernier as (
            select max(mois_publication) as m from {MARTS}.fct_postes
        ),
        -- tous les mois de la fenêtre, même vides (sinon la courbe "saute" les mois sans offre)
        mois as (
            select generate_series(m - make_interval(months => %(mois)s - 1), m, interval '1 month')::date as mois
            from dernier
        ),
        fenetre as (
            select * from {MARTS}.fct_postes_competences
            where {where} and mois_publication >= (select min(mois) from mois)
        ),
        top_comp as (
            select competence from fenetre
            group by 1 order by count(distinct posting_id) desc, 1 limit %(top)s
        ),
        total_mois as (
            select mois_publication as mois, count(distinct posting_id) as total
            from {MARTS}.fct_postes where {where} group by 1
        )
        select m.mois, t.competence,
               count(distinct f.posting_id) as nb_postes,
               coalesce(tm.total, 0) as total_postes_mois,
               round(count(distinct f.posting_id)::numeric / nullif(tm.total, 0), 3)::float as part
        from mois m
        cross join top_comp t
        left join fenetre f on f.mois_publication = m.mois and f.competence = t.competence
        left join total_mois tm on tm.mois = m.mois
        group by m.mois, t.competence, tm.total order by 1, 2
        """,
        params,
    )
    return rows


@app.get("/api/villes")
def villes(famille: str | None = Famille, niveau: str | None = Niveau):
    """Nombre de postes par ville."""
    where, params = filtres_sql(famille, niveau, None)
    return query(
        f"""select ville, count(distinct posting_id) as nb_postes
            from {MARTS}.fct_postes where {where} group by 1 order by 2 desc, 1""",
        params,
    )


@app.get("/api/niveaux")
def niveaux(famille: str | None = Famille, ville: str | None = Ville):
    """Nombre de postes par niveau d'expérience."""
    where, params = filtres_sql(famille, None, ville)
    return query(
        f"""select niveau, count(distinct posting_id) as nb_postes
            from {MARTS}.fct_postes where {where} group by 1 order by 2 desc""",
        params,
    )


@app.get("/api/postes")
def postes(famille: str | None = Famille, niveau: str | None = Niveau,
           ville: str | None = Ville, q: str | None = Query(None, description="recherche libre"),
           limit: int = Query(20, ge=1, le=100)):
    """Dernières offres correspondant aux filtres et à la recherche (titre, entreprise, compétence)."""
    where, params = filtres_sql(famille, niveau, ville)
    if q:
        where += f"""
          and (titre ilike %(q)s or entreprise ilike %(q)s
               or posting_id in (select posting_id from {MARTS}.fct_postes_competences
                                 where competence ilike %(q)s))"""
        params["q"] = f"%{q.strip()}%"
    rows = query(
        f"""
        select posting_id, titre, entreprise, famille, niveau, experience_min_ans,
               string_agg(ville, ', ' order by ville) as villes, publie_le::date as publie_le, url
        from {MARTS}.fct_postes where {where}
        group by posting_id, titre, entreprise, famille, niveau, experience_min_ans, publie_le, url
        order by publie_le desc, posting_id
        limit %(limit)s
        """,
        {**params, "limit": limit},
    )
    # compétences de chaque poste (pour l'affichage en "badges")
    if rows:
        comp = query(
            f"""select posting_id, array_agg(distinct competence order by competence) as competences
                from {MARTS}.fct_postes_competences where posting_id = any(%(ids)s) group by 1""",
            {"ids": [r["posting_id"] for r in rows]},
        )
        par_id = {c["posting_id"]: c["competences"] for c in comp}
        for r in rows:
            r["competences"] = par_id.get(r["posting_id"], [])
    return rows


@app.get("/api/semaines")
def semaines(famille: str | None = Famille, niveau: str | None = Niveau,
             ville: str | None = Ville, nb: int = Query(12, ge=4, le=52)):
    """Nombre de postes publiés par semaine (semaines vides incluses, à 0)."""
    where, params = filtres_sql(famille, niveau, ville, alias="f.")
    params["nb"] = nb
    return query(
        f"""
        with derniere as (select date_trunc('week', max(publie_le))::date as s from {MARTS}.fct_postes),
        semaines as (
            select generate_series(s - make_interval(weeks => %(nb)s - 1), s, interval '1 week')::date as semaine
            from derniere
        )
        select s.semaine, count(distinct f.posting_id) as nb_postes
        from semaines s
        left join {MARTS}.fct_postes f
          on date_trunc('week', f.publie_le)::date = s.semaine and {where}
        group by 1 order by 1
        """,
        params,
    )


@app.get("/api/familles")
def familles(niveau: str | None = Niveau, ville: str | None = Ville,
             top: int = Query(4, ge=1, le=6)):
    """Répartition par famille de poste : les `top` premières + 'Autres familles'."""
    where, params = filtres_sql(None, niveau, ville)
    rows = query(
        f"""select famille, count(distinct posting_id) as nb_postes
            from {MARTS}.fct_postes where {where} group by 1 order by 2 desc, 1""",
        params,
    )
    tete, reste = rows[:top], rows[top:]
    if reste:
        tete.append({"famille": "Autres familles", "nb_postes": sum(r["nb_postes"] for r in reste)})
    return tete


@app.get("/api/variations")
def variations(famille: str | None = Famille, niveau: str | None = Niveau,
               ville: str | None = Ville, top: int = Query(8, ge=1, le=20)):
    """Top compétences du dernier mois et évolution de leur part vs le mois précédent (en points)."""
    where, params = filtres_sql(famille, niveau, ville)
    params["top"] = top
    return query(
        f"""
        with m as (select max(mois_publication) as courant,
                          (max(mois_publication) - interval '1 month')::date as precedent
                   from {MARTS}.fct_postes),
        totaux as (
            select mois_publication as mois, count(distinct posting_id) as total
            from {MARTS}.fct_postes, m
            where {where} and mois_publication in (m.courant, m.precedent) group by 1
        ),
        comp as (
            select mois_publication as mois, competence, count(distinct posting_id) as n
            from {MARTS}.fct_postes_competences, m
            where {where} and mois_publication in (m.courant, m.precedent) group by 1, 2
        )
        select c.competence,
               c.n as nb_postes,
               round(c.n::numeric / tc.total, 3)::float as part,
               round(coalesce(p.n, 0)::numeric / nullif(tp.total, 0), 3)::float as part_precedente,
               tc.total as total_mois
        from m
        join comp c on c.mois = m.courant
        join totaux tc on tc.mois = m.courant
        left join comp p on p.mois = m.precedent and p.competence = c.competence
        left join totaux tp on tp.mois = m.precedent
        order by c.n desc, c.competence
        limit %(top)s
        """,
        params,
    )


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=500)


@app.get("/api/chat/quota")
def chat_quota(request: Request):
    """Nombre de questions encore possibles pour ce visiteur (affiché dans le dashboard)."""
    with get_conn() as conn:
        n_visiteur, n_total = limites.compter(conn, limites.empreinte(limites.adresse_ip(request)))
    return {"restantes": limites.restantes(n_visiteur, n_total), "limite": limites.LIMITE_VISITEUR}


@app.post("/api/chat")
def chat(body: Question, request: Request):
    """Chatbot RAG : filtres par règles + chiffres dbt + offres proches (pgvector) + réponse de Claude.

    Protégé par des limites (par visiteur et pour tout le site), vérifiées AVANT l'appel payant.
    Import différé : le modèle d'embeddings (~220 Mo) n'est chargé qu'au premier appel.
    """
    visiteur = limites.empreinte(limites.adresse_ip(request))
    with get_conn() as conn:
        limites.verifier(*limites.compter(conn, visiteur))  # 429 si une limite est atteinte
        limites.enregistrer(conn, visiteur)

    from rag.chatbot import repondre

    try:
        return repondre(body.question.strip())
    except Exception as e:  # API Claude indisponible, base arrêtée...
        raise HTTPException(status_code=503, detail=f"Assistant indisponible : {type(e).__name__}") from e
