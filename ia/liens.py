"""Analyse des liens d'un message, sans jamais les ouvrir (#10, règle 5).

    from ia.liens import analyser_liens
    for s in analyser_liens("Rendez-vous sur celtiis-maj.example"):
        print(s.force, s.indice)   # fort  le lien imite le nom de Celtiis

On ne fait aucune requête : ni la page, ni le DNS, ni le raccourcisseur ne sont
contactés. On lit seulement l'adresse écrite dans le message. Les règles
(marques imitées, raccourcisseurs, extensions) sont dans data/liens.json.

Signaux repérés : imitation d'une marque (y compris avec des chiffres ou des
lettres étrangères), lettres spéciales ou punycode, adresse truquée avec « @ »,
adresse IP brute, lien raccourci, extension inhabituelle, http sans « s ».
"""

from __future__ import annotations

import ipaddress
import json
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

REGLES = json.loads((Path(__file__).resolve().parent.parent / "data" / "liens.json").read_text(encoding="utf-8"))
MARQUES = REGLES["marques"]
SUFFIXES_OFFICIELS = [s.split(".") for s in sorted(REGLES["suffixes_officiels"], key=len, reverse=True)]
RACCOURCISSEURS = set(REGLES["raccourcisseurs"])
TLD_INHABITUELS = set(REGLES["tld_inhabituels"])
NB_MAX_LIENS = 10  # au-delà, on ignore le reste : un vrai message n'en a pas autant

_FIN = r"[^\s<>\"'«»]"
LIEN = re.compile(
    rf"(?i:\bhttps?://){_FIN}+"
    rf"|(?i:\bwww\.){_FIN}+"
    # IP sans http : seulement avec un chemin ou un port, pour ne pas prendre « 1.000.000.000 F ».
    rf"|(?<![\w@./-])\d{{1,3}}(?:\.\d{{1,3}}){{3}}(?::\d+)?/{_FIN}*"
    # Nom de domaine sans http : l'extension doit être en minuscules (évite « M.Dupont »)
    # et ne pas être suivie de « @ » (une adresse e-mail n'est pas un lien).
    rf"|(?<![\w@./-])(?:[\w-]+\.)+[a-z]{{2,24}}(?![\w@-])(?:[/?#]{_FIN}*)?"
)
PONCTUATION_FINALE = ".,;:!?)]}*_~…"

# Lettres étrangères ou chiffres qui ressemblent à des lettres latines (mtп, m0m0, ce1tiis).
_SOSIES = str.maketrans({
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x", "і": "i", "ј": "j",
    "ѕ": "s", "т": "t", "м": "m", "к": "k", "п": "n", "н": "h", "ο": "o", "α": "a", "ι": "i",
    "τ": "t", "ν": "v", "κ": "k", "ε": "e", "0": "o", "3": "e", "4": "a", "5": "s", "7": "t",
})
_UN_EN_I, _UN_EN_L = str.maketrans("1", "i"), str.maketrans("1", "l")


@dataclass(frozen=True)
class Signal:
    id: str
    force: str  # « fort » : presque toujours une arnaque ; « moyen » : prudence
    indice: str  # phrase courte, dans le style des indices du classifieur


LETTRES = Signal("lettres_speciales", "fort", "l'adresse du lien contient des lettres spéciales qui peuvent imiter un vrai nom")
TRUQUEE = Signal("adresse_truquee", "fort", "l'adresse du lien est truquée pour cacher sa vraie destination")
IP = Signal("ip_brute", "fort", "le lien mène à une adresse en chiffres, pas au nom d'un site")
RACCOURCI = Signal("raccourci", "moyen", "le lien est raccourci et cache la vraie adresse")
HTTP = Signal("http", "moyen", "le lien n'est pas sécurisé (http sans « s »)")
# Ordre d'affichage : les signaux les plus parlants d'abord.
ORDRE = ["imitation", LETTRES.id, TRUQUEE.id, IP.id, RACCOURCI.id, "tld", HTTP.id]


def imitation(marque: dict) -> Signal:
    return Signal("imitation", "fort", marque.get("indice") or f"le lien imite le nom de {marque['nom']}")


