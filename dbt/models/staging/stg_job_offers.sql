-- Staging : nettoyage et typage des articles bruts (pas de logique métier ici)
select
    id                                          as offer_id,
    source,
    url,
    title                                       as titre_article,
    published_at::timestamptz                   as publie_le,
    date_trunc('month', published_at::timestamptz)::date as mois_publication,
    scraped_at                                  as collecte_le
from {{ source('raw', 'job_offers') }}
where published_at is not null
