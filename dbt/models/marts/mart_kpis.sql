-- Chiffres clés de la page d'accueil (1 seule ligne)
with postes as (
    select * from {{ ref('int_postings_data') }}
),

dernier_mois as (
    select max(mois_publication) as mois from postes
),

top_competence as (
    select c.competence, count(distinct c.posting_id) as nb
    from {{ ref('int_posting_competences') }} c, dernier_mois d
    where c.mois_publication = d.mois
    group by 1
    order by nb desc, competence
    limit 1
),

top_ville as (
    select ville, count(distinct posting_id) as nb
    from {{ ref('int_posting_villes') }}
    where ville <> 'Non précisée'
    group by 1
    order by nb desc, ville
    limit 1
)

select
    (select count(*) from postes)                                   as nb_postes_data,
    (select count(distinct offer_id) from postes)                   as nb_annonces,
    (select count(*) from postes p, dernier_mois d
      where p.mois_publication = d.mois)                            as nb_postes_dernier_mois,
    (select mois from dernier_mois)                                 as dernier_mois,
    (select competence from top_competence)                         as competence_du_mois,
    (select ville from top_ville)                                   as ville_principale,
    now()                                                           as calcule_le
