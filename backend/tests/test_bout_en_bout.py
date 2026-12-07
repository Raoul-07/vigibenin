"""Scénario de démo de bout en bout, sans compte Telegram ni Meta (#23, #6).

Le vrai serveur (uvicorn + FastAPI) tourne sur un port local. On lui envoie de vrais
webhooks en HTTP, comme Telegram et Meta le feraient. Les réponses du bot partent
vers de fausses API Telegram et Meta, qui enregistrent chaque appel et le refusent
s'il enfreint une règle documentée des vraies API (HTML Telegram mal formé, bouton
trop long, callback_data > 64 octets, liste de plus de 10 lignes…).

L'IA est mise en panne exprès : le scénario passe par le mode dégradé (#12), ce qui
le rend reproductible sans clé ni réseau.

    python3 -m unittest backend.tests.test_bout_en_bout -v
"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import socket
import threading
import time
import unittest
import urllib.error
import urllib.request
from html.parser import HTMLParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import uvicorn
from cryptography.fernet import Fernet

import ia
from backend.app import construire, creer_app
from backend.config import Config
from backend.textes import texte
from backend.verifier import verifier

ARNAQUE = ("Bonjour, j'ai envoyé 25 000 F sur ton numéro par erreur, c'était pour l'hôpital. "
           "Renvoie-les moi vite sur ce numéro stp.")


def panne(_texte):
    raise ia.FournisseurIndisponible("IA coupée pour le test")


# ---------- Règles des vraies API ----------

BALISES_TELEGRAM = {"b", "strong", "i", "em", "u", "ins", "s", "strike", "del", "a", "code", "pre",
                    "tg-spoiler", "span", "blockquote"}


class _VerifHTML(HTMLParser):
    """Refuse ce que le mode HTML de Telegram refuse : balise inconnue ou mal fermée."""

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.pile, self.erreurs = [], []

    def handle_starttag(self, tag, attrs):
        if tag not in BALISES_TELEGRAM:
            self.erreurs.append(f"balise non acceptée par Telegram : <{tag}>")
        self.pile.append(tag)

    def handle_endtag(self, tag):
        if not self.pile or self.pile.pop() != tag:
            self.erreurs.append(f"balise </{tag}> mal fermée")

    def handle_entityref(self, nom):
        if nom not in ("lt", "gt", "amp", "quot"):
            self.erreurs.append(f"entité non acceptée : &{nom};")


def erreurs_telegram(methode: str, corps: dict) -> list[str]:
    e = []
    if methode == "sendMessage":
        t = corps.get("text", "")
        if not corps.get("chat_id"):
            e.append("chat_id manquant")
        if not t.strip() or len(t) > 4096:
            e.append(f"texte vide ou trop long ({len(t)})")
        if corps.get("parse_mode") == "HTML":
            v = _VerifHTML()
            v.feed(t)
            v.close()
            e += v.erreurs + [f"balise <{b}> jamais fermée" for b in v.pile]
            if "&" in t.replace("&lt;", "").replace("&gt;", "").replace("&amp;", "").replace("&quot;", ""):
                e.append("« & » non échappé")
        clavier = (corps.get("reply_markup") or {}).get("inline_keyboard")
        if clavier is not None:
            for ligne in clavier:
                for b in ligne:
                    if not b.get("text"):
                        e.append("bouton sans texte")
                    if not 1 <= len(b.get("callback_data", "").encode()) <= 64:
                        e.append(f"callback_data hors limites : {b.get('callback_data')!r}")
    elif methode == "setWebhook":
        if not corps.get("url", "").startswith("https://"):
            e.append("le webhook doit être en HTTPS")
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,256}", corps.get("secret_token", "")):
            e.append("secret_token : seulement A-Z, a-z, 0-9, _ et -, 256 au plus")
    elif methode == "answerCallbackQuery":
        if not corps.get("callback_query_id"):
            e.append("callback_query_id manquant")
    else:
        e.append(f"méthode inattendue : {methode}")
    return e


def erreurs_meta(corps: dict) -> list[str]:
    e = []
    if corps.get("messaging_product") != "whatsapp" or not corps.get("to"):
        e.append("messaging_product ou destinataire manquant")
    type_ = corps.get("type")
    if type_ == "text":
        if not 1 <= len(corps["text"]["body"]) <= 4096:
            e.append("texte vide ou trop long")
    elif type_ == "interactive":
        inter = corps["interactive"]
        corps_texte = inter["body"]["text"]
        if inter["type"] == "button":
            boutons = inter["action"]["buttons"]
            if len(corps_texte) > 1024:
                e.append("corps d'un message à boutons > 1024")
            if not 1 <= len(boutons) <= 3:
                e.append("1 à 3 boutons")
            titres = [b["reply"]["title"] for b in boutons]
            e += [f"titre de bouton > 20 : {t!r}" for t in titres if not 1 <= len(t) <= 20]
            if len(set(titres)) != len(titres):
                e.append("titres de boutons en double")
        elif inter["type"] == "list":
            action = inter["action"]
            lignes = [l for s in action["sections"] for l in s["rows"]]
            if len(corps_texte) > 4096:
                e.append("corps d'une liste > 4096")
            if not 1 <= len(action["button"]) <= 20:
                e.append("bouton de liste > 20")
            if not 1 <= len(lignes) <= 10:
                e.append("1 à 10 lignes")
            e += [f"titre de ligne > 24 : {l['title']!r}" for l in lignes if not 1 <= len(l["title"]) <= 24]
            e += [f"titre de section > 24" for s in action["sections"] if len(s.get("title", "")) > 24]
        else:
            e.append(f"interactif inattendu : {inter['type']}")
    elif type_ == "template":
        t = corps["template"]
        if not t.get("name") or not t.get("language", {}).get("code"):
            e.append("modèle sans nom ou sans langue")
        for p in t["components"][0]["parameters"]:
            if "\n" in p["text"] or "\t" in p["text"] or "     " in p["text"]:
                e.append("variable de modèle avec retour à la ligne, tabulation ou 5 espaces")
    else:
        e.append(f"type inattendu : {type_}")
    return e


# ---------- Fausses API ----------

class FausseApi:
    """Serveur HTTP local qui joue Telegram ou Meta et garde les appels reçus."""

    def __init__(self, genre: str):
        self.genre = genre
        self.hors_fenetre: set[str] = set()  # numéros qui n'ont pas écrit au bot depuis 24 h
        self.appels: list[tuple[str, dict]] = []
        self.erreurs: list[str] = []
        api = self

        class Gestionnaire(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                corps = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if api.genre == "telegram":
                    methode = self.path.rsplit("/", 1)[-1]
                    erreurs = erreurs_telegram(methode, corps)
                    reponse = {"ok": True, "result": True if methode == "answerCallbackQuery" else {"message_id": 1}}
                else:
                    methode = "messages"
                    erreurs = erreurs_meta(corps)
                    if self.headers.get("Authorization") != "Bearer jeton-meta":
                        erreurs.append("jeton Meta absent")
                    reponse = {"messages": [{"id": "wamid.envoye"}]}
                    if corps.get("to") in api.hors_fenetre and corps.get("type") != "template":
                        api.appels.append(("refus_131047", corps))
                        return self._repondre(400, {"error": {"code": 131047, "message": "Re-engagement message"}})
                api.appels.append((methode, corps))
                if erreurs:
                    api.erreurs += [f"{methode} : {x}" for x in erreurs]
                    return self._repondre(400, {"ok": False, "description": "; ".join(erreurs)})
                self._repondre(200, reponse)

            def _repondre(self, statut, donnees):
                brut = json.dumps(donnees).encode()
                self.send_response(statut)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(brut)))
                self.end_headers()
                self.wfile.write(brut)

        self.serveur = ThreadingHTTPServer(("127.0.0.1", 0), Gestionnaire)
        self.url = f"http://127.0.0.1:{self.serveur.server_address[1]}"
        threading.Thread(target=self.serveur.serve_forever, daemon=True).start()

    def textes(self, destinataire: str) -> list[str]:
        """Ce que voit la personne, dans l'ordre (texte du message ou corps interactif)."""
        vus = []
        for methode, c in self.appels:
            if self.genre == "telegram" and methode == "sendMessage" and str(c["chat_id"]) == destinataire:
                vus.append(c["text"])
            elif self.genre == "meta" and methode == "messages" and c["to"] == destinataire:
                if c["type"] == "text":
                    vus.append(c["text"]["body"])
                elif c["type"] == "interactive":
                    vus.append(c["interactive"]["body"]["text"])
                else:
                    vus.append(f"[modèle {c['template']['name']}]")
        return vus

    def attendre(self, n: int, delai: float = 10) -> None:
        fin = time.monotonic() + delai
        while len(self.appels) < n and time.monotonic() < fin:
            time.sleep(0.02)

    def attendre_que(self, condition, delai: float = 10) -> None:
        fin = time.monotonic() + delai
        while not condition() and time.monotonic() < fin:
            time.sleep(0.02)

    def fermer(self):
        self.serveur.shutdown()


