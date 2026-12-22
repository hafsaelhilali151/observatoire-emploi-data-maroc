"""Extraction LLM : raw.job_offers (texte brut) -> enriched.job_postings (JSON validé).

Fonctionnement :
1. On prend les articles pas encore traités (absents de enriched.extraction_log).
2. Claude lit l'article et renvoie un JSON qui respecte le schéma Pydantic
   (sorties structurées : le SDK envoie le schéma et valide la réponse).
3. Si c'est valide : 1 ligne par poste dans enriched.job_postings.
   Sinon : l'article est marqué 'error' dans le journal, sans donnée fausse en base.

Lancer avec :  python -m extraction.extract --limit 5
"""
import argparse

import anthropic

from extraction.schemas import ExtractionArticle
from scraper.db import env, get_conn  # charge aussi le .env (ANTHROPIC_API_KEY)

MODEL = "claude-haiku-5-5"  # rapide et peu coûteux, suffisant pour de l'extraction

SYSTEM_PROMPT = """Tu es un assistant d'extraction de données pour un observatoire de l'emploi Data/IA au Maroc.
On te donne une annonce publiée sur un site d'emploi marocain. Une annonce peut décrire PLUSIEURS postes.

Règles :
- Crée une entrée par poste distinct décrit dans l'annonce.
- famille : la catégorie du MÉTIER, pas de l'entreprise ni de l'annonce.
  * "Hors Data" pour tout poste dont le cœur n'est pas la donnée ou l'IA, même s'il est informatique :
    juriste, finance, commercial, chef de projet SI, développeur web/logiciel, embarqué, réseau,
    support IT, consultant ERP/SAP fonctionnel (FI, CO, SD, MM...).
  * "BI Developer" : reporting, Power BI, Tableau, SAP BW, entrepôts de données.
  * "Autre Data" : uniquement un poste clairement centré sur la donnée ou l'IA qui n'entre dans aucune
    autre catégorie (ex : stage "Data et IA" sans plus de précision).
- niveau : déduis-le de l'expérience demandée (stage ; junior 0-2 ans ; confirme 3-5 ans ; senior 6 ans et plus).
  Utilise "non_precise" si rien ne permet de le déduire.
- experience_min_ans / experience_max_ans : uniquement si l'annonce donne des chiffres, sinon null.
- villes : villes marocaines, nom officiel en français ("Casablanca", "Rabat", "Tanger", "Fès", "Marrakech"...).
- competences : uniquement des compétences techniques citées dans l'annonce (langages, outils, plateformes,
  méthodes). Nom canonique et court : "Python", "SQL", "Power BI", "Apache Spark", "Azure", "Docker", "Scrum".
  Pas de qualités personnelles ("rigueur", "esprit d'équipe").
- N'invente rien : si une information n'est pas dans l'annonce, mets null ou une liste vide."""


def build_user_message(offer: dict) -> str:
    note = "" if offer.get("texte_complet", True) else (
        "ATTENTION : ceci n'est qu'un RÉSUMÉ de l'annonce (flux RSS), pas le texte complet. "
        "Extrais uniquement ce qui y figure ; laisse les compétences vides si elles ne sont pas citées.\n\n"
    )
    return (
        f"{note}"
        f"Titre : {offer['title']}\n"
        f"Catégories du site : {offer['categories']}\n"
        f"Villes indiquées par le site : {offer['location_raw']}\n\n"
        f"Texte de l'annonce :\n{offer['description']}"
    )


def extract(client: anthropic.Anthropic, offer: dict) -> tuple[ExtractionArticle, anthropic.types.Usage]:
    response = client.messages.parse(
        model=MODEL,
        max_tokens=16000,  # les articles "compilation" contiennent 20+ postes : 8000 tronquait le JSON
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": build_user_message(offer)}],
        output_format=ExtractionArticle,
    )
    if response.stop_reason == "refusal":
        raise ValueError("refus du modèle")
    if response.stop_reason == "max_tokens":
        raise ValueError("réponse tronquée (max_tokens atteint)")
    return response.parsed_output, response.usage


