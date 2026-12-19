-- Table de faits : 1 ligne par (poste Data/IA, ville, compétence normalisée)
-- Alimente le top des compétences, les tendances et le chatbot, avec tous les filtres.
select distinct
    c.posting_id,
    c.famille,
    c.niveau,
    coalesce(v, 'Non précisée') as ville,
    c.mois_publication,
    c.competence
from {{ ref('int_posting_competences') }} c
left join lateral unnest(c.villes) as v on true
