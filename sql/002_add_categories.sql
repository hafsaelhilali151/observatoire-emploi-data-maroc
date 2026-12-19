-- Migration 002 : les catégories du site (fonction, secteur, ville...) aident le LLM en phase 2
ALTER TABLE raw.job_offers ADD COLUMN IF NOT EXISTS categories TEXT;