def tld(extension: str) -> Signal:
    return Signal("tld", "moyen", f"le lien finit par « .{extension} », rare chez les vraies entreprises")


def extraire_liens(texte: str) -> list[str]:
    """Liens écrits dans le texte, avec ou sans http, dans l'ordre, sans doublon."""
    liens = []
    for m in LIEN.finditer(texte):
        lien = m.group().rstrip(PONCTUATION_FINALE)
        if lien and lien not in liens:
            liens.append(lien)
    return liens[:NB_MAX_LIENS]


def _decoder(etiquette: str) -> str:
    """xn--mt-tld → mtп : le punycode est relu en lettres pour repérer les sosies."""
    if etiquette.startswith("xn--"):
        try:
            return etiquette.encode("ascii").decode("idna")
        except UnicodeError:
            return etiquette
    return etiquette


def _variantes(etiquette: str) -> set[str]:
    base = etiquette.translate(_SOSIES).replace("rn", "m")
    return {etiquette, base.translate(_UN_EN_I), base.translate(_UN_EN_L)}


def _motif_present(motif: str, variante: str) -> bool:
    jetons = [j for j in re.split(r"[-_]", variante) if j]
    if len(motif) <= 3:  # « mtn » : en début ou fin de mot, pas au milieu d'un mot quelconque
        return any(j.startswith(motif) or j.endswith(motif) for j in jetons)
    return motif in "".join(jetons)


def _est_officiel(etiquettes: list[str]) -> bool:
    """mtn.bj, momo.mtn.bj, moov-africa.bj, service.gouv.bj : domaine exact d'une marque."""
    for suffixe in SUFFIXES_OFFICIELS:
        n = len(suffixe)
        if len(etiquettes) > n and etiquettes[-n:] == suffixe:
            nom = etiquettes[-n - 1].replace("-", "")
            if any(nom in m["motifs"] for m in MARQUES):
                return True
    return False


def _marque_imitee(etiquettes: list[str]) -> dict | None:
    if _est_officiel(etiquettes):
        return None
    for etiquette in etiquettes[:-1]:  # l'extension (.bj, .com…) ne compte pas
        for variante in _variantes(_decoder(etiquette)):
            for marque in MARQUES:
                if any(_motif_present(motif, variante) for motif in marque["motifs"]):
                    return marque
    return None


def _est_ip(hote: str) -> bool:
    try:
        ipaddress.ip_address(hote)
        return True
    except ValueError:
        return hote.replace(".", "").isdigit()  # http://3221225994 est aussi une IP


def signaux_lien(lien: str) -> list[Signal]:
    """Signaux d'un seul lien, lus dans son adresse uniquement."""
    avec_schema = re.match(r"(?i)https?://", lien) is not None
    try:
        parties = urlsplit(lien if avec_schema else "http://" + lien)
        hote = (parties.hostname or "").rstrip(".")
    except ValueError:  # adresse mal formée, ex. crochet IPv6 non fermé
        return []
    if not hote:
        return []

    signaux = []
    if "@" in parties.netloc:
        signaux.append(TRUQUEE)
    if _est_ip(hote):
        signaux.append(IP)
    else:
        etiquettes = hote.split(".")
        if not hote.isascii() or any(e.startswith("xn--") for e in etiquettes):
            signaux.append(LETTRES)
        marque = _marque_imitee(etiquettes)
        if marque:
            signaux.append(imitation(marque))
        if any(hote == r or hote.endswith("." + r) for r in RACCOURCISSEURS):
            signaux.append(RACCOURCI)
        if etiquettes[-1] in TLD_INHABITUELS:
            signaux.append(tld(etiquettes[-1]))
    if avec_schema and lien[:5].lower() == "http:":
        signaux.append(HTTP)
    return signaux


def analyser_liens(texte: str) -> list[Signal]:
    """Signaux de tous les liens du message, sans doublon, les plus parlants d'abord."""
    vus, signaux = set(), []
    for lien in extraire_liens(texte):
        for s in signaux_lien(lien):
            if s.indice not in vus:
                vus.add(s.indice)
                signaux.append(s)
    return sorted(signaux, key=lambda s: ORDRE.index(s.id))
