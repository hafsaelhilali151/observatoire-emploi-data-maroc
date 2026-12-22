-- Journal des questions posées au chatbot : sert à limiter les abus (chaque question coûte un appel LLM).
-- L'adresse IP n'est jamais stockée en clair : seulement une empreinte (hash salé).
CREATE SCHEMA IF NOT EXISTS api;

CREATE TABLE IF NOT EXISTS api.chat_requetes (
    id           BIGSERIAL PRIMARY KEY,
    visiteur     TEXT NOT NULL,                  -- empreinte de l'IP
    cree_le      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS chat_requetes_cree_le ON api.chat_requetes (cree_le);
