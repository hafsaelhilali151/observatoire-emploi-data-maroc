-- Staging : les postes extraits par le LLM, avec la date de l'article
select
    p.id                    as posting_id,
    p.offer_id,
    p.titre,
    p.famille,
    p.famille <> 'Hors Data' as est_poste_data,
    p.entreprise,
    p.villes,
    p.niveau,
    p.experience_min_ans,
    p.experience_max_ans,
    p.diplome,
    p.type_contrat,
    p.competences,
    o.publie_le,
    o.mois_publication,
    o.source
from {{ source('enriched', 'job_postings') }} p
join {{ ref('stg_job_offers') }} o using (offer_id)
