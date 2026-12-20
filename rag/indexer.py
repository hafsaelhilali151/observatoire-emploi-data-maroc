"""Indexation RAG : chaque poste Data/IA -> un texte descriptif -> un vecteur dans pgvector.

Incrémental : seuls les postes pas encore indexés sont vectorisés.
Lancer avec :  python -m rag.indexer
"""
from pgvector.psycopg import register_vector

from rag.embeddings import MODELE, vectoriser
from scraper.db import get_conn

NIVEAUX = {"stage": "stage", "junior": "junior (0-2 ans)", "confirme": "confirmé (3-5 ans)",
           "senior": "senior (6 ans et plus)", "non_precise": "non précisé"}


def construire_contenu(p: dict) -> str:
    """Le texte qui représente un poste : c'est lui qui est vectorisé ET montré au LLM comme source."""
    morceaux = [
        f"Poste : {p['titre']} ({p['famille']})",
        f"Entreprise : {p['entreprise'] or 'non précisée'}",
        f"Ville(s) : {', '.join(p['villes']) or 'non précisée'}",
        f"Niveau : {NIVEAUX.get(p['niveau'], p['niveau'])}",
    ]
    if p["experience_min_ans"] is not None:
        morceaux.append(f"Expérience minimum : {p['experience_min_ans']} ans")
    if p["diplome"]:
        morceaux.append(f"Diplôme : {p['diplome']}")
    morceaux.append(f"Contrat : {p['type_contrat']}")
    morceaux.append(f"Compétences : {', '.join(p['competences']) or 'non précisées'}")
    morceaux.append(f"Publiée le : {p['publie_le']}")
    return "\n".join(morceaux)


def main() -> None:
    with get_conn() as conn:
        register_vector(conn)  # permet d'envoyer des vecteurs numpy directement à Postgres
        cur = conn.execute(
            """
            select p.id, p.titre, p.famille, p.entreprise, p.villes, p.niveau, p.experience_min_ans,
                   p.diplome, p.type_contrat, p.competences, left(o.published_at, 10) as publie_le
            from enriched.job_postings p
            join raw.job_offers o on o.id = p.offer_id
            left join rag.posting_embeddings e on e.posting_id = p.id
            where p.famille <> 'Hors Data' and e.posting_id is null
            order by p.id
            """
        )
        colonnes = [c.name for c in cur.description]
        postes = [dict(zip(colonnes, r, strict=True)) for r in cur.fetchall()]
        print(f"{len(postes)} postes à indexer avec {MODELE}")
        if not postes:
            return

        contenus = [construire_contenu(p) for p in postes]
        vecteurs = vectoriser(contenus)
        with conn.cursor() as c:
            c.executemany(
                "insert into rag.posting_embeddings (posting_id, contenu, embedding, modele) "
                "values (%s, %s, %s, %s) on conflict (posting_id) do nothing",
                [(p["id"], txt, vec, MODELE) for p, txt, vec in zip(postes, contenus, vecteurs, strict=True)],
            )
        conn.commit()
        print(f"Terminé : {len(postes)} postes indexés")


if __name__ == "__main__":
    main()
