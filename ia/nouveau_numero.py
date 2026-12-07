"""« C'est moi, nouveau numéro » : accroche classique de l'usurpation d'un proche, repérée sans le modèle.

Le premier message est souvent anodin (« Slt c moi, nouveau num. Tu es dispo ? ») : le modèle
peut n'y voir aucun danger. Ce constat interdit le 🟢 (voir classifieur.completer) : au mieux,
« Je ne suis pas sûr ». Sur un vrai changement de numéro, l'utilisateur perd peu ; sur une
arnaque, il évite d'être rassuré à tort.
"""

from __future__ import annotations

import re
import unicodedata

from .liens import Signal

NOUVEAU_NUMERO = Signal(
    "nouveau_numero", "moyen",
    "dit avoir changé de numéro : appelle la personne sur son ancien numéro pour vérifier",
)

_NUM = r"(?:num|numero|no|n°|nr|tel|telephone|whatsapp)"
MOTIFS = [re.compile(m) for m in (
    rf"\bnouveau {_NUM}\b",
    rf"\bnouvo {_NUM}\b",
    rf"\b(?:change|chang[ée]|perdu|vol[ée]) (?:de |mon |d'|le )?{_NUM}\b",
    rf"\bmon (?:ancien|autre) {_NUM}\b",
    rf"\b(?:c'?est|c) (?:moi|ma) .{{0,25}}\b{_NUM}\b",
)]


def _normaliser(texte: str) -> str:
    t = unicodedata.normalize("NFD", texte.lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn").replace("’", "'")


def detecter_nouveau_numero(texte: str) -> list[Signal]:
    t = _normaliser(texte)
    return [NOUVEAU_NUMERO] if any(m.search(t) for m in MOTIFS) else []
