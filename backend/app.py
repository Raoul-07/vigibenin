"""Serveur HTTP de VigiBénin.

    python3 -m backend            # http://localhost:8000

Routes :
  POST /api/analyser          { "texte": "…" } -> verdict (#8, #12, #15). Ne stocke rien.
  GET  /api/signalements      signalements par commune, format de web/donnees-demo.json (#13, #15)
  POST /api/signaler          { "categorie": "…", "commune": "…" } -> signalement anonyme depuis la page web
  GET  /api/alertes?commune=  ce qui circule dans une commune : alertes en cours (24 h) et semaine
  GET  /api/sante             état du service (pour l'hébergeur et le voyant de la page)
  GET  /webhook/whatsapp      vérification du webhook par Meta (#6)
  POST /webhook/whatsapp      messages WhatsApp, signature X-Hub-Signature-256 vérifiée (#6)
  POST /webhook/telegram      messages Telegram, en-tête secret vérifié (#23)
  /                           page web (web/), /contenu (textes du bot), /audio (fongbé, #17)
"""

from __future__ import annotations

import json
import logging
import threading
from collections import OrderedDict
from contextlib import asynccontextmanager

from fastapi import BackgroundTasks, FastAPI, Query, Request
from fastapi.responses import JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles

from ia.classifieur import CATEGORIES

from . import communes
from .canaux.telegram import Telegram
from .canaux.whatsapp import WhatsApp
from .config import RACINE, Config, ia_configuree
from .conversation import Conversation, Evenement, LimiteDebit, Reponse
from .donnees import Donnees
from .textes import nom_categorie, texte
from .verifier import verifier

journal = logging.getLogger("vigibenin")
# Au-delà, on refuse : un message d'arnaque tient en quelques centaines de caractères.
LONGUEUR_MAX_REQUETE = 10_000


class Service:
    """Tout ce dont les routes ont besoin, construit une fois au démarrage."""

    def __init__(self, config: Config, donnees: Donnees | None, verificateur=None):
        self.config = config
        self.donnees = donnees
        self.verificateur = verificateur or (lambda t: verifier(t, delai=config.delai_total))
        self.conversation = Conversation(config, donnees, self.verificateur)
        self.canaux: dict = {}
        if "whatsapp" in config.canaux:
            self.canaux["whatsapp"] = WhatsApp(config)
        if "telegram" in config.canaux:
            self.canaux["telegram"] = Telegram(config)
        self.conversation.canaux = self.canaux
        self._deja_vus: OrderedDict[str, None] = OrderedDict()
        self._verrou = threading.Lock()

    def nouveau(self, canal: str, id_: str) -> bool:
        """Meta et Telegram peuvent renvoyer le même message : on ne le traite qu'une fois."""
        cle = f"{canal}:{id_}"
        with self._verrou:
            if cle in self._deja_vus:
                return False
            self._deja_vus[cle] = None
            if len(self._deja_vus) > 5000:
                self._deja_vus.popitem(last=False)
        return True

    def recevoir(self, ev: Evenement) -> None:
        """Traite un événement et envoie les réponses sur son canal. Ne lève jamais."""
        canal = self.canaux[ev.canal]
        try:
            self.conversation.traiter(ev, lambda reponse: canal.envoyer(ev.utilisateur, reponse))
        except Exception as e:
            journal.error("échec du traitement canal=%s : %s", ev.canal, type(e).__name__)
            try:
                canal.envoyer(ev.utilisateur, Reponse(texte("messages.erreur")))
            except Exception:
                pass


def construire(config: Config | None = None, verificateur=None) -> Service:
    config = config or Config.depuis_environnement()
    donnees = None
    problemes = config.verifier()
    if problemes:
        for p in problemes:
            journal.warning("signalements et alertes désactivés : %s", p)
    else:
        donnees = Donnees(config.base, config.sel, config.cle_chiffrement)
    journal.info("canaux actifs : %s", ", ".join(config.canaux) or "aucun (page web seulement)")
    if not ia_configuree():
        journal.warning("aucune IA configurée dans .env : toutes les vérifications passent en mode dégradé")
    return Service(config, donnees, verificateur)


