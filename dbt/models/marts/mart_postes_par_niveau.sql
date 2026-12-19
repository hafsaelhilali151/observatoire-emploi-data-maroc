-- Répartition des postes Data/IA par famille et niveau
select
    famille,
    niveau,
    count(*)                              as nb_postes,
    round(avg(experience_min_ans), 1)     as experience_moyenne_ans
from {{ ref('int_postings_data') }}
group by 1, 2
