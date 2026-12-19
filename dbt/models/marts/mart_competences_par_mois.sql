-- Tendance : nombre de postes demandant chaque compétence, par mois
-- (graphique en courbes "évolution des compétences")
select
    mois_publication,
    competence,
    count(distinct posting_id) as nb_postes
from {{ ref('int_posting_competences') }}
group by 1, 2
