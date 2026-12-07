"""Textes du bot (#9), lus dans contenu/reponses.json, et mise en forme du verdict.

La logique suit exactement celle de la page web (web/app.js, construireVerdict) :
le même verdict s'affiche sur WhatsApp, Telegram et la page.
"""

from __future__ import annotations

import json
import re

from .config import RACINE

TEXTES = json.loads((RACINE / "contenu" / "reponses.json").read_text(encoding="utf-8"))
_VARIABLE = re.compile(r"\{(\w+)\}")

# Textes dont le back a besoin et qui ne sont pas (encore) dans contenu/reponses.json.
# Si Victor les ajoute au fichier (#9), ce sont les siens qui sont utilisés.
COMPLEMENTS = {
    "signalement": {
        "rien_a_signaler": "Transfère-moi d'abord le message louche : je l'analyse, puis tu pourras le signaler.",
        "commune_inconnue": "Je ne trouve pas cette commune. Écris son nom complet, par exemple *Abomey-Calavi*.",
        "indisponible": "Les signalements et les alertes sont indisponibles pour le moment. La vérification marche toujours.",
    },
    "messages": {
        "trop_vite": "Tu m'envoies beaucoup de messages. Attends une minute, puis réessaie.",
        "que_faire": "Que veux-tu faire ?",
    },
}
for _section, _textes in COMPLEMENTS.items():
    for _cle, _valeur in _textes.items():
        TEXTES.setdefault(_section, {}).setdefault(_cle, _valeur)


def remplir(gabarit: str, **valeurs: str) -> str:
    """Remplace {cle} par sa valeur ; laisse intactes les variables inconnues."""
    return _VARIABLE.sub(lambda m: str(valeurs[m.group(1)]) if m.group(1) in valeurs else m.group(0), gabarit)


def texte(chemin: str, **valeurs: str) -> str:
    """texte("messages.accueil") ou texte("signalement.merci", commune=…)."""
    noeud = TEXTES
    for cle in chemin.split("."):
        noeud = noeud[cle]
    return remplir(noeud, **valeurs)


def nom_categorie(categorie: str) -> str:
    return TEXTES["categories"].get(categorie, categorie)


def niveau(verdict: dict) -> str:
    """rouge, orange ou vert, selon les règles de contenu/reponses.json (première qui correspond)."""
    for r in TEXTES["niveaux"]["regles"]:
        if r["si_categorie"] in ("*", verdict["categorie"]) and r["si_confiance"] in ("*", verdict["confiance"]):
            return r["niveau"]
    return "orange"


def _titre(niv: str, verdict: dict) -> str:
    n = TEXTES["niveaux"][niv]
    nom = nom_categorie(verdict["categorie"])
    if niv == "rouge":
        return remplir(n["titre_haute"] if verdict["confiance"] == "haute" else n["titre_moyenne"], categorie_nom=nom)
    if niv == "orange":
        return remplir(n["titre_aucune"] if verdict["categorie"] == "aucune" else n["titre"], categorie_nom=nom)
    return n["titre"]


def formater_verdict(verdict: dict) -> str:
    """Texte du verdict, au format WhatsApp (*gras*, _italique_)."""
    v = TEXTES["verdict"]
    niv = niveau(verdict)
    indices = list(verdict.get("indices") or [])[: v["nombre_max_indices"]]
    degrade = [TEXTES["messages"]["mode_degrade"]] if verdict.get("mode_degrade") else []

    # Incertitude assumée : pas d'indices, ou « aucune » sans confiance haute.
    if niv == "orange" and (verdict["categorie"] == "aucune" or not indices):
        blocs = remplir(TEXTES["incertain"]["texte"], limite=v["limite"]).split("\n\n")
        return "\n\n".join(blocs[:1] + degrade + blocs[1:])

    valeurs = {
        "emoji": TEXTES["niveaux"][niv]["emoji"],
        "titre": _titre(niv, verdict),
        "indices": v["separateur_indices"].join(indices),
        "question_a_poser": verdict.get("question_a_poser") or "",
        "action": verdict.get("action") or (v["vert_action"] if niv == "vert" else ""),
    }
    cles = [None, "indices", "question_a_poser", "action"]
    lignes = [remplir(g, **valeurs) for g, cle in zip(v["lignes"], cles) if not cle or valeurs[cle]]
    return "\n\n".join(lignes[:1] + degrade + lignes[1:] + [v["limite"]])
