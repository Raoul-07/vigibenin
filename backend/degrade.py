"""Mode dégradé (#12) : verdict par règles simples quand le LLM ne répond pas.

On réutilise les vérifications sans LLM de l'IA (liens #10, injection #11) et on
ajoute des mots-clés par catégorie. Ce mode est volontairement prudent :
- il ne donne jamais 🟢 (au mieux « Je ne suis pas sûr ») ;
- il ne donne jamais une confiance « haute » ;
- le bot le dit à l'utilisateur (messages.mode_degrade).
"""

from __future__ import annotations

import re
import unicodedata

from ia import verifications
from ia.classifieur import completer


def _sans_accents(texte: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texte.lower()) if unicodedata.category(c) != "Mn")


# (catégorie, motif sur le texte sans accents ni majuscules, indice affiché).
# Une catégorie a souvent deux règles : ce qu'on annonce, et ce qu'on demande.
REGLES = [
    ("faux_agent_momo", r"\b(code (secret|pin|de (confirmation|validation|verification|retrait))|pin|mot de passe|otp|"
     r"code .{0,30}\b(sms|recu))\b", "demande un code secret"),
    ("faux_agent_momo", r"(\b(compte|sim|puce|ligne)\b.{0,40}\b(bloque|suspendu|desactive|ferme)|operation suspecte|"
     r"mise a jour|maintenance|service client)", "annonce un problème sur ton compte"),
    ("faux_agent_momo", r"\b(tape[rz]?|compose[rz]?)\b.{0,15}[*#]\d", "demande de taper un code sur ton téléphone"),
    ("erreur_transfert", r"\bpar erreur\b|\b(mauvais|faux) numero\b|\berreur de (transfert|depot|envoi)",
     "parle d'un argent envoyé par erreur"),
    ("erreur_transfert", r"\b(renvoie|renvoyer|renvoyez|retourne[rz]?|rembourse[rz]?)\b",
     "te demande de renvoyer de l'argent"),
    ("fausse_offre", r"\b(bourses?|visas?|recrut\w*|embauche|emplois?|stages?|travail|job|poste|"
     r"a l'etranger|canada|dubai|europe)\b", "promet une bourse, un emploi ou un voyage"),
    ("fausse_offre", r"\bfrais (de |d')?(dossier|traitement|inscription|visa|billet|formation)\b",
     "demande de payer des frais d'avance"),
    ("faux_gain", r"\b(gagn(e|es|ez|ant|ants)|felicitations?|tirage|loterie|lots?|grand jeu|tombola)\b",
     "annonce un gain que tu n'as pas demandé"),
    ("faux_gain", r"\bpour (retirer|recevoir|reclamer|toucher)\b.{0,60}\b(payer?|payez|frais|envoie[rz]?)\b|"
     r"\b(payer?|payez|frais|envoie[rz]?)\b.{0,40}\bpour (retirer|recevoir|reclamer|toucher)\b",
     "demande de payer pour recevoir un gain"),
    ("investissement_miracle", r"\b(investi\w*|placement|trading|trade|forex|crypto\w*|tontine|parrain\w*|capital|"
     r"plateforme)\b", "parle d'un placement d'argent"),
    ("investissement_miracle", r"(\d+ ?% |\d+ ?(f|fcfa)? par (jour|semaine)|doubl\w*|rendement|benefices? garanti|"
     r"sans rien faire|frais de retrait)", "promet de faire grossir ton argent"),
    ("usurpation_proche", r"\b(nouveau (num|numero)|change de (num|numero)|c'?est moi|c moi|c'?est ton (chef|patron|fils|frere))\b",
     "se présente comme un proche avec un autre numéro"),
    ("usurpation_proche", r"\b(achete|envoie|depose|transfere|prete)\w*[- ]moi\b|\bfais[- ]moi un (depot|transfert)\b|"
     r"\bcartes? de recharge\b",
     "te demande d'envoyer de l'argent ou du crédit"),
]
_REGLES = [(c, re.compile(m), i) for c, m, i in REGLES]
URGENCE = re.compile(r"\b(urgent|urgence|immediatement|vite|dans les \d+ ?(h|heures|minutes)|avant ce soir|dernier delai)\b")


def analyser_sans_ia(texte: str) -> dict:
    """Verdict de repli, au même format que ia.analyser(), avec mode_degrade=True."""
    simple = _sans_accents(texte)
    trouves: dict[str, list[str]] = {}
    for categorie, motif, indice in _REGLES:
        if motif.search(simple):
            trouves.setdefault(categorie, []).append(indice)
    signaux = verifications(texte)

    if trouves:
        # La catégorie qui a le plus de règles touchées ; à égalité, l'ordre de REGLES.
        categorie = max(trouves, key=lambda c: len(trouves[c]))
        indices = trouves[categorie][:]
        if URGENCE.search(simple):
            indices.append("te presse d'agir vite")
        forts = len(indices) + sum(1 for s in signaux if s.force == "fort")
        verdict = {"categorie": categorie, "confiance": "moyenne" if forts >= 2 else "faible", "indices": indices}
    else:
        verdict = {"categorie": "aucune", "confiance": "faible", "indices": []}

    resultat = completer(verdict, repli=False, signaux=signaux)
    # Jamais de certitude sans l'IA.
    if resultat["confiance"] == "haute":
        resultat["confiance"] = "moyenne" if resultat["categorie"] != "aucune" else "faible"
    resultat["mode_degrade"] = True
    return resultat
