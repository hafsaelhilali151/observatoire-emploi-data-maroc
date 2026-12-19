-- Couche ENRICHED : résultat de l'extraction LLM, validé par Pydantic.
-- 1 article brut (raw.job_offers) -> N postes (enriched.job_postings)
CREATE SCHEMA IF NOT EXISTS enriched;

CREATE TABLE IF NOT EXISTS enriched.job_postings (
    id                  BIGSERIAL PRIMARY KEY,
    offer_id            BIGINT NOT NULL REFERENCES raw.job_offers(id) ON DELETE CASCADE,
    poste_index         INT NOT NULL,          -- position du poste dans l'article (0, 1, 2...)
    titre               TEXT NOT NULL,
    famille             TEXT NOT NULL,
    entreprise          TEXT,
    villes              TEXT[] NOT NULL DEFAULT '{}',
    niveau              TEXT NOT NULL,
    experience_min_ans  INT,
    experience_max_ans  INT,
    diplome             TEXT,
    type_contrat        TEXT NOT NULL,
    competences         TEXT[] NOT NULL DEFAULT '{}',
    UNIQUE (offer_id, poste_index)
);

-- Journal d'extraction : permet le traitement INCRÉMENTAL
-- (on n'appelle le LLM que pour les articles absents de ce journal -> coût maîtrisé)
CREATE TABLE IF NOT EXISTS enriched.extraction_log (
    offer_id       BIGINT PRIMARY KEY REFERENCES raw.job_offers(id) ON DELETE CASCADE,
    status         TEXT NOT NULL CHECK (status IN ('ok', 'error')),
    error_message  TEXT,
    model          TEXT NOT NULL,
    input_tokens   INT,
    output_tokens  INT,
    extracted_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
