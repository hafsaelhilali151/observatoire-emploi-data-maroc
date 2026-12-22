"""Envoi de messages Telegram via l'API Bot (simple requête HTTPS, aucune dépendance en plus).

Configuration dans .env (jamais dans le code) :
    TELEGRAM_BOT_TOKEN : jeton donné par @BotFather
    TELEGRAM_CHAT_ID   : identifiant de ta conversation avec le bot

Pour trouver ton TELEGRAM_CHAT_ID : envoie un message à ton bot, puis lance
    python -m notifications.telegram --chat-id
"""
import os
import sys

import requests
from dotenv import load_dotenv

load_dotenv()

API = "https://api.telegram.org/bot{token}/{methode}"
LIMITE_MESSAGE = 4000  # Telegram refuse les messages de plus de 4096 caractères


def _jeton() -> str:
    jeton = (os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    if not jeton:
        raise RuntimeError("TELEGRAM_BOT_TOKEN manquant dans .env")
    return jeton


def decouper(texte: str, limite: int = LIMITE_MESSAGE) -> list[str]:
    """Coupe un long texte en plusieurs messages, sans couper au milieu d'un bloc (séparés par une ligne vide)."""
    morceaux, courant = [], ""
    for bloc in texte.split("\n\n"):
        candidat = f"{courant}\n\n{bloc}" if courant else bloc
        if len(candidat) <= limite:
            courant = candidat
        else:
            if courant:
                morceaux.append(courant)
            courant = bloc[:limite]
    if courant:
        morceaux.append(courant)
    return morceaux


def envoyer(texte: str) -> None:
    chat_id = (os.getenv("TELEGRAM_CHAT_ID") or "").strip()
    if not chat_id:
        raise RuntimeError("TELEGRAM_CHAT_ID manquant dans .env")
    for morceau in decouper(texte):
        r = requests.post(
            API.format(token=_jeton(), methode="sendMessage"),
            json={"chat_id": chat_id, "text": morceau, "parse_mode": "HTML", "disable_web_page_preview": True},
            timeout=20,
        )
        if not r.ok:  # on n'affiche jamais le jeton, seulement la description de l'erreur
            raise RuntimeError(f"Telegram a refusé le message : {r.json().get('description', r.status_code)}")


def afficher_chat_id() -> None:
    """Affiche l'identifiant des conversations récentes avec le bot (après lui avoir envoyé un message)."""
    r = requests.get(API.format(token=_jeton(), methode="getUpdates"), timeout=20)
    r.raise_for_status()
    vus = {}
    for maj in r.json().get("result", []):
        chat = (maj.get("message") or {}).get("chat")
        if chat:
            vus[chat["id"]] = chat.get("first_name") or chat.get("title") or ""
    if not vus:
        print("Aucun message trouvé : envoie d'abord un message (ex. /start) à ton bot, puis relance.")
    for chat_id, nom in vus.items():
        print(f"TELEGRAM_CHAT_ID={chat_id}   ({nom})")


if __name__ == "__main__":
    if "--chat-id" in sys.argv:
        afficher_chat_id()
    else:
        envoyer("✅ Test : le bot de l'Observatoire Data/IA fonctionne.")
        print("Message de test envoyé.")
