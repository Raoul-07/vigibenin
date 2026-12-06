"""Conversation du bot, indépendante du canal (#6, #8, #13, #14).

Un adaptateur (WhatsApp, Telegram…) traduit ce qu'il reçoit en `Evenement`, appelle
`Conversation.traiter()` et envoie chaque `Reponse` produite, à sa façon (boutons,
liste, audio). Le cœur ne connaît aucun canal.

Mémoire de conversation : en RAM seulement, sous une empreinte de l'utilisateur, et
seulement ce qu'il faut pour les boutons : la catégorie du dernier verdict, l'étape
en cours (choix de commune). Jamais le texte du message (règle 1).
"""

from __future__ import annotations

import hashlib
import logging
import re
import secrets
import threading
import time
import unicodedata
from collections import deque
from dataclasses import dataclass, field
from typing import Callable, Protocol

from ia.classifieur import CATEGORIES

from . import communes
from .config import RACINE, Config
from .donnees import Donnees
from .textes import TEXTES, formater_verdict, nom_categorie, niveau, texte
from .verifier import TexteVide, verifier

journal = logging.getLogger("vigibenin.conversation")
DOSSIER_AUDIO = RACINE / "audio"


@dataclass
class Bouton:
    id: str
    titre: str


@dataclass
class Reponse:
    texte: str = ""
    boutons: list[Bouton] = field(default_factory=list)   # 3 au plus (limite WhatsApp)
    liste: list[Bouton] = field(default_factory=list)     # 10 lignes au plus (limite WhatsApp)
    titre_liste: str = ""                                  # texte du bouton qui ouvre la liste
    audio: str | None = None                               # catégorie : audio/{categorie}.ogg (#17)


@dataclass
class Evenement:
    canal: str            # "whatsapp", "telegram", …
    utilisateur: str      # identifiant du canal ; jamais journalisé
    texte: str | None = None
    choix: str | None = None   # id du bouton ou de la ligne de liste choisie
    non_gere: bool = False     # image, vocal, sticker… (on ne lit que le texte)


class Canal(Protocol):
    def envoyer(self, utilisateur: str, reponse: Reponse) -> None: ...
    def envoyer_alerte(self, utilisateur: str, commune: str, categorie: str) -> None: ...


@dataclass
class Session:
    expire: float
    categorie: str | None = None   # catégorie du dernier verdict (pour « Signaler »)
    signale: bool = False
    etape: str | None = None       # "signaler" ou "abonner" : on attend une commune


def _simplifier(t: str) -> str:
    t = "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9/ ]+", " ", t).strip()


SALUTATIONS = {"bonjour", "bonsoir", "salut", "hello", "hi", "coucou", "bjr", "slt", "start", "/start", "menu"}
COMMANDES = {
    "stop": "stop", "arret": "stop", "arreter": "stop", "desabonner": "stop", "/stop": "stop",
    "donnees": "donnees", "donnee": "donnees", "confidentialite": "donnees", "/donnees": "donnees",
    "aide": "aide", "help": "aide", "/aide": "aide", "/help": "aide",
    "alertes": "abonner", "alerte": "abonner", "/alertes": "abonner",
    "signaler": "signaler", "/signaler": "signaler",
}


class LimiteDebit:
    """Au plus `n` actions par minute et par clé, en mémoire."""

    def __init__(self, n: int):
        self.n = n
        self._traces: dict[str, deque] = {}
        self._verrou = threading.Lock()

    def autoriser(self, cle: str) -> bool:
        t = time.monotonic()
        with self._verrou:
            if len(self._traces) > 10_000:  # ménage
                self._traces = {k: v for k, v in self._traces.items() if v and t - v[-1] < 60}
            q = self._traces.setdefault(cle, deque())
            while q and t - q[0] > 60:
                q.popleft()
            if len(q) >= self.n:
                return False
            q.append(t)
            return True


