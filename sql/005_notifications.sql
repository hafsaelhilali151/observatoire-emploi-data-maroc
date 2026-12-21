-- Notifications : mémorise les postes déjà envoyés pour ne jamais envoyer deux fois la même offre.
CREATE SCHEMA IF NOT EXISTS notifications;

CREATE TABLE IF NOT EXISTS notifications.offres_envoyees (
    posting_id  BIGINT NOT NULL REFERENCES enriched.job_postings(id) ON DELETE CASCADE,
    canal       TEXT   NOT NULL,                 -- 'telegram' (d'autres canaux pourront s'ajouter)
    envoye_le   TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (posting_id, canal)
);