def port_libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class ServeurReel:
    """Le vrai serveur VigiBénin, lancé avec uvicorn dans un fil."""

    def __init__(self, config: Config):
        service = construire(config, verificateur=lambda t: verifier(t, delai=2, analyseur=panne))
        self.port = port_libre()
        self.serveur = uvicorn.Server(uvicorn.Config(creer_app(service), host="127.0.0.1", port=self.port,
                                                     log_level="warning", access_log=False))
        threading.Thread(target=self.serveur.run, daemon=True).start()
        fin = time.monotonic() + 10
        while not self.serveur.started and time.monotonic() < fin:
            time.sleep(0.02)

    def poster(self, chemin: str, brut: bytes, entetes: dict) -> int:
        requete = urllib.request.Request(f"http://127.0.0.1:{self.port}{chemin}", data=brut,
                                         headers={"Content-Type": "application/json", **entetes})
        try:
            with urllib.request.urlopen(requete, timeout=10) as r:
                return r.status
        except urllib.error.HTTPError as e:
            return e.code

    def arreter(self):
        self.serveur.should_exit = True


def config(**autres) -> Config:
    c = Config(sel="sel-de-test-assez-long", cle_chiffrement=Fernet.generate_key().decode(), base=":memory:",
               seuil_alerte=2, **autres)
    c.canaux = [nom for nom, cle in (("whatsapp", c.wa_jeton), ("telegram", c.tg_jeton)) if cle]
    return c