class Conversation:
    def __init__(self, config: Config, donnees: Donnees | None, verificateur: Callable[[str], dict] | None = None):
        self.config = config
        self.donnees = donnees
        self.canaux: dict[str, Canal] = {}
        self._verifier = verificateur or (lambda t: verifier(t, delai=config.delai_total))
        self._sessions: dict[str, Session] = {}
        self._verrou = threading.Lock()
        self._sel_session = secrets.token_bytes(16)  # change à chaque démarrage : rien n'est réversible
        self._debit = LimiteDebit(config.limite_par_minute)

    # ---------- Session en mémoire ----------

    def _cle(self, ev: Evenement) -> str:
        return hashlib.sha256(self._sel_session + f"{ev.canal}:{ev.utilisateur}".encode()).hexdigest()

    def _session(self, ev: Evenement) -> tuple[Session, bool]:
        """Renvoie (session, nouvelle)."""
        t = time.time()
        with self._verrou:
            if len(self._sessions) > 10_000:
                self._sessions = {k: s for k, s in self._sessions.items() if s.expire > t}
            cle = self._cle(ev)
            s = self._sessions.get(cle)
            nouvelle = s is None or s.expire < t
            if nouvelle:
                s = self._sessions[cle] = Session(expire=0)
            s.expire = t + self.config.duree_session_h * 3600
            return s, nouvelle

    # ---------- Entrée ----------

    def traiter(self, ev: Evenement, envoyer: Callable[[Reponse], None]) -> None:
        """Traite un message ou un bouton, et envoie les réponses dans l'ordre."""
        session, nouvelle = self._session(ev)
        commande = None
        if ev.texte is not None and not ev.choix:
            simple = _simplifier(ev.texte)
            if simple in SALUTATIONS:
                commande = "accueil"
            else:
                commande = COMMANDES.get(simple)

        # Règle 4 : le bot dit ce qu'il garde dès le premier message.
        if nouvelle or commande == "accueil":
            envoyer(Reponse(texte("messages.accueil")))
            envoyer(Reponse(texte("messages.accueil_suite")))
            if commande == "accueil":
                return

        if ev.choix:
            return self._choix(ev, session, envoyer)
        if commande:
            return self._commande(commande, ev, session, envoyer)
        if ev.non_gere:
            return envoyer(Reponse(texte("messages.type_non_gere")))
        if session.etape and ev.texte:
            commune = communes.trouver(ev.texte)
            if commune:
                return self._commune_choisie(commune, ev, session, envoyer)
            if len(ev.texte) < 40:  # un nom de commune mal écrit, pas un message à vérifier
                return envoyer(Reponse(texte("signalement.commune_inconnue")))
            session.etape = None   # sinon, c'est un nouveau message à vérifier
        return self._verifier_message(ev, session, envoyer)

    # ---------- Vérification (#8) ----------

    def _verifier_message(self, ev: Evenement, session: Session, envoyer) -> None:
        if not ev.texte or not ev.texte.strip():
            return envoyer(Reponse(texte("messages.message_vide")))
        if not self._debit.autoriser(self._cle(ev)):
            return envoyer(Reponse(texte("messages.trop_vite")))
        envoyer(Reponse(texte("messages.analyse_en_cours")))
        try:
            verdict = self._verifier(ev.texte)
        except TexteVide:
            return envoyer(Reponse(texte("messages.message_vide")))
        except Exception:
            journal.exception("échec de la vérification")
            return envoyer(Reponse(texte("messages.erreur")))
        session.categorie = verdict["categorie"]
        session.signale = False
        session.etape = None
        envoyer(Reponse(formater_verdict(verdict), boutons=self._boutons(verdict)))

    def _boutons(self, verdict: dict) -> list[Bouton]:
        b = TEXTES["boutons"]
        ids = list(b["par_niveau"][niveau(verdict)])
        if verdict["categorie"] == "aucune" and "signaler" in ids:
            ids.remove("signaler")   # rien à signaler sans type d'arnaque
        if self.donnees is None:
            ids = [i for i in ids if i not in ("signaler", "abonner")]
        return [Bouton(b[i]["id"], b[i]["titre"]) for i in ids]

    # ---------- Boutons et commandes ----------

    def _choix(self, ev: Evenement, session: Session, envoyer) -> None:
        if ev.choix.startswith("commune:"):
            id_ = ev.choix.split(":", 1)[1]
            if id_ == communes.AUTRE:
                return envoyer(Reponse(texte("signalement.autre_commune")))
            if id_ in communes.COMMUNES:
                return self._commune_choisie(id_, ev, session, envoyer)
            return envoyer(Reponse(texte("signalement.commune_inconnue")))
        if ev.choix == "ecouter_fongbe":
            return self._fongbe(session, envoyer)
        if ev.choix in ("signaler", "abonner"):
            return self._commande(ev.choix, ev, session, envoyer)
        envoyer(Reponse(texte("messages.aide")))

    def _commande(self, commande: str, ev: Evenement, session: Session, envoyer) -> None:
        if commande == "aide":
            return envoyer(Reponse(texte("messages.aide")))
        if commande == "donnees":
            return envoyer(Reponse(texte("messages.confidentialite")))
        if commande in ("signaler", "abonner", "stop") and self.donnees is None:
            return envoyer(Reponse(texte("signalement.indisponible")))
        if commande == "stop":
            session.etape = None
            efface = self.donnees.desabonner(ev.canal, ev.utilisateur)
            return envoyer(Reponse(texte("abonnement.stop" if efface else "abonnement.pas_abonne")))
        if commande == "signaler":
            if not session.categorie or session.categorie == "aucune":
                return envoyer(Reponse(texte("signalement.rien_a_signaler")))
            if session.signale:
                return envoyer(Reponse(texte("signalement.deja_signale")))
            session.etape = "signaler"
            return envoyer(self._liste_communes(texte("signalement.choisir_commune")))
        if commande == "abonner":
            session.etape = "abonner"
            return envoyer(self._liste_communes(texte("abonnement.choisir_commune")))

    @staticmethod
    def _liste_communes(question: str) -> Reponse:
        lignes = [Bouton(f"commune:{c}", communes.nom(c)) for c in communes.PRINCIPALES]
        lignes.append(Bouton(f"commune:{communes.AUTRE}", "Autre commune"))
        return Reponse(question, liste=lignes, titre_liste=texte("signalement.bouton_liste"))

    def _commune_choisie(self, commune: str, ev: Evenement, session: Session, envoyer) -> None:
        etape, session.etape = session.etape, None
        nom = communes.nom(commune)
        if etape == "abonner":
            self.donnees.abonner(ev.canal, ev.utilisateur, commune)
            journal.info("abonnement commune=%s canal=%s", commune, ev.canal)
            return envoyer(Reponse(texte("abonnement.confirme", commune=nom)))
        if etape == "signaler" and session.categorie and session.categorie != "aucune":
            categorie = session.categorie
            if not self.donnees.signaler(ev.canal, ev.utilisateur, categorie, commune):
                session.signale = True
                return envoyer(Reponse(texte("signalement.deja_signale")))
            session.signale = True
            journal.info("signalement categorie=%s commune=%s", categorie, commune)
            envoyer(Reponse(texte("signalement.merci", categorie_nom=nom_categorie(categorie), commune=nom)))
            return self._peut_etre_alerter(commune, categorie)
        envoyer(Reponse(texte("messages.aide")))

    def _fongbe(self, session: Session, envoyer) -> None:
        categorie = session.categorie
        if categorie and (DOSSIER_AUDIO / f"{categorie}.ogg").is_file():
            return envoyer(Reponse(texte("fongbe.envoi"), audio=categorie))
        envoyer(Reponse(texte("fongbe.indisponible")))

    # ---------- Alertes (#14) ----------

    def _peut_etre_alerter(self, commune: str, categorie: str) -> None:
        c = self.config
        if self.donnees.alerte_a_envoyer(commune, categorie, c.seuil_alerte, c.fenetre_alerte_h):
            # Envoi en arrière-plan : la personne qui signale n'attend pas les autres.
            threading.Thread(target=self.diffuser_alerte, args=(commune, categorie), daemon=True).start()

    def diffuser_alerte(self, commune: str, categorie: str) -> int:
        """Envoie l'alerte à chaque abonné de la commune. Renvoie le nombre d'envois réussis."""
        envoyes = 0
        for canal, utilisateur in self.donnees.abonnes(commune):
            adaptateur = self.canaux.get(canal)
            if adaptateur is None:
                continue
            try:
                adaptateur.envoyer_alerte(utilisateur, commune, categorie)
                envoyes += 1
            except Exception as e:
                journal.warning("alerte non envoyée canal=%s : %s", canal, type(e).__name__)
        journal.info("alerte commune=%s categorie=%s envois=%d", commune, categorie, envoyes)
        return envoyes


def texte_alerte(commune: str, categorie: str) -> str:
    """Alerte en texte libre (Telegram, ou WhatsApp dans la fenêtre de 24 h)."""
    return texte("alerte.texte_libre", commune=communes.nom(commune), categorie_nom=nom_categorie(categorie),
                 question_a_poser=question_a_poser(categorie))


def question_a_poser(categorie: str) -> str:
    return CATEGORIES[categorie]["question_a_poser"] or ""
