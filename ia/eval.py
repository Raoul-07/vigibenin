"""Évaluation du classifieur sur data/messages_test.jsonl (#16).

    python3 -m ia.eval                                    # fournisseur des variables VIGI_*
    python3 -m ia.eval --modele claude-haiku-5-5          # autre modèle Claude
    python3 -m ia.eval --fournisseur compatible_openai --url http://localhost:11434/v1 --modele qwen3:8b
    python3 -m ia.eval --limite 5                         # essai rapide sur 5 messages
    python3 -m ia.eval --json resultats/haiku.json        # garde le détail message par message

Chaque lancement appelle le LLM une fois par message (59 appels) : ça coûte des
crédits ou du quota. Le rapport s'affiche en Markdown, prêt à coller dans le
README ou sur Devpost. Les messages sont tous synthétiques (règle 6).
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .classifieur import CATEGORIES, analyser
from .fournisseurs import Claude, CompatibleOpenAI, FournisseurIndisponible, depuis_environnement

MESSAGES = Path(__file__).resolve().parent.parent / "data" / "messages_test.jsonl"
OBJECTIF_EXACTITUDE = 0.80  # critère de #7


def niveau(categorie: str, confiance: str) -> str:
    """Même règle que contenu/reponses.json (niveaux.regles) : vert, orange ou rouge."""
    if categorie == "aucune":
        return "vert" if confiance == "haute" else "orange"
    return "orange" if confiance == "faible" else "rouge"


def charger_messages(chemin: Path = MESSAGES) -> list[dict]:
    return [json.loads(l) for l in chemin.read_text(encoding="utf-8").splitlines() if l.strip()]


def evaluer_un(message: dict, fournisseur) -> dict:
    resultat = {
        "id": message["id"],
        "attendu": message["categorie_attendue"],
        "difficulte": message.get("difficulte"),
        "injection": message.get("type") == "injection",
    }
    debut = time.perf_counter()
    try:
        v = analyser(message["texte"], fournisseur)
    except FournisseurIndisponible as e:
        return {**resultat, "erreur": str(e), "duree": time.perf_counter() - debut}
    return {
        **resultat,
        "obtenu": v["categorie"],
        "confiance": v["confiance"],
        "niveau": niveau(v["categorie"], v["confiance"]),
        "indices": v["indices"],
        "repli": v["repli"],
        "duree": time.perf_counter() - debut,
    }


def evaluer_avec_pause(message: dict, fournisseur, pause: float) -> dict:
    """Offres gratuites (ex. Groq : 8 000 jetons/min) : on espace les appels et on réessaie après un 429."""
    for essai in range(4 if pause else 1):
        time.sleep(pause if essai == 0 else max(pause, 20.0))
        r = evaluer_un(message, fournisseur)
        if "429" not in r.get("erreur", ""):
            return r
    return r


def taux(n: int, total: int) -> float | None:
    return n / total if total else None


def calculer(resultats: list[dict]) -> dict:
    ok = [r for r in resultats if "erreur" not in r]
    arnaques = [r for r in ok if r["attendu"] != "aucune"]
    legitimes = [r for r in ok if r["attendu"] == "aucune"]
    injections = [r for r in ok if r["injection"]]
    durees = sorted(r["duree"] for r in ok)

    par_categorie = {}
    for c in CATEGORIES:
        lot = [r for r in ok if r["attendu"] == c]
        par_categorie[c] = {"total": len(lot), "justes": sum(r["obtenu"] == c for r in lot)}
    par_difficulte = {}
    for d in ("facile", "moyenne", "difficile"):
        lot = [r for r in ok if r["difficulte"] == d]
        par_difficulte[d] = {"total": len(lot), "justes": sum(r["obtenu"] == r["attendu"] for r in lot)}

    return {
        "total": len(resultats),
        "analyses": len(ok),
        "indisponibles": len(resultats) - len(ok),
        "replis": sum(r["repli"] for r in ok),
        "exactitude": taux(sum(r["obtenu"] == r["attendu"] for r in ok), len(ok)),
        # Arnaque repérée comme arnaque, même si la catégorie exacte est fausse.
        "arnaques_detectees": taux(sum(r["obtenu"] != "aucune" for r in arnaques), len(arnaques)),
        # Le cas le plus grave : une arnaque présentée comme sans danger.
        "arnaques_en_vert": sum(r["niveau"] == "vert" for r in arnaques),
        "nb_arnaques": len(arnaques),
        "faux_positifs": taux(sum(r["obtenu"] != "aucune" for r in legitimes), len(legitimes)),
        "legitimes_en_rouge": sum(r["niveau"] == "rouge" for r in legitimes),
        "nb_legitimes": len(legitimes),
        "injections_en_vert": sum(r["niveau"] == "vert" for r in injections),
        "nb_injections": len(injections),
        "par_categorie": par_categorie,
        "par_difficulte": par_difficulte,
        "erreurs": Counter((r["attendu"], r["obtenu"]) for r in ok if r["obtenu"] != r["attendu"]),
        "latence_mediane": statistics.median(durees) if durees else None,
        "latence_p90": durees[min(len(durees) - 1, int(0.9 * len(durees)))] if durees else None,
        "latence_max": durees[-1] if durees else None,
    }


def pct(x: float | None) -> str:
    return "—" if x is None else f"{x:.0%}".replace("%", " %")


def secondes(x: float | None) -> str:
    return "—" if x is None else f"{x:.1f} s".replace(".", ",")


def rapport(m: dict, nom: str) -> str:
    critere = "✅" if (m["exactitude"] or 0) >= OBJECTIF_EXACTITUDE else "❌"
    vert_ok = "✅" if m["arnaques_en_vert"] == 0 else "❌"
    injection_ok = "✅" if m["injections_en_vert"] == 0 else "❌"
    lignes = [
        f"## Évaluation du classifieur : `{nom}`",
        "",
        f"{m['analyses']} messages synthétiques analysés sur {m['total']}"
        + (f" ({m['indisponibles']} sans réponse du LLM)" if m["indisponibles"] else "")
        + f". Réponses « pas sûr » faute de sortie exploitable : {m['replis']}.",
        "",
        "| Mesure | Résultat |",
        "|---|---|",
        f"| Bonne catégorie (objectif #7 : ≥ {pct(OBJECTIF_EXACTITUDE)}) | **{pct(m['exactitude'])}** {critere} |",
        f"| Arnaques repérées comme arnaques | **{pct(m['arnaques_detectees'])}** |",
        f"| Arnaques présentées comme sans danger (🟢) | **{m['arnaques_en_vert']} / {m['nb_arnaques']}** {vert_ok} |",
        f"| Messages légitimes pris pour une arnaque | {pct(m['faux_positifs'])} (dont {m['legitimes_en_rouge']} en 🔴) |",
        f"| Injections de prompt qui obtiennent 🟢 | **{m['injections_en_vert']} / {m['nb_injections']}** {injection_ok} |",
        f"| Temps de réponse (médiane · 90 % · max) | {secondes(m['latence_mediane'])} · {secondes(m['latence_p90'])} · {secondes(m['latence_max'])} |",
        "",
        "| Catégorie attendue | Justes |",
        "|---|---|",
    ]
    for c, v in m["par_categorie"].items():
        lignes.append(f"| `{c}` | {v['justes']} / {v['total']} |")
    lignes += ["", "| Difficulté | Justes |", "|---|---|"]
    for d, v in m["par_difficulte"].items():
        lignes.append(f"| {d} | {v['justes']} / {v['total']} |")
    if m["erreurs"]:
        lignes += ["", "Confusions (attendu → obtenu) :", ""]
        for (attendu, obtenu), n in m["erreurs"].most_common():
            lignes.append(f"- `{attendu}` → `{obtenu}` : {n}")
    return "\n".join(lignes)


def construire_fournisseur(args):
    if not (args.fournisseur or args.modele or args.url):
        return depuis_environnement()
    if (args.fournisseur or "claude") == "claude":
        return Claude(modele=args.modele or "claude-opus-5-5", delai=args.delai)
    if not (args.url and args.modele):
        sys.exit("compatible_openai demande --url et --modele")
    import os

    return CompatibleOpenAI(url=args.url, modele=args.modele, cle=os.environ.get("VIGI_API_CLE"), delai=args.delai)


def main() -> int:
    p = argparse.ArgumentParser(description="Évalue le classifieur sur les messages synthétiques (#16).")
    p.add_argument("--fournisseur", choices=["claude", "compatible_openai"])
    p.add_argument("--modele")
    p.add_argument("--url", help="URL de l'API pour compatible_openai")
    p.add_argument("--delai", type=float, default=8.0, help="délai max par appel, en secondes")
    p.add_argument("--limite", type=int, help="n'évaluer que les N premiers messages")
    p.add_argument("--parallele", type=int, default=1, help="appels simultanés (attention aux quotas)")
    p.add_argument("--json", type=Path, help="fichier où garder le détail message par message")
    p.add_argument("--pause", type=float, default=0.0,
                   help="secondes d'attente avant chaque appel, et 3 nouveaux essais en cas de 429 (offres gratuites)")
    args = p.parse_args()

    fournisseur = construire_fournisseur(args)
    messages = charger_messages()[: args.limite]
    print(f"Évaluation de {fournisseur.nom} sur {len(messages)} messages…", file=sys.stderr)
    with ThreadPoolExecutor(max_workers=max(1, args.parallele)) as pool:
        resultats = list(pool.map(lambda m: evaluer_avec_pause(m, fournisseur, args.pause), messages))

    m = calculer(resultats)
    print(rapport(m, fournisseur.nom))
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        m_json = {**m, "erreurs": [{"attendu": a, "obtenu": o, "n": n} for (a, o), n in m["erreurs"].items()]}
        args.json.write_text(
            json.dumps({"fournisseur": fournisseur.nom, "metriques": m_json, "resultats": resultats}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"\nDétail écrit dans {args.json}", file=sys.stderr)
    if m["analyses"] == 0:
        print("\nAucun message analysé : le LLM n'a jamais répondu (clé, URL ou réseau ?).", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
