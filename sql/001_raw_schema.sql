-- Couche RAW : les offres telles qu'elles arrivent des sites, sans nettoyage (principe ELT)
CREATE SCHEMA IF NOT EXISTS raw;

CREATE TABLE IF NOT EXISTS raw.job_offers (
    id            BIGSERIAL PRIMARY KEY,
    source        TEXT NOT NULL,              -- 'rekrute', 'emploi_ma'...
    url           TEXT NOT NULL UNIQUE,       -- clé de déduplication (idempotence)
    title         TEXT,
    company       TEXT,
    location_raw  TEXT,                       -- ville telle qu'écrite sur le site
    description   TEXT,                       -- texte complet -> envoyé au LLM en phase 2
    published_at  TEXT,                       -- brut, nettoyé plus tard avec dbt
    scraped_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
