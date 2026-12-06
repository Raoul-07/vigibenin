"""Les 77 communes du Bénin, avec les mêmes identifiants que la carte de la page web (#15)."""

from __future__ import annotations

import difflib
import json
import re
import unicodedata

from .config import RACINE

_CARTE = json.loads((RACINE / "web" / "donnees" / "communes.json").read_text(encoding="utf-8"))
COMMUNES: dict[str, str] = {c["id"]: c["nom"] for c in _CARTE["communes"]}

# Liste WhatsApp : 10 lignes maximum, donc 9 communes + « Autre commune » (voir PR #24).
PRINCIPALES = ["cotonou", "abomey-calavi", "porto-novo", "parakou", "seme-kpodji",
               "bohicon", "ouidah", "djougou", "lokossa"]
AUTRE = "autre"

# Façons courantes d'écrire une commune, quand elles diffèrent du nom officiel.
ALIAS = {
    "calavi": "abomey-calavi", "godomey": "abomey-calavi", "seme": "seme-kpodji", "seme-podji": "seme-kpodji",
    "porto": "porto-novo", "pn": "porto-novo", "dassa": "dassa-zoume", "akpro-misserete": "akpo-misserete",
    "ndali": "n-dali", "dogbo-tota": "dogbo", "adjohoun": "adjohoun", "cotonu": "cotonou",
}


def _cle(texte: str) -> str:
    texte = "".join(c for c in unicodedata.normalize("NFD", texte.lower()) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", texte).strip("-")


_INDEX = {**{_cle(nom): id_ for id_, nom in COMMUNES.items()}, **{id_: id_ for id_ in COMMUNES}, **ALIAS}


def trouver(texte: str) -> str | None:
    """Identifiant de la commune écrite par l'utilisateur, ou None. Tolère accents et fautes légères."""
    cle = _cle(texte)
    if not cle:
        return None
    if cle in _INDEX:
        return _INDEX[cle]
    proche = difflib.get_close_matches(cle, _INDEX, n=1, cutoff=0.8)
    return _INDEX[proche[0]] if proche else None


def nom(id_: str) -> str:
    return COMMUNES.get(id_, id_)