def save(conn, offer_id: int, result: ExtractionArticle, usage) -> None:
    with conn.cursor() as cur:
        # Ré-extraction (ex. résumé RSS complété) : si l'annonce a déjà été envoyée sur Telegram,
        # ses nouveaux postes seront marqués « déjà envoyés » pour ne pas repartir en double.
        cur.execute(
            """select array_agg(distinct e.canal) from notifications.offres_envoyees e
               join enriched.job_postings p on p.id = e.posting_id where p.offer_id = %s""",
            (offer_id,),
        )
        canaux_deja_notifies = cur.fetchone()[0] or []
        cur.execute("DELETE FROM enriched.job_postings WHERE offer_id = %s", (offer_id,))
        for i, p in enumerate(result.postes):
            cur.execute(
                """
                INSERT INTO enriched.job_postings
                  (offer_id, poste_index, titre, famille, entreprise, villes, niveau,
                   experience_min_ans, experience_max_ans, diplome, type_contrat, competences)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (offer_id, i, p.titre, p.famille, p.entreprise, p.villes, p.niveau,
                 p.experience_min_ans, p.experience_max_ans, p.diplome, p.type_contrat, p.competences),
            )
        for canal in canaux_deja_notifies:
            cur.execute(
                """insert into notifications.offres_envoyees (posting_id, canal)
                   select id, %s from enriched.job_postings where offer_id = %s on conflict do nothing""",
                (canal, offer_id),
            )
        log(cur, offer_id, "ok", None, usage)


def log(cur, offer_id: int, status: str, error: str | None, usage=None) -> None:
    cur.execute(
        """
        INSERT INTO enriched.extraction_log
          (offer_id, status, error_message, model, input_tokens, output_tokens)
        VALUES (%s, %s, %s, %s, %s, %s)
        ON CONFLICT (offer_id) DO UPDATE SET
          status = EXCLUDED.status, error_message = EXCLUDED.error_message,
          model = EXCLUDED.model, input_tokens = EXCLUDED.input_tokens,
          output_tokens = EXCLUDED.output_tokens, extracted_at = now()
        """,
        (offer_id, status, error, MODEL,
         usage.input_tokens if usage else None, usage.output_tokens if usage else None),
    )


def main(limit: int, retry_errors: bool) -> None:
    client = anthropic.Anthropic(api_key=env("ANTHROPIC_API_KEY"))  # valeur nettoyée (espaces, retours à la ligne)
    status_filter = "AND l.status = 'error'" if retry_errors else "AND l.offer_id IS NULL"
    ok, errors, tokens_in, tokens_out = 0, 0, 0, 0

    with get_conn() as conn:
        offers = conn.execute(
            f"""
            SELECT o.id, o.title, o.categories, o.location_raw, o.description, o.texte_complet
            FROM raw.job_offers o
            LEFT JOIN enriched.extraction_log l ON l.offer_id = o.id
            WHERE o.description IS NOT NULL {status_filter}
            ORDER BY o.id
            LIMIT %s
            """,
            (limit,),
        ).fetchall()
        print(f"{len(offers)} articles à traiter avec {MODEL}")

        for row in offers:
            offer = dict(zip(["id", "title", "categories", "location_raw", "description", "texte_complet"],
                             row, strict=True))
            try:
                result, usage = extract(client, offer)
                save(conn, offer["id"], result, usage)
                ok += 1
                tokens_in += usage.input_tokens
                tokens_out += usage.output_tokens
                familles = ", ".join(p.famille for p in result.postes)
                print(f"  [ok] #{offer['id']} -> {len(result.postes)} poste(s) : {familles}")
            except anthropic.AuthenticationError:
                raise SystemExit("Clé API invalide : vérifie ANTHROPIC_API_KEY dans .env") from None
            except Exception as e:  # validation Pydantic, refus, erreur réseau...
                conn.rollback()
                with conn.cursor() as cur:
                    log(cur, offer["id"], "error", f"{type(e).__name__}: {e}"[:1000])
                errors += 1
                print(f"  [erreur] #{offer['id']} : {type(e).__name__}: {e}"[:200])
            conn.commit()  # on valide article par article

    print(f"Terminé : {ok} ok, {errors} erreurs | tokens entrée={tokens_in}, sortie={tokens_out}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Extraction LLM des offres brutes")
    parser.add_argument("--limit", type=int, default=5, help="nombre max d'articles à traiter")
    parser.add_argument("--retry-errors", action="store_true", help="retraiter les articles en erreur")
    args = parser.parse_args()
    main(args.limit, args.retry_errors)
