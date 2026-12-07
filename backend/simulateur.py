"""Simulateur du bot dans le terminal : le même bot que sur Telegram ou WhatsApp, sans compte.

    .venv/bin/python -m backend.simulateur

- Même moteur de conversation (backend/conversation.py), mêmes textes, mêmes boutons.
- IA : celle de .env si une clé est configurée, sinon le mode dégradé (le bot le dit).
- Base de données temporaire, en mémoire : rien n'est écrit, rien ne touche les vraies données.
- Plusieurs personnes : `/personne 2` pour changer de téléphone. Utile pour jouer le scénario
  complet : la personne 1 s'abonne, les personnes 2 et 3 signalent, la personne 1 reçoit l'alerte.

Pour appuyer sur un bouton, tape son numéro. Colle le message à vérifier sur une seule ligne.
"""

from __future__ import annotations

import logging
import re
import secrets
import sys
import threading

from cryptography.fernet import Fernet

from .app import construire
from .config import Config, ia_configuree
from .conversation import Evenement, Reponse
from .textes import texte

GRAS, ITALIQUE, GRIS, FIN = ("\033[1m", "\033[3m", "\033[2m", "\033[0m") if sys.stdout.isatty() else ("",) * 4


def en_terminal(t: str) -> str:
    t = re.sub(r"\*([^*\n]+)\*", rf"{GRAS}\1{FIN}", t)
    return re.sub(r"(?<!\w)_([^_\n]+)_(?!\w)", rf"{ITALIQUE}\1{FIN}", t)


class Terminal:
    """Canal « simulateur » : affiche ce que le téléphone afficherait."""

    def __init__(self):
        self.personne = "1"
        self.choix: list[str] = []   # ids des boutons du dernier message de la personne active
        self._verrou = threading.Lock()

    def envoyer(self, utilisateur: str, reponse: Reponse) -> None:
        with self._verrou:
            autre = utilisateur != self.personne
            prefixe = f"{GRIS}[sur le téléphone de la personne {utilisateur}]{FIN}\n" if autre else ""
            print(f"\n{prefixe}🤖 {en_terminal(reponse.texte)}")
            boutons = reponse.boutons or reponse.liste
            if boutons and not autre:
                self.choix = [b.id for b in boutons]
                for i, b in enumerate(boutons, 1):
                    print(f"   [{i}] {b.titre}")
            if reponse.audio:
                print(f"   🔊 (audio : audio/{reponse.audio}.ogg)")

    def envoyer_alerte(self, utilisateur: str, commune: str, categorie: str) -> None:
        from .conversation import texte_alerte
        self.envoyer(utilisateur, Reponse(texte_alerte(commune, categorie)))


def main() -> None:
    logging.basicConfig(level=logging.WARNING, format=f"{GRIS}%(name)s : %(message)s{FIN}")
    config = Config.depuis_environnement()
    # Base en mémoire et clés jetables : le simulateur n'écrit jamais dans les vraies données.
    config.base = ":memory:"
    config.sel = secrets.token_urlsafe(32)
    config.cle_chiffrement = Fernet.generate_key().decode()
    config.canaux = []
    service = construire(config)
    terminal = Terminal()
    service.canaux["simulateur"] = terminal
    service.conversation.canaux = service.canaux

    ia = "IA configurée dans .env" if ia_configuree() else "pas de clé d'IA : mode dégradé"
    print(f"{GRAS}Simulateur VigiBénin{FIN} ({ia}, seuil d'alerte : {config.seuil_alerte})")
    print(f"{GRIS}Écris comme sur ton téléphone. Numéro = appuyer sur un bouton. "
          f"/personne N = changer de téléphone. /quitter pour sortir.{FIN}")
    while True:
        try:
            ligne = input(f"\n{GRAS}personne {terminal.personne} >{FIN} ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if not ligne:
            continue
        if ligne in ("/quitter", "/q"):
            return
        commande = re.fullmatch(r"/personne\s+(\w+)", ligne)
        if commande:
            terminal.personne, terminal.choix = commande.group(1), []
            print(f"{GRIS}Tu es maintenant la personne {terminal.personne}.{FIN}")
            continue
        ev = Evenement("simulateur", terminal.personne)
        if ligne.isdigit() and 1 <= int(ligne) <= len(terminal.choix):
            ev.choix = terminal.choix[int(ligne) - 1]
        else:
            ev.texte = ligne
        terminal.choix = []
        service.recevoir(ev)


if __name__ == "__main__":
    main()
