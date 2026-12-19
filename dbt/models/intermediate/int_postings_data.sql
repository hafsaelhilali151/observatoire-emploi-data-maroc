-- Intermediate : uniquement les postes Data/IA, dans la fenêtre d'analyse
select *
from {{ ref('stg_job_postings') }}
where est_poste_data
  and publie_le >= current_date - interval '{{ var("mois_historique") }} months'
