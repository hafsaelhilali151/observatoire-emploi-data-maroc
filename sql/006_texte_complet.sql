-- Migration 006 : une annonce peut venir du flux RSS (résumé seulement) ou de la page complète.
-- false = résumé RSS, à compléter plus tard depuis une connexion autorisée par le site.
ALTER TABLE raw.job_offers ADD COLUMN IF NOT EXISTS texte_complet BOOLEAN NOT NULL DEFAULT true;
