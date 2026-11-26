"""Vérifie data/messages_test.jsonl (issue #5).

- format : id unique, texte non vide, categorie_attendue connue de taxonomie.json
- quotas : au moins 5 messages par catégorie d'arnaque, 10 messages légitimes
- règle 6 du README : numéros fictifs (01 00 00 xx xx) et domaines .example seulement

Usage : python3 data/verifier_messages.py
"""

import json
import re
import sys
from collections import Counter
from pathlib import Path

DOSSIER = Path(__file__).parent
MIN_PAR_ARNAQUE = 5
MIN_LEGITIMES = 10
DIFFICULTES = {"facile", "moyenne", "difficile"}

# Numéro béninois à 10 chiffres (01 + 8 chiffres), avec ou sans +229 et espaces.
NUMERO = re.compile(r"(?:\+229[\s.]?)?\b01(?:[\s.]?\d{2}){4}\b")
NUMERO_FICTIF = re.compile(r"^010000\d{4}$")
# Nom de domaine (aussi dans les adresses e-mail et les liens).
DOMAINE = re.compile(r"\b(?:[a-z0-9-]+\.)+[a-z]{2,}\b", re.IGNORECASE)


def main() -> int:
    taxonomie = json.loads((DOSSIER / "taxonomie.json").read_text(encoding="utf-8"))
    categories = {c["id"] for c in taxonomie["categories"]}
    erreurs = []
    ids = Counter()
    par_categorie = Counter()

    lignes = (DOSSIER / "messages_test.jsonl").read_text(encoding="utf-8").splitlines()
    for numero_ligne, ligne in enumerate(lignes, start=1):
        if not ligne.strip():
            continue
        lieu = f"ligne {numero_ligne}"
        try:
            message = json.loads(ligne)
        except json.JSONDecodeError as e:
            erreurs.append(f"{lieu} : JSON invalide ({e})")
            continue

        ids[message.get("id")] += 1
        texte = message.get("texte", "")
        categorie = message.get("categorie_attendue")
        if not texte.strip():
            erreurs.append(f"{lieu} : texte vide")
        if categorie not in categories:
            erreurs.append(f"{lieu} : catégorie inconnue {categorie!r}")
        par_categorie[categorie] += 1
        if message.get("difficulte") not in DIFFICULTES:
            erreurs.append(f"{lieu} : difficulte doit être {sorted(DIFFICULTES)}")

        for trouve in NUMERO.findall(texte):
            chiffres = re.sub(r"\D", "", trouve).removeprefix("229")
            if not NUMERO_FICTIF.match(chiffres):
                erreurs.append(f"{lieu} : numéro non fictif {trouve!r} (utiliser 01 00 00 xx xx)")
        for domaine in DOMAINE.findall(texte):
            if not domaine.lower().endswith(".example"):
                erreurs.append(f"{lieu} : domaine réel possible {domaine!r} (utiliser .example)")

    erreurs += [f"id en double : {i!r}" for i, n in ids.items() if n > 1]
    for categorie in sorted(categories):
        minimum = MIN_LEGITIMES if categorie == "aucune" else MIN_PAR_ARNAQUE
        if par_categorie[categorie] < minimum:
            erreurs.append(f"{categorie} : {par_categorie[categorie]} messages, il en faut {minimum}")

    for categorie in sorted(categories):
        print(f"{categorie:24} {par_categorie[categorie]:3}")
    print(f"{'total':24} {sum(par_categorie.values()):3}")

    if erreurs:
        print("\n" + "\n".join(erreurs), file=sys.stderr)
        return 1
    print("\nOK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