def _ip(requete: Request, config: Config) -> str:
    if config.derriere_proxy:
        # Chez Render, le dernier élément de X-Forwarded-For est un de ses proxys, partagé par
        # tous les visiteurs : on lit d'abord l'en-tête que Cloudflare écrase lui-même.
        for entete in config.entetes_ip:
            valeur = requete.headers.get(entete, "").strip()
            if valeur:
                return valeur
        # Le client peut écrire ce qu'il veut au début de X-Forwarded-For ; le proxy de
        # l'hébergeur ajoute l'IP réelle à la fin. On prend donc le dernier élément.
        transmis = requete.headers.get("x-forwarded-for", "")
        if transmis:
            return transmis.split(",")[-1].strip()
    return requete.client.host if requete.client else "?"


def creer_app(service: Service | None = None) -> FastAPI:
    service = service or construire()
    config = service.config

    @asynccontextmanager
    async def cycle_de_vie(_app):
        # En production (URL publique connue), Telegram apprend seul où envoyer les messages.
        if "telegram" in service.canaux and config.url_publique:
            threading.Thread(target=service.canaux["telegram"].declarer_webhook, daemon=True).start()
        yield

    app = FastAPI(title="VigiBénin", docs_url=None, redoc_url=None, openapi_url=None, lifespan=cycle_de_vie)
    debit_web = LimiteDebit(config.limite_par_minute)
    debit_signalements = LimiteDebit(5)   # un humain ne signale pas 5 arnaques par minute

    @app.middleware("http")
    async def entetes_securite(requete: Request, suite):
        reponse = await suite(requete)
        reponse.headers["X-Content-Type-Options"] = "nosniff"
        reponse.headers["Referrer-Policy"] = "no-referrer"
        reponse.headers["X-Frame-Options"] = "DENY"
        chemin = requete.url.path
        if chemin.startswith("/api/"):
            reponse.headers["Cache-Control"] = "no-store"
        elif chemin.endswith("/") or chemin.endswith(".html"):
            # La page est toujours revalidée : elle appelle CSS et JS avec ?v=N, donc une
            # nouvelle mise en ligne est vue tout de suite (le reste peut rester en cache).
            reponse.headers["Cache-Control"] = "no-cache"
        return reponse

    # ---------- API de la page web ----------

    @app.post("/api/analyser")
    def analyser(requete: Request, corps: dict):
        if not debit_web.autoriser(_ip(requete, config)):
            return JSONResponse({"erreur": "trop_de_requetes"}, status_code=429, headers={"Retry-After": "60"})
        t = corps.get("texte")
        if not isinstance(t, str):
            return JSONResponse({"erreur": "champ « texte » attendu"}, status_code=400)
        if not t.strip():
            return JSONResponse({"erreur": "texte vide"}, status_code=400)
        if len(t) > LONGUEUR_MAX_REQUETE:
            return JSONResponse({"erreur": "message trop long"}, status_code=413)
        return service.verificateur(t)

    @app.get("/api/signalements")
    def signalements(jours: int = Query(7, ge=1, le=90)):
        if service.donnees is None:
            return JSONResponse({"erreur": "signalements indisponibles"}, status_code=503)
        return service.donnees.resume(jours)

    @app.post("/api/signaler")
    def signaler(requete: Request, corps: dict):
        """Signalement anonyme depuis la page : mêmes règles que le bot (#13).
        On garde la catégorie, la commune et l'heure. L'IP ne sert qu'à éviter les doublons :
        elle n'est jamais écrite, seulement une empreinte salée effacée après 24 h."""
        if service.donnees is None:
            return JSONResponse({"erreur": "signalements indisponibles"}, status_code=503)
        ip = _ip(requete, config)
        if not debit_signalements.autoriser(ip):
            return JSONResponse({"erreur": "trop_de_requetes"}, status_code=429, headers={"Retry-After": "60"})
        categorie, commune = corps.get("categorie"), corps.get("commune")
        # isinstance d'abord : une liste ou un objet JSON n'est pas cherchable dans un dict (erreur 500).
        if not isinstance(categorie, str) or categorie not in CATEGORIES or categorie == "aucune":
            return JSONResponse({"erreur": "type d'arnaque inconnu"}, status_code=400)
        if not isinstance(commune, str) or commune not in communes.COMMUNES:
            return JSONResponse({"erreur": "commune inconnue"}, status_code=400)
        nouveau = service.donnees.signaler("web", ip, categorie, commune)
        if nouveau:
            journal.info("signalement categorie=%s commune=%s canal=web", categorie, commune)
            service.conversation.peut_etre_alerter(commune, categorie)
        return {"ok": True, "deja_signale": not nouveau,
                "categorie_nom": nom_categorie(categorie), "commune_nom": communes.nom(commune)}

    @app.get("/api/alertes")
    def alertes(commune: str = Query(..., max_length=60)):
        """Ce qui circule dans une commune. « Alerte » = même seuil que les alertes du bot (#14)."""
        if service.donnees is None:
            return JSONResponse({"erreur": "signalements indisponibles"}, status_code=503)
        if commune not in communes.COMMUNES:
            return JSONResponse({"erreur": "commune inconnue"}, status_code=404)
        fenetre = config.fenetre_alerte_h
        en_cours, semaine = [], {}
        for categorie in CATEGORIES:
            if categorie == "aucune":
                continue
            n_semaine = service.donnees.compter(commune, categorie, 24 * 7)
            if n_semaine:
                semaine[categorie] = n_semaine
            n = service.donnees.compter(commune, categorie, fenetre)
            if n >= config.seuil_alerte:
                en_cours.append({"categorie": categorie, "nom": nom_categorie(categorie), "signalements": n,
                                 "question_a_poser": CATEGORIES[categorie].get("question_a_poser") or ""})
        en_cours.sort(key=lambda a: -a["signalements"])
        return {"commune": commune, "nom": communes.nom(commune), "fenetre_h": fenetre,
                "seuil": config.seuil_alerte, "alertes": en_cours, "semaine": semaine}

    @app.get("/api/sante")
    def sante():
        return {"ok": True, "canaux": sorted(service.canaux), "signalements": service.donnees is not None,
                "ia": ia_configuree()}

    # ---------- WhatsApp (#6) ----------

    @app.get("/webhook/whatsapp")
    def whatsapp_verification(mode: str | None = Query(None, alias="hub.mode"),
                              jeton: str | None = Query(None, alias="hub.verify_token"),
                              defi: str | None = Query(None, alias="hub.challenge")):
        wa = service.canaux.get("whatsapp")
        reponse = wa.verifier_abonnement(mode, jeton, defi) if wa else None
        if reponse is None:
            return PlainTextResponse("interdit", status_code=403)
        return PlainTextResponse(reponse)

    @app.post("/webhook/whatsapp")
    async def whatsapp_messages(requete: Request, taches: BackgroundTasks):
        wa = service.canaux.get("whatsapp")
        brut = await requete.body()
        if wa is None or not wa.verifier_signature(brut, requete.headers.get("x-hub-signature-256")):
            journal.warning("webhook WhatsApp refusé : signature absente ou invalide")
            return Response(status_code=401)
        try:
            donnees = json.loads(brut)
        except json.JSONDecodeError:
            return Response(status_code=400)
        # On répond 200 tout de suite (sinon Meta renvoie le message) et on traite ensuite.
        for id_, ev in wa.lire(donnees):
            if service.nouveau("whatsapp", id_):
                taches.add_task(service.recevoir, ev)
        return Response(status_code=200)

    # ---------- Telegram (#23) ----------

    @app.post("/webhook/telegram")
    async def telegram_messages(requete: Request, taches: BackgroundTasks):
        tg = service.canaux.get("telegram")
        if tg is None or not tg.verifier_secret(requete.headers.get("x-telegram-bot-api-secret-token")):
            return Response(status_code=401)
        try:
            maj = await requete.json()
        except json.JSONDecodeError:
            return Response(status_code=400)
        for id_, ev in tg.lire(maj):
            if service.nouveau("telegram", id_):
                taches.add_task(service.recevoir, ev)
        return Response(status_code=200)

    # ---------- Fichiers statiques ----------
    # Mêmes chemins qu'avec `python3 -m http.server` à la racine : /contenu, /audio, et la page à /.
    app.mount("/contenu", StaticFiles(directory=RACINE / "contenu"), name="contenu")
    if (RACINE / "audio").is_dir():
        app.mount("/audio", StaticFiles(directory=RACINE / "audio"), name="audio")
    app.mount("/", StaticFiles(directory=RACINE / "web", html=True), name="web")
    return app
