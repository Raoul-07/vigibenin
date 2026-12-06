"""Adaptateur WhatsApp, via l'API officielle WhatsApp Cloud API de Meta (#6).

Aucune bibliothèque non officielle (voir DECISIONS.md). Ce module ne fait que traduire :
webhook Meta -> Evenement, et Reponse -> appel à l'API Graph. Toute la logique est
dans backend/conversation.py.

Variables (.env) : WA_JETON, WA_ID_NUMERO, WA_SECRET_APP, WA_JETON_VERIFICATION,
WA_VERSION_GRAPH (défaut v23.0), WA_MODELE_ALERTE et WA_MODELE_LANGUE (#14).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import urllib.error
import urllib.request

from ..communes import nom as nom_commune
from ..config import Config
from ..conversation import Evenement, Reponse, question_a_poser, texte_alerte
from ..textes import nom_categorie, texte

journal = logging.getLogger("vigibenin.whatsapp")

# Limites de l'API (à revérifier dans la doc Meta)
MAX_CORPS_INTERACTIF = 1024
MAX_TEXTE = 4096
MAX_TITRE_BOUTON = 20
MAX_TITRE_LIGNE = 24
MAX_BOUTONS = 3
MAX_LIGNES = 10
# Message hors de la fenêtre de 24 h : il faut un modèle approuvé.
HORS_FENETRE_24H = 131047


class ErreurWhatsApp(Exception):
    def __init__(self, statut: int, code: int | None, message: str):
        super().__init__(f"HTTP {statut}, code {code} : {message}")
        self.code = code


class WhatsApp:
    nom = "whatsapp"

    def __init__(self, config: Config):
        self.config = config
        self.url = f"https://graph.facebook.com/{config.wa_version_graph}/{config.wa_id_numero}/messages"

    # ---------- Webhook ----------

    def verifier_abonnement(self, mode: str | None, jeton: str | None, defi: str | None) -> str | None:
        """GET du webhook : Meta vérifie qu'il parle au bon serveur. Renvoie le défi, ou None."""
        attendu = self.config.wa_jeton_verification
        if mode == "subscribe" and attendu and jeton and hmac.compare_digest(jeton, attendu) and defi:
            return defi
        return None

    def verifier_signature(self, corps: bytes, entete: str | None) -> bool:
        """X-Hub-Signature-256 = "sha256=" + HMAC-SHA256(secret de l'app, corps brut)."""
        if not entete or not entete.startswith("sha256=") or not self.config.wa_secret_app:
            return False
        attendu = hmac.new(self.config.wa_secret_app.encode(), corps, hashlib.sha256).hexdigest()
        return hmac.compare_digest(entete[len("sha256="):], attendu)

    @staticmethod
    def lire(donnees: dict) -> list[tuple[str, Evenement]]:
        """Extrait les messages reçus d'un webhook. Ignore les accusés de lecture et de livraison."""
        evenements = []
        for entree in donnees.get("entry") or []:
            for changement in entree.get("changes") or []:
                valeur = changement.get("value") or {}
                for m in valeur.get("messages") or []:
                    expediteur, id_ = m.get("from"), m.get("id")
                    if not expediteur or not id_:
                        continue
                    ev = Evenement(canal="whatsapp", utilisateur=expediteur)
                    type_ = m.get("type")
                    if type_ == "text":
                        ev.texte = (m.get("text") or {}).get("body", "")
                    elif type_ == "interactive":
                        inter = m.get("interactive") or {}
                        reponse = inter.get("button_reply") or inter.get("list_reply") or {}
                        ev.choix = reponse.get("id")
                    elif type_ == "button":  # bouton d'un modèle de message
                        ev.texte = (m.get("button") or {}).get("text", "")
                    else:
                        ev.non_gere = True
                    if ev.texte is None and not ev.choix and not ev.non_gere:
                        ev.non_gere = True
                    evenements.append((id_, ev))
        return evenements

    # ---------- Envoi ----------

    def _poster(self, corps: dict) -> dict:
        corps = {"messaging_product": "whatsapp", "recipient_type": "individual", **corps}
        requete = urllib.request.Request(
            self.url, data=json.dumps(corps).encode(),
            headers={"Authorization": f"Bearer {self.config.wa_jeton}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(requete, timeout=10) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            try:
                erreur = json.load(e).get("error") or {}
            except (json.JSONDecodeError, ValueError):
                erreur = {}
            # Le message d'erreur de Meta ne contient ni le texte ni le numéro.
            raise ErreurWhatsApp(e.code, erreur.get("code"), erreur.get("message", "")) from None

    def _texte(self, a: str, corps: str) -> None:
        self._poster({"to": a, "type": "text", "text": {"body": corps[:MAX_TEXTE], "preview_url": False}})

    def envoyer(self, utilisateur: str, reponse: Reponse) -> None:
        corps = reponse.texte
        interactif = reponse.boutons or reponse.liste
        if interactif and len(corps) > MAX_CORPS_INTERACTIF:
            # Trop long pour un message à boutons : le texte d'abord, les boutons ensuite.
            self._texte(utilisateur, corps)
            corps = texte("messages.que_faire")

        if reponse.liste:
            lignes = [{"id": b.id, "title": b.titre[:MAX_TITRE_LIGNE]} for b in reponse.liste[:MAX_LIGNES]]
            self._poster({"to": utilisateur, "type": "interactive", "interactive": {
                "type": "list",
                "body": {"text": corps},
                "action": {"button": reponse.titre_liste[:MAX_TITRE_BOUTON],
                           "sections": [{"title": "Communes", "rows": lignes}]},
            }})
        elif reponse.boutons:
            boutons = [{"type": "reply", "reply": {"id": b.id, "title": b.titre[:MAX_TITRE_BOUTON]}}
                       for b in reponse.boutons[:MAX_BOUTONS]]
            self._poster({"to": utilisateur, "type": "interactive", "interactive": {
                "type": "button", "body": {"text": corps}, "action": {"buttons": boutons}}})
        elif corps:
            self._texte(utilisateur, corps)

        if reponse.audio and self.config.url_publique:
            lien = f"{self.config.url_publique}/audio/{reponse.audio}.ogg"
            self._poster({"to": utilisateur, "type": "audio", "audio": {"link": lien}})

    def envoyer_alerte(self, utilisateur: str, commune: str, categorie: str) -> None:
        """Texte libre d'abord (gratuit, possible dans les 24 h après le dernier message de la
        personne). Hors de cette fenêtre, Meta refuse : on envoie le modèle approuvé (#14)."""
        try:
            self._texte(utilisateur, texte_alerte(commune, categorie))
            return
        except ErreurWhatsApp as e:
            if e.code != HORS_FENETRE_24H or not self.config.wa_modele_alerte:
                raise
        variables = [nom_commune(commune), nom_categorie(categorie), question_a_poser(categorie)]
        self._poster({"to": utilisateur, "type": "template", "template": {
            "name": self.config.wa_modele_alerte,
            "language": {"code": self.config.wa_modele_langue},
            "components": [{"type": "body", "parameters": [{"type": "text", "text": v} for v in variables]}],
        }})
