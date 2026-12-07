"""Adaptateur Telegram de secours (#23), via l'API Bot officielle.

Même cœur que WhatsApp (backend/conversation.py), mêmes textes (#9), mêmes boutons
(boutons inline). Deux façons de recevoir les messages :

- webhook : POST /webhook/telegram (en production, avec TG_SECRET) ;
- interrogation (pour tester en local, sans URL publique) :  python3 -m backend.canaux.telegram

Variables (.env) : TG_JETON, TG_SECRET.
"""

from __future__ import annotations

import hashlib
import html
import json
import logging
import re
import secrets
import urllib.error
import urllib.request

from ..config import RACINE, Config
from ..conversation import Evenement, Reponse, texte_alerte

journal = logging.getLogger("vigibenin.telegram")
MAX_TEXTE = 4096


def en_html(t: str) -> str:
    """Mise en forme WhatsApp (*gras*, _italique_) -> HTML Telegram, texte échappé."""
    t = html.escape(t, quote=False)
    t = re.sub(r"\*([^*\n]+)\*", r"<b>\1</b>", t)
    return re.sub(r"(?<!\w)_([^_\n]+)_(?!\w)", r"<i>\1</i>", t)


class Telegram:
    nom = "telegram"

    def __init__(self, config: Config):
        self.config = config
        self.url = f"{config.tg_api_url}/bot{config.tg_jeton}/"

    # ---------- Réception ----------

    @property
    def jeton_webhook(self) -> str:
        """Jeton envoyé par Telegram dans X-Telegram-Bot-Api-Secret-Token. Dérivé de TG_SECRET :
        Telegram n'accepte que A-Z, a-z, 0-9, _ et -, et TG_SECRET peut contenir d'autres signes."""
        return hashlib.sha256(self.config.tg_secret.encode()).hexdigest() if self.config.tg_secret else ""

    def verifier_secret(self, entete: str | None) -> bool:
        attendu = self.jeton_webhook
        return bool(attendu) and bool(entete) and secrets.compare_digest(entete, attendu)

    def declarer_webhook(self) -> bool:
        """Dit à Telegram où envoyer les messages : URL publique + jeton secret.
        Appelé au démarrage du serveur quand l'URL publique est connue."""
        if not (self.config.url_publique and self.config.tg_secret):
            return False
        try:
            r = self._appeler("setWebhook", {
                "url": f"{self.config.url_publique}/webhook/telegram",
                "secret_token": self.jeton_webhook,
                "allowed_updates": ["message", "callback_query"],
                "drop_pending_updates": False,
            })
        except (RuntimeError, urllib.error.URLError, TimeoutError) as e:
            journal.error("webhook Telegram non déclaré : %s", e)
            return False
        journal.info("webhook Telegram déclaré : %s", bool(r.get("ok")))
        return bool(r.get("ok"))

    def lire(self, maj: dict) -> list[tuple[str, Evenement]]:
        """Une mise à jour Telegram -> (identifiant, Evenement). Seulement les conversations privées."""
        id_ = str(maj.get("update_id", ""))
        if "callback_query" in maj:
            q = maj["callback_query"]
            message = q.get("message") or {}
            chat = message.get("chat") or {}
            self._appeler("answerCallbackQuery", {"callback_query_id": q.get("id")})
            if chat.get("type") != "private":
                return []
            return [(id_, Evenement("telegram", str(chat["id"]), choix=q.get("data")))]
        message = maj.get("message") or {}
        chat = message.get("chat") or {}
        if not chat or chat.get("type") != "private":
            return []
        contenu = message.get("text") or message.get("caption")
        ev = Evenement("telegram", str(chat["id"]), texte=contenu, non_gere=contenu is None)
        return [(id_, ev)]

    # ---------- Envoi ----------

    def _appeler(self, methode: str, corps: dict) -> dict:
        requete = urllib.request.Request(self.url + methode, data=json.dumps(corps).encode(),
                                         headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(requete, timeout=40) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            # Ne pas journaliser l'URL : elle contient le jeton.
            raise RuntimeError(f"Telegram {methode} : HTTP {e.code}") from None

    def envoyer(self, utilisateur: str, reponse: Reponse) -> None:
        corps = {"chat_id": utilisateur, "text": en_html(reponse.texte)[:MAX_TEXTE], "parse_mode": "HTML",
                 "link_preview_options": {"is_disabled": True}}
        if reponse.boutons:
            corps["reply_markup"] = {"inline_keyboard": [[{"text": b.titre, "callback_data": b.id}]
                                                         for b in reponse.boutons]}
        elif reponse.liste:
            lignes = [{"text": b.titre, "callback_data": b.id} for b in reponse.liste]
            corps["reply_markup"] = {"inline_keyboard": [lignes[i:i + 2] for i in range(0, len(lignes), 2)]}
        if reponse.texte:
            self._appeler("sendMessage", corps)
        if reponse.audio:
            if self.config.url_publique:
                self._appeler("sendVoice", {"chat_id": utilisateur,
                                            "voice": f"{self.config.url_publique}/audio/{reponse.audio}.ogg"})
            else:
                self._envoyer_fichier_audio(utilisateur, RACINE / "audio" / f"{reponse.audio}.ogg")

    def _envoyer_fichier_audio(self, utilisateur: str, chemin) -> None:
        limite = secrets.token_hex(16)
        corps = (
            f"--{limite}\r\nContent-Disposition: form-data; name=\"chat_id\"\r\n\r\n{utilisateur}\r\n"
            f"--{limite}\r\nContent-Disposition: form-data; name=\"voice\"; filename=\"{chemin.name}\"\r\n"
            f"Content-Type: audio/ogg\r\n\r\n"
        ).encode() + chemin.read_bytes() + f"\r\n--{limite}--\r\n".encode()
        requete = urllib.request.Request(self.url + "sendVoice", data=corps,
                                         headers={"Content-Type": f"multipart/form-data; boundary={limite}"})
        with urllib.request.urlopen(requete, timeout=40):
            pass

    def envoyer_alerte(self, utilisateur: str, commune: str, categorie: str) -> None:
        # Telegram n'a pas de fenêtre de 24 h : le texte libre suffit.
        self.envoyer(utilisateur, Reponse(texte_alerte(commune, categorie)))

    # ---------- Mode interrogation (local) ----------

    def interroger(self, traiter) -> None:
        """Boucle getUpdates : pratique en local, sans URL HTTPS publique."""
        self._appeler("deleteWebhook", {})
        decalage = None
        journal.info("Telegram : en attente de messages (Ctrl+C pour arrêter)")
        while True:
            corps = {"timeout": 30, "allowed_updates": ["message", "callback_query"]}
            if decalage is not None:
                corps["offset"] = decalage
            try:
                majs = self._appeler("getUpdates", corps).get("result") or []
            except (RuntimeError, urllib.error.URLError, TimeoutError) as e:
                journal.warning("getUpdates : %s", e)
                continue
            for maj in majs:
                decalage = maj["update_id"] + 1
                for _, ev in self.lire(maj):
                    traiter(ev)


if __name__ == "__main__":
    from ..app import construire

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    service = construire()
    if "telegram" not in service.canaux:
        raise SystemExit("TG_JETON manquant dans .env")
    service.canaux["telegram"].interroger(service.recevoir)
