"""Limites d'utilisation du chatbot : chaque question déclenche un appel LLM payant.

- par visiteur : CHAT_LIMITE_VISITEUR questions sur 24 h glissantes (5 par défaut)
- pour tout le site : CHAT_LIMITE_JOUR questions sur 24 h glissantes (50 par défaut)

Les compteurs sont dans la base (table api.chat_requetes) et non en mémoire : une API
hébergée gratuitement redémarre souvent, une limite en mémoire repartirait de zéro.
L'adresse IP n'est jamais stockée en clair, seulement une empreinte salée.
"""
import hashlib
import os

from fastapi import HTTPException, Request

LIMITE_VISITEUR = int(os.getenv("CHAT_LIMITE_VISITEUR", "5"))
LIMITE_JOUR = int(os.getenv("CHAT_LIMITE_JOUR", "50"))
SEL = os.getenv("CHAT_SEL", "observatoire-data-ia")


def adresse_ip(request: Request) -> str:
    """Derrière l'hébergeur (proxy), la vraie IP du visiteur est la 1re de X-Forwarded-For."""
    transmise = request.headers.get("x-forwarded-for", "")
    if transmise:
        return transmise.split(",")[0].strip()
    return request.client.host if request.client else "inconnue"


def empreinte(ip: str) -> str:
    return hashlib.sha256(f"{SEL}:{ip}".encode()).hexdigest()[:32]


def compter(conn, visiteur: str) -> tuple[int, int]:
    """(questions de ce visiteur, questions de tout le site) sur les dernières 24 h."""
    return conn.execute(
        """select count(*) filter (where visiteur = %s), count(*)
           from api.chat_requetes where cree_le > now() - interval '24 hours'""",
        (visiteur,),
    ).fetchone()


def verifier(n_visiteur: int, n_total: int) -> None:
    if n_visiteur >= LIMITE_VISITEUR:
        raise HTTPException(429, f"Limite atteinte : {LIMITE_VISITEUR} questions par 24 h. Reviens demain !")
    if n_total >= LIMITE_JOUR:
        raise HTTPException(429, "L'assistant a atteint son quota du jour pour tout le site. Reviens demain !")


def enregistrer(conn, visiteur: str) -> None:
    conn.execute("insert into api.chat_requetes (visiteur) values (%s)", (visiteur,))
    # ménage : on ne garde que 7 jours d'historique
    conn.execute("delete from api.chat_requetes where cree_le < now() - interval '7 days'")
    conn.commit()


def restantes(n_visiteur: int, n_total: int) -> int:
    return max(0, min(LIMITE_VISITEUR - n_visiteur, LIMITE_JOUR - n_total))
