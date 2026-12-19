-- Compétences par famille x niveau x ville : alimente les FILTRES du dashboard
-- et le chatbot ("compétences pour un Data Engineer junior à Casablanca")
with par_ville as (
    select c.posting_id, c.famille, c.niveau, c.competence, coalesce(v, 'Non précisée') as ville
    from {{ ref('int_posting_competences') }} c
    left join lateral unnest(c.villes) as v on true
)

select
    famille,
    niveau,
    ville,
    competence,
    count(distinct posting_id) as nb_postes
from par_ville
group by 1, 2, 3, 4
