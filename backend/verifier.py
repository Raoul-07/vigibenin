"""Vérification d'un message (#8), indépendante du canal.

    from backend.verifier import verifier
    verifier("Votre compte MoMo sera bloqué…")
    # sortie de ia.analyser() + "mode_degrade": False

Le texte est analysé en mémoire puis oublié (règle 1) : il n'est ni enregistré,
ni journalisé. Les journaux ne contiennent que la catégorie, la durée et le mode.

Si le LLM ne répond pas à temps ou lève une erreur, on bascule sur les règles
simples (#12). Cette fonction ne lève jamais d'exception pour un texte non vide.
"""

from __future__ import annotations

import logging
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as DelaiDepasse

import ia

from .degrade import analyser_sans_ia

journal = logging.getLogger("vigibenin.verifier")
# Quelques fils suffisent : chaque appel attend surtout le réseau.
_EXECUTEUR = ThreadPoolExecutor(max_workers=8, thread_name_prefix="analyse")


class TexteVide(ValueError):
    pass


def verifier(texte: str, delai: float = 9.0, analyseur=ia.analyser) -> dict:
    """Renvoie le verdict ; mode_degrade=True si l'IA n'a pas répondu (#12)."""
    if not texte or not texte.strip():
        raise TexteVide("texte vide")
    debut = time.monotonic()
    tache = _EXECUTEUR.submit(analyseur, texte)
    try:
        verdict = tache.result(timeout=delai)
        verdict["mode_degrade"] = False
        cause = None
    except DelaiDepasse:
        cause = "délai dépassé"
    except ia.FournisseurIndisponible as e:
        cause = f"fournisseur indisponible ({e})"
    except Exception as e:  # jamais de silence côté utilisateur (#12)
        cause = f"erreur inattendue ({type(e).__name__})"
    if cause:
        journal.warning("IA indisponible, mode dégradé : %s", cause)
        verdict = analyser_sans_ia(texte)
    journal.info(
        "verdict categorie=%s confiance=%s degrade=%s duree=%.1fs",
        verdict["categorie"], verdict["confiance"], verdict["mode_degrade"], time.monotonic() - debut,
    )
    return verdict
