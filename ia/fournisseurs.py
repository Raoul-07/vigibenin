"""Adaptateurs LLM du classifieur (#7).

Le classifieur ne dépend d'aucun fournisseur : il appelle `completer()` sur
l'objet qu'on lui donne. Pour comparer des modèles (#16), il suffit de changer
les variables d'environnement :

    VIGI_FOURNISSEUR   claude (défaut) | compatible_openai
    VIGI_MODELE        nom du modèle (défaut pour claude : claude-opus-5-5)
    VIGI_DELAI         délai max d'un appel, en secondes (défaut : 8)

  claude             clé lue par le SDK : ANTHROPIC_API_KEY (ou `ant auth login`)
  compatible_openai  toute API au format /chat/completions (Groq, Mistral,
                     OpenRouter, Gemini, Ollama en local…) :
                     VIGI_API_URL (ex. http://localhost:11434/v1) et VIGI_API_CLE

Les clés restent dans .env, jamais dans le dépôt (règle 7 du README).
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Protocol


class FournisseurIndisponible(Exception):
    """Le LLM n'a pas répondu (réseau, délai, clé, quota). Le back passe en mode dégradé (#12)."""


class Fournisseur(Protocol):
    nom: str

    def completer(self, consigne: str, message: str, schema: dict) -> str | None:
        """Renvoie le texte produit par le modèle, ou None s'il a refusé de répondre.

        Lève FournisseurIndisponible si le service ne répond pas.
        """


class Claude:
    """API Claude d'Anthropic, avec sortie JSON imposée par le schéma."""

    # Modèles qui acceptent le repli côté serveur en cas de refus.
    MODELES_AVEC_REPLI = {"claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5", "claude-fable-5-2", "claude-fable-5-1"}

    def __init__(self, modele: str = "claude-opus-5-5", delai: float = 8.0, effort: str = "low"):
        import anthropic  # importé ici : les tests tournent sans le SDK

        self._anthropic = anthropic
        # Pas de réessai automatique : le délai total doit rester sous 10 s (#8).
        self._client = anthropic.Anthropic(timeout=delai, max_retries=0)
        self.modele = modele
        self.effort = effort
        self.nom = f"claude:{modele}"

    def completer(self, consigne: str, message: str, schema: dict) -> str | None:
        a = self._anthropic
        params = {
            "model": self.modele,
            "max_tokens": 2048,
            # La consigne est identique à chaque appel : on la met en cache.
            "system": [{"type": "text", "text": consigne, "cache_control": {"type": "ephemeral"}}],
            "messages": [{"role": "user", "content": message}],
            "output_config": {"effort": self.effort, "format": {"type": "json_schema", "schema": schema}},
        }
        try:
            if self.modele in self.MODELES_AVEC_REPLI:
                reponse = self._client.beta.messages.create(
                    **params, betas=["server-side-fallback-2026-07-01"], fallbacks="default"
                )
            else:
                reponse = self._client.messages.create(**params)
        except a.AuthenticationError as e:
            raise FournisseurIndisponible("clé d'API refusée") from e
        except a.RateLimitError as e:
            raise FournisseurIndisponible("limite de requêtes atteinte") from e
        except a.BadRequestError as e:
            raise FournisseurIndisponible(f"requête refusée, vérifier la configuration : {e.message}") from e
        except a.APIStatusError as e:
            raise FournisseurIndisponible(f"erreur du service ({e.status_code})") from e
        except a.APIConnectionError as e:
            raise FournisseurIndisponible("réseau indisponible ou délai dépassé") from e

        if reponse.stop_reason == "refusal":
            return None
        return "".join(b.text for b in reponse.content if b.type == "text")


class CompatibleOpenAI:
    """Toute API au format OpenAI /chat/completions. Sans dépendance externe."""

    def __init__(self, url: str, modele: str, cle: str | None = None, delai: float = 8.0):
        self.url = url.rstrip("/") + "/chat/completions"
        self.modele = modele
        self.cle = cle
        self.delai = delai
        self.nom = f"compatible_openai:{modele}"

    def completer(self, consigne: str, message: str, schema: dict) -> str | None:
        # Le schéma n'est pas imposé ici : la consigne le décrit, et classifieur.valider() vérifie.
        corps = {
            "model": self.modele,
            "messages": [{"role": "system", "content": consigne}, {"role": "user", "content": message}],
            "response_format": {"type": "json_object"},
            "temperature": 0,
        }
        # Certains services (Groq, derrière Cloudflare) refusent en 403 l'agent par défaut de urllib.
        entetes = {"Content-Type": "application/json", "User-Agent": "vigibenin/1.0"}
        if self.cle:
            entetes["Authorization"] = f"Bearer {self.cle}"
        requete = urllib.request.Request(self.url, data=json.dumps(corps).encode(), headers=entetes)
        try:
            with urllib.request.urlopen(requete, timeout=self.delai) as r:
                donnees = json.load(r)
        except urllib.error.HTTPError as e:
            raise FournisseurIndisponible(f"erreur du service ({e.code})") from e
        except (urllib.error.URLError, TimeoutError) as e:
            raise FournisseurIndisponible("réseau indisponible ou délai dépassé") from e
        except json.JSONDecodeError as e:
            raise FournisseurIndisponible("réponse illisible du service") from e

        try:
            choix = donnees["choices"][0]
        except (KeyError, IndexError, TypeError) as e:
            raise FournisseurIndisponible("réponse inattendue du service") from e
        if choix.get("finish_reason") == "content_filter":
            return None
        return (choix.get("message") or {}).get("content") or ""


def depuis_environnement() -> Fournisseur:
    """Construit le fournisseur décrit par les variables VIGI_* (voir en haut du fichier)."""
    type_ = os.environ.get("VIGI_FOURNISSEUR", "claude")
    delai = float(os.environ.get("VIGI_DELAI", "8"))
    modele = os.environ.get("VIGI_MODELE")
    if type_ == "claude":
        return Claude(modele=modele or "claude-opus-5-5", delai=delai)
    if type_ == "compatible_openai":
        url = os.environ.get("VIGI_API_URL")
        if not url or not modele:
            raise ValueError("compatible_openai demande VIGI_API_URL et VIGI_MODELE")
        return CompatibleOpenAI(url=url, modele=modele, cle=os.environ.get("VIGI_API_CLE"), delai=delai)
    raise ValueError(f"VIGI_FOURNISSEUR inconnu : {type_!r} (claude ou compatible_openai)")
