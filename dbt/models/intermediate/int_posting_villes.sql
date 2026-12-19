-- Intermediate : 1 ligne par (poste, ville). Un poste sans ville -> 'Non précisée'
select
    p.posting_id,
    p.famille,
    p.niveau,
    p.mois_publication,
    coalesce(v, 'Non précisée') as ville
from {{ ref('int_postings_data') }} p
left join lateral unnest(p.villes) as v on true
