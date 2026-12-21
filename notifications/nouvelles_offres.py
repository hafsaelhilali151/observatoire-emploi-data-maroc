"""Résumé quotidien des nouvelles offres Data/IA, envoyé sur Telegram.

1. Sélectionne les postes Data/IA pas encore envoyés, selon tes filtres (niveaux, métiers, villes)
2. Les regroupe en un message lisible (titre, entreprise, ville, niveau, compétences, lien)
3. Envoie le message, PUIS mémorise les offres envoyées (jamais deux fois la même)

Filtres dans .env (facultatifs) :
    NOTIF_NIVEAUX  = stage,junior,non_precise      (par défaut)
    NOTIF_FAMILLES = Data Engineer,AI Engineer      (vide = tous les métiers Data/IA)
    NOTIF_VILLES   = Casablanca,Rabat               (vide = toutes les villes)

Lancer avec :
    python -m notifications.nouvelles_offres                 # envoi normal
    python -m notifications.nouvelles_offres --apercu        # affiche le message sans l'envoyer
    python -m notifications.nouvelles_offres --jours 7       # seulement les offres des 7 derniers jours
    python -m notifications.nouvelles_offres --initialiser   # marque l'existant comme déjà envoyé
"""
import html
import os
import sys
from datetime import date

from notifications.telegram import envoyer
from scraper.db import get_conn

CANAL = "telegram"
MAX_OFFRES = 15  # au-delà, on renvoie vers le dashboard pour garder un message lisible
JOURS_MAX = 30   # une offre publiée il y a plus de 30 jours n'est plus envoyée
NIVEAUX = {"stage": "Stage", "junior": "Junior", "confirme": "Confirmé", "senior": "Senior",
           "non_precise": "Niveau non précisé"}
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]


def liste_env(nom: str, defaut: str = "") -> list[str]:
    return [v.strip() for v in os.getenv(nom, defaut).split(",") if v.strip()]


def filtres() -> dict:
    return {
        "niveaux": liste_env("NOTIF_NIVEAUX", "stage,junior,non_precise"),
        "familles": liste_env("NOTIF_FAMILLES"),
        "villes": liste_env("NOTIF_VILLES"),
    }


def jours_max() -> int:
    """Fenêtre de fraîcheur : 30 jours par défaut, modifiable avec --jours N (ex. --jours 7)."""
    if "--jours" in sys.argv:
        return int(sys.argv[sys.argv.index("--jours") + 1])
    return JOURS_MAX


def selectionner(conn, f: dict) -> list[dict]:
    """Postes Data/IA non envoyés, un seul exemplaire par (titre, entreprise) : une même offre
    publiée dans deux articles n'apparaît qu'une fois."""
    conditions = [
        "p.famille <> 'Hors Data'",
        "e.posting_id is null",
        # seulement les annonces récentes : une vieille offre récupérée plus tard n'est pas une « nouvelle » offre
        "o.published_at::timestamptz >= now() - make_interval(days => %(jours)s)",
    ]
    params: dict = {"canal": CANAL, "jours": jours_max()}
    if f["niveaux"]:
        conditions.append("p.niveau = any(%(niveaux)s)")
        params["niveaux"] = f["niveaux"]
    if f["familles"]:
        conditions.append("p.famille = any(%(familles)s)")
        params["familles"] = f["familles"]
    if f["villes"]:
        conditions.append("p.villes && %(villes)s::text[]")  # au moins une ville en commun
        params["villes"] = f["villes"]
    cur = conn.execute(
        f"""
        select p.id, p.titre, p.entreprise, p.famille, p.niveau, p.villes, p.competences,
               o.url, left(o.published_at, 10) as publie_le
        from enriched.job_postings p
        join raw.job_offers o on o.id = p.offer_id
        left join notifications.offres_envoyees e on e.posting_id = p.id and e.canal = %(canal)s
        where {" and ".join(conditions)}
        order by o.published_at desc, p.id
        """,
        params,
    )
    cols = [c.name for c in cur.description]
    return dedoublonner([dict(zip(cols, r, strict=True)) for r in cur.fetchall()])