# ---------- Telegram (#23) ----------

class TestTelegramDeBoutEnBout(unittest.TestCase):
    def setUp(self):
        self.api = FausseApi("telegram")
        # Secret au format généré par Render (base64, avec + / =) : refusé tel quel par Telegram.
        self.secret = "c2VjcmV0+Z2VuZXJl/cGFyUmVuZGVy=="
        self.serveur = ServeurReel(config(tg_jeton="123:jeton", tg_secret=self.secret, tg_api_url=self.api.url,
                                          url_publique="https://vigibenin.example"))
        # Au démarrage, le serveur déclare lui-même son webhook à Telegram.
        self.api.attendre_que(lambda: any(m == "setWebhook" for m, _ in self.api.appels))
        self.declaration = next(c for m, c in self.api.appels if m == "setWebhook")
        self.api.appels.clear()
        self.id_maj = 0

    def tearDown(self):
        self.serveur.arreter()
        self.api.fermer()

    def maj(self, contenu: dict, secret: str | None = None, id_maj: int | None = None) -> int:
        secret = secret or self.declaration["secret_token"]
        if id_maj is None:
            self.id_maj += 1
            id_maj = self.id_maj
        brut = json.dumps({"update_id": id_maj, **contenu}).encode()
        return self.serveur.poster("/webhook/telegram", brut, {"X-Telegram-Bot-Api-Secret-Token": secret})

    def ecrire(self, chat: int, texte_: str, attendus: int) -> None:
        n = len(self.api.appels)
        self.assertEqual(self.maj({"message": {"message_id": 1, "chat": {"id": chat, "type": "private"},
                                               "text": texte_}}), 200)
        self.api.attendre(n + attendus)

    def appuyer(self, chat: int, donnees: str, attendus: int) -> None:
        n = len(self.api.appels)
        self.assertEqual(self.maj({"callback_query": {"id": f"cb{self.id_maj}", "data": donnees, "message": {
            "message_id": 1, "chat": {"id": chat, "type": "private"}}}}), 200)
        self.api.attendre(n + attendus)

    def dernier_clavier(self, chat: int) -> list[str]:
        for methode, c in reversed(self.api.appels):
            if methode == "sendMessage" and c["chat_id"] == str(chat) and "reply_markup" in c:
                return [b["callback_data"] for ligne in c["reply_markup"]["inline_keyboard"] for b in ligne]
        return []

    def test_scenario_de_demo(self):
        abonne, victime1, victime2 = 1001, 1002, 1003

        # 1. Une personne s'abonne aux alertes de Cotonou.
        self.ecrire(abonne, "/start", 2)
        self.assertEqual(self.api.textes("1001")[0].split("\n")[0], "👋 Bonjour, je suis <b>VigiBénin</b>.")
        self.ecrire(abonne, "alertes", 1)
        self.assertEqual(len(self.dernier_clavier(abonne)), 10)
        self.appuyer(abonne, "commune:cotonou", 2)  # answerCallbackQuery + confirmation
        self.assertIn("Cotonou", self.api.textes("1001")[-1])

        # 2. Deux personnes vérifient la même arnaque et la signalent à Cotonou.
        for victime in (victime1, victime2):
            self.ecrire(victime, ARNAQUE, 4)  # accueil, suite, « J'analyse… », verdict
            verdict = self.api.textes(str(victime))[-1]
            self.assertTrue(verdict.startswith("🔴 <b>Arnaque"), verdict)
            self.assertIn("fausse « erreur de transfert »", verdict)
            self.assertIn("Analyse simplifiée", verdict)
            self.assertEqual(self.dernier_clavier(victime), ["signaler", "ecouter_fongbe", "abonner"])
            self.appuyer(victime, "signaler", 2)
            self.appuyer(victime, "commune:cotonou", 2)
            self.assertIn("Merci", self.api.textes(str(victime))[-1])

        # 3. Le seuil (2) est atteint : l'abonné reçoit l'alerte, une seule fois.
        self.api.attendre_que(lambda: any("Alerte" in t for t in self.api.textes("1001")))
        alertes = [t for t in self.api.textes("1001") if "Alerte" in t]
        self.assertEqual(len(alertes), 1, self.api.textes("1001"))
        self.assertIn("Cotonou", alertes[0])
        self.assertIn("fausse « erreur de transfert »", alertes[0])

        # 4. STOP efface l'abonnement.
        self.ecrire(abonne, "STOP", 1)
        self.assertEqual(self.api.textes("1001")[-1], "🔕 C'est fait, tu ne recevras plus d'alertes. J'ai effacé ton abonnement.")

        # 5. Une photo sans légende : le bot dit qu'il ne lit que le texte.
        n = len(self.api.appels)
        self.maj({"message": {"message_id": 2, "chat": {"id": victime1, "type": "private"}, "photo": [{}]}})
        self.api.attendre(n + 1)
        self.assertEqual(self.api.textes("1002")[-1].split("\n")[0], "Je ne sais lire que le texte pour l'instant. "
                         "Copie-colle le texte du message ici, ou écris ce qu'on t'a dit.")

        self.assertEqual(self.api.erreurs, [])

    def test_webhook_declare_au_demarrage(self):
        self.assertEqual(self.declaration["url"], "https://vigibenin.example/webhook/telegram")
        self.assertEqual(self.declaration["allowed_updates"], ["message", "callback_query"])
        self.assertEqual(self.api.erreurs, [])
        # Le secret brut ne suffit pas : seul le jeton déclaré à Telegram ouvre le webhook.
        message = {"message": {"message_id": 1, "chat": {"id": 7, "type": "private"}, "text": "/start"}}
        self.assertEqual(self.maj(message, secret=self.secret), 401)

    def test_securite_et_doublons(self):
        message = {"message": {"message_id": 1, "chat": {"id": 7, "type": "private"}, "text": "/start"}}
        self.assertEqual(self.maj(message, secret="faux"), 401)
        self.assertEqual(self.maj(message, id_maj=50), 200)
        self.assertEqual(self.maj(message, id_maj=50), 200)  # Telegram renvoie parfois la même mise à jour
        self.api.attendre(3, delai=1)
        self.assertEqual(len(self.api.appels), 2)  # accueil + suite, une seule fois
        # Un message dans un groupe est ignoré : le bot ne lit que les conversations privées.
        self.maj({"message": {"message_id": 1, "chat": {"id": -5, "type": "group"}, "text": "Vous avez gagné"}})
        self.api.attendre(3, delai=0.5)
        self.assertEqual(len(self.api.appels), 2)


