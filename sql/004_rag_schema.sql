-- Couche RAG : un vecteur (embedding) par poste Data/IA, pour la recherche par similarité.
CREATE EXTENSION IF NOT EXISTS vector;
CREATE SCHEMA IF NOT EXISTS rag;

CREATE TABLE IF NOT EXISTS rag.posting_embeddings (
    posting_id  BIGINT PRIMARY KEY REFERENCES enriched.job_postings(id) ON DELETE CASCADE,
    contenu     TEXT NOT NULL,          -- le texte qui a été vectorisé (affiché au LLM comme source)
    embedding   vector(384) NOT NULL,   -- paraphrase-multilingual-MiniLM-L12-v2 -> 384 dimensions
    modele      TEXT NOT NULL,
    cree_le     TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Index HNSW : recherche approximative des plus proches voisins (rapide même avec des millions de lignes)
CREATE INDEX IF NOT EXISTS posting_embeddings_hnsw
    ON rag.posting_embeddings USING hnsw (embedding vector_cosine_ops);
