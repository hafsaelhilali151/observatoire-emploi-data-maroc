-- Répartition des postes Data/IA par ville et par mois
select
    mois_publication,
    ville,
    famille,
    niveau,
    count(distinct posting_id) as nb_postes
from {{ ref('int_posting_villes') }}
group by 1, 2, 3, 4