# ---------- WhatsApp (#6) ----------

class TestWhatsAppDeBoutEnBout(unittest.TestCase):
    def setUp(self):
        self.api = FausseApi("meta")
        self.serveur = ServeurReel(config(
            wa_jeton="jeton-meta", wa_id_numero="555", wa_secret_app="secret-app", wa_jeton_verification="verif",
            wa_modele_alerte="alerte_vigibenin", wa_api_url=self.api.url))
        self.n = 0

    def tearDown(self):
        self.serveur.arreter()
        self.api.fermer()

    def recevoir(self, numero: str, message: dict, attendus: int, signature: str | None = None) -> int:
        self.n += 1
        brut = json.dumps({"object": "whatsapp_business_account", "entry": [{"changes": [{"value": {
            "messages": [{"from": numero, "id": f"wamid.{self.n}", **message}]}}]}]}).encode()
        signature = signature or "sha256=" + hmac.new(b"secret-app", brut, hashlib.sha256).hexdigest()
        appels = len(self.api.appels)
        statut = self.serveur.poster("/webhook/whatsapp", brut, {"X-Hub-Signature-256": signature})
        self.api.attendre(appels + attendus)
        return statut

    def texte(self, numero, t, attendus):
        return self.recevoir(numero, {"type": "text", "text": {"body": t}}, attendus)

    def choix(self, numero, id_, attendus, liste=False):
        cle = "list_reply" if liste else "button_reply"
        return self.recevoir(numero, {"type": "interactive", "interactive": {"type": cle, cle: {"id": id_, "title": "x"}}},
                             attendus)

    def test_scenario_de_demo(self):
        abonne = "000000001"
        self.assertEqual(self.recevoir(abonne, {"type": "text", "text": {"body": "Bonjour"}}, 0, "sha256=faux"), 401)
        self.texte(abonne, "Bonjour", 2)
        self.texte(abonne, "alertes", 1)
        self.choix(abonne, "commune:porto-novo", 1, liste=True)
        # L'abonné ne réécrit pas pendant plus de 24 h : Meta refusera le texte libre.
        self.api.hors_fenetre.add(abonne)

        for victime in ("000000002", "000000003"):
            self.texte(victime, ARNAQUE, 4)
            self.assertTrue(self.api.textes(victime)[-1].startswith("🔴 *Arnaque"))
            self.choix(victime, "signaler", 1)
            self.choix(victime, "commune:porto-novo", 1, liste=True)
            self.assertIn("Porto-Novo", self.api.textes(victime)[-1])

        # Hors de la fenêtre de 24 h : refus 131047, puis le modèle approuvé.
        self.api.attendre_que(lambda: any(c.get("type") == "template" for _, c in self.api.appels))
        refus = [c for m, c in self.api.appels if m == "refus_131047" and "Alerte" in json.dumps(c, ensure_ascii=False)]
        self.assertEqual(len(refus), 1)
        modeles = [c["template"] for m, c in self.api.appels if m == "messages" and c["type"] == "template"]
        self.assertEqual(len(modeles), 1)
        self.assertEqual([p["text"] for p in modeles[0]["components"][0]["parameters"]][:2],
                         ["Porto-Novo", "fausse « erreur de transfert »"])

        self.api.hors_fenetre.discard(abonne)  # en écrivant, il rouvre la fenêtre
        self.texte(abonne, "stop", 1)
        self.assertEqual(self.api.textes(abonne)[-1], texte("abonnement.stop"))
        self.assertEqual(self.api.erreurs, [])


if __name__ == "__main__":
    unittest.main()
