-- Intermediate : 1 ligne par (poste, compétence)
-- unnest() "déplie" le tableau de compétences ; le référentiel (seed) unifie les variantes
-- ex : "PySpark", "Spark" -> "Apache Spark"
with deplie as (
    select
        p.posting_id,
        p.famille,
        p.niveau,
        p.villes,
        p.mois_publication,
        trim(c) as competence_brute
    from {{ ref('int_postings_data') }} p
    cross join lateral unnest(p.competences) as c
)

select distinct
    d.posting_id,
    d.famille,
    d.niveau,
    d.villes,
    d.mois_publication,
    coalesce(r.competence, d.competence_brute) as competence
from deplie d
left join {{ ref('referentiel_competences') }} r
    on lower(d.competence_brute) = lower(r.variante)