def dedoublonner(lignes: list[dict]) -> list[dict]:
    """Garde la plus récente par (titre, entreprise) et retient TOUS les identifiants du groupe
    dans `ids`, pour marquer aussi les doublons comme envoyés."""
    groupes: dict[tuple, dict] = {}
    for ligne in lignes:  # déjà triées de la plus récente à la plus ancienne
        cle = (ligne["titre"].strip().lower(), (ligne["entreprise"] or "").strip().lower())
        if cle in groupes:
            groupes[cle]["ids"].append(ligne["id"])
        else:
            groupes[cle] = {**ligne, "ids": [ligne["id"]]}
    return list(groupes.values())


def formater(offres: list[dict], aujourd_hui: date | None = None) -> str:
    """Message Telegram (HTML). Le texte des offres est échappé : c'est une donnée, pas du code."""
    jour = aujourd_hui or date.today()
    entete = (f"🆕 <b>{len(offres)} nouvelle{'s' if len(offres) > 1 else ''} offre{'s' if len(offres) > 1 else ''} "
              f"Data/IA</b> · {JOURS[jour.weekday()]} {jour.day} {MOIS[jour.month - 1]}")
    blocs = [entete]
    for i, o in enumerate(offres[:MAX_OFFRES], 1):
        lieu = ", ".join(o["villes"]) or "Ville non précisée"
        qui = html.escape(o["entreprise"]) if o["entreprise"] else "Entreprise non précisée"
        comp = " · ".join(o["competences"][:5])
        lignes = [
            f"<b>{i}. {html.escape(o['titre'])}</b>",
            f"🏢 {qui} · 📍 {html.escape(lieu)}",
            f"🎯 {NIVEAUX.get(o['niveau'], o['niveau'])} · {html.escape(o['famille'])}",
        ]
        if comp:
            lignes.append(f"🛠 {html.escape(comp)}")
        lignes.append(f'<a href="{html.escape(o["url"], quote=True)}">Voir l\'annonce</a>')
        blocs.append("\n".join(lignes))
    if len(offres) > MAX_OFFRES:
        blocs.append(f"… et {len(offres) - MAX_OFFRES} autres offres à voir dans le dashboard.")
    return "\n\n".join(blocs)


def marquer_envoyees(conn, ids: list[int]) -> None:
    with conn.cursor() as cur:
        cur.executemany(
            "insert into notifications.offres_envoyees (posting_id, canal) values (%s, %s) on conflict do nothing",
            [(i, CANAL) for i in ids],
        )
    conn.commit()


def main() -> None:
    f = filtres()
    with get_conn() as conn:
        offres = selectionner(conn, f)

        if "--initialiser" in sys.argv:
            # 1re mise en service : on ne veut pas recevoir tout l'historique d'un coup
            tout = conn.execute(
                "select id from enriched.job_postings p left join notifications.offres_envoyees e "
                "on e.posting_id = p.id and e.canal = %s where e.posting_id is null", (CANAL,)
            ).fetchall()
            marquer_envoyees(conn, [r[0] for r in tout])
            print(f"Initialisation : {len(tout)} postes existants marqués comme déjà envoyés.")
            return

        print(f"{len(offres)} nouvelle(s) offre(s) avec les filtres {f}")
        if not offres:
            return  # rien de nouveau : pas de message, pour ne pas spammer

        message = formater(offres)
        if "--apercu" in sys.argv:
            print(message)
            return
        if not (os.getenv("TELEGRAM_BOT_TOKEN") and os.getenv("TELEGRAM_CHAT_ID")):
            print("Telegram non configuré (TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID) : envoi ignoré.")
            return  # la tâche Airflow réussit quand même : le reste du pipeline n'est pas bloqué

        envoyer(message)  # si l'envoi échoue, on ne marque rien : les offres repartiront demain
        # on marque aussi les doublons (même titre et entreprise) regroupés par dedoublonner()
        marquer_envoyees(conn, [i for o in offres for i in o["ids"]])
        print("Résumé envoyé sur Telegram.")


if __name__ == "__main__":
    main()
