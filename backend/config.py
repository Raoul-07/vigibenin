"""Configuration du back, lue dans les variables d'environnement (et dans .env s'il existe).

Les secrets restent dans .env, jamais dans le dépôt (règle 7). Modèle : .env.example.
Pour générer le sel et la clé de chiffrement :  python3 -m backend.cles
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent


def charger_env(chemin: Path = RACINE / ".env") -> None:
    """Lit un fichier .env simple (CLE=valeur). Dans le fichier, la dernière ligne l'emporte
    (`python3 -m backend.cles >> .env` complète .env.example). Ne remplace pas une variable
    déjà définie dans l'environnement."""
    if not chemin.is_file():
        return
    valeurs = {}
    for ligne in chemin.read_text(encoding="utf-8").splitlines():
        ligne = ligne.strip()
        if not ligne or ligne.startswith("#") or "=" not in ligne:
            continue
        cle, valeur = ligne.split("=", 1)
        valeur = valeur.strip()
        if len(valeur) >= 2 and valeur[0] == valeur[-1] and valeur[0] in "\"'":
            valeur = valeur[1:-1]
        valeurs[cle.strip()] = valeur
    for cle, valeur in valeurs.items():
        os.environ.setdefault(cle, valeur)


def ia_configuree() -> bool:
    """Vrai si une IA est configurée (voir ia/fournisseurs.py) ; sinon tout passe en mode dégradé."""
    if _env("VIGI_FOURNISSEUR", "claude") == "claude":
        return bool(_env("ANTHROPIC_API_KEY") or _env("ANTHROPIC_AUTH_TOKEN"))
    url = _env("VIGI_API_URL")
    local = "localhost" in url or "127.0.0.1" in url   # Ollama en local n'a pas besoin de clé
    return bool(url and _env("VIGI_MODELE") and (_env("VIGI_API_CLE") or local))


def _env(nom: str, defaut: str = "") -> str:
    return os.environ.get(nom, defaut).strip()


@dataclass
class Config:
    # Données (#13, #14)
    sel: str = ""                      # VIGI_SEL : sel des empreintes (hash) d'utilisateur
    cle_chiffrement: str = ""          # VIGI_CLE_CHIFFREMENT : clé Fernet des numéros d'abonnés
    base: Path = RACINE / "donnees_back" / "vigibenin.db"
    seuil_alerte: int = 2              # N signalements…
    fenetre_alerte_h: int = 24         # …en 24 h dans une commune déclenchent l'alerte
    duree_session_h: int = 24          # mémoire de conversation (catégorie du dernier verdict, étape)

    # Vérification (#8, #12)
    delai_total: float = 9.0           # au-delà, mode dégradé : le verdict doit partir en < 10 s
    limite_par_minute: int = 10        # requêtes /api/analyser par IP
    derriere_proxy: bool = False       # lire l'IP dans X-Forwarded-For (hébergeur avec proxy)
    # En-têtes posés par le proxy de l'hébergeur, qu'un client ne peut pas falsifier, du plus
    # fiable au moins fiable. Sur Render (derrière Cloudflare) : cf-connecting-ip,true-client-ip.
    entetes_ip: list[str] = field(default_factory=list)
    url_publique: str = ""             # https://… : pour les liens audio envoyés sur WhatsApp

    # WhatsApp Cloud API (#6)
    wa_jeton: str = ""
    wa_id_numero: str = ""
    wa_secret_app: str = ""
    wa_jeton_verification: str = ""
    wa_version_graph: str = "v23.0"
    wa_modele_alerte: str = ""         # nom du modèle « utility » approuvé par Meta (#14)
    wa_modele_langue: str = "fr"
    wa_api_url: str = "https://graph.facebook.com"   # remplacée seulement par les tests

    # Telegram (#23)
    tg_jeton: str = ""
    tg_secret: str = ""
    tg_api_url: str = "https://api.telegram.org"     # remplacée seulement par les tests

    canaux: list[str] = field(default_factory=list)

    @classmethod
    def depuis_environnement(cls) -> "Config":
        charger_env()
        c = cls(
            sel=_env("VIGI_SEL"),
            cle_chiffrement=_env("VIGI_CLE_CHIFFREMENT"),
            base=Path(_env("VIGI_BASE")) if _env("VIGI_BASE") else cls.base,
            seuil_alerte=int(_env("VIGI_SEUIL_ALERTE", "2")),
            fenetre_alerte_h=int(_env("VIGI_FENETRE_ALERTE_H", "24")),
            duree_session_h=int(_env("VIGI_DUREE_SESSION_H", "24")),
            delai_total=float(_env("VIGI_DELAI_TOTAL", "9")),
            limite_par_minute=int(_env("VIGI_LIMITE_PAR_MINUTE", "10")),
            derriere_proxy=_env("VIGI_DERRIERE_PROXY") in ("1", "oui", "true"),
            entetes_ip=[e.strip().lower() for e in _env("VIGI_ENTETE_IP").split(",") if e.strip()],
            url_publique=(_env("VIGI_URL_PUBLIQUE") or _env("RENDER_EXTERNAL_URL")).rstrip("/"),
            wa_jeton=_env("WA_JETON"),
            wa_id_numero=_env("WA_ID_NUMERO"),
            wa_secret_app=_env("WA_SECRET_APP"),
            wa_jeton_verification=_env("WA_JETON_VERIFICATION"),
            wa_version_graph=_env("WA_VERSION_GRAPH", "v23.0"),
            wa_modele_alerte=_env("WA_MODELE_ALERTE"),
            wa_modele_langue=_env("WA_MODELE_LANGUE", "fr"),
            tg_jeton=_env("TG_JETON"),
            tg_secret=_env("TG_SECRET"),
        )
        if c.wa_jeton and c.wa_id_numero and c.wa_secret_app:
            c.canaux.append("whatsapp")
        if c.tg_jeton:
            c.canaux.append("telegram")
        return c

    def verifier(self) -> list[str]:
        """Problèmes de configuration bloquants pour les signalements et alertes."""
        problemes = []
        if len(self.sel) < 16:
            problemes.append("VIGI_SEL manquant ou trop court (python3 -m backend.cles)")
        if not self.cle_chiffrement:
            problemes.append("VIGI_CLE_CHIFFREMENT manquante (python3 -m backend.cles)")
        return problemes
