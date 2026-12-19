"""API de l'observatoire : expose les tables marts (dbt) au dashboard React.

Règle : l'API ne lit QUE le schéma analytics_marts (jamais raw/enriched).
Les calculs lourds sont faits par dbt ; l'API ne fait que filtrer et agréger.

Lancer avec :  uvicorn api.main:app --reload --port 8000
Documentation interactive :  http://localhost:8000/docs
"""
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from psycopg.rows import dict_row

from scraper.db import get_conn

app = FastAPI(title="Observatoire de l'emploi Data/IA au Maroc", version="0.1.0")

# Autorise le front React (Vite tourne sur le port 5173) à appeler l'API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET"],
    allow_headers=["*"],
)

MARTS = "analytics_marts"


def query(sql: str, params: dict | None = None) -> list[dict]:
    with get_conn() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, params or {})
        return cur.fetchall()


def filtres_sql(famille: str | None, niveau: str | None, ville: str | None) -> tuple[str, dict]:
    """Construit un WHERE paramétré (jamais de concaténation de valeurs -> pas d'injection SQL)."""
    conditions, params = ["true"], {}
    for col, val in (("famille", famille), ("niveau", niveau), ("ville", ville)):
        if val:
            conditions.append(f"{col} = %({col})s")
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
           ville: str | None = Ville, limit: int = Query(20, ge=1, le=100)):
    """Dernières offres correspondant aux filtres (avec lien vers l'annonce)."""
    where, params = filtres_sql(famille, niveau, ville)
    return query(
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
