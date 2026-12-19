-- Table de faits : 1 ligne par (poste Data/IA, ville)
-- Grain fin -> l'API peut filtrer par famille / niveau / ville et compter
-- count(distinct posting_id) sans jamais compter deux fois un poste multi-villes.
select
    v.posting_id,
    p.offer_id,
    p.titre,
    p.entreprise,
    p.famille,
    p.niveau,
    p.experience_min_ans,
    p.type_contrat,
    v.ville,
    p.publie_le,
    p.mois_publication,
    o.url
from {{ ref('int_posting_villes') }} v
join {{ ref('int_postings_data') }} p using (posting_id)
join {{ ref('stg_job_offers') }} o on o.offer_id = p.offer_id
