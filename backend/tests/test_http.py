"""Routes HTTP et adaptateurs de canal, sans réseau :  python3 -m unittest discover -s backend -t ."""

import hashlib
import hmac
import json
import unittest
from unittest import mock

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from backend.app import construire, creer_app
from backend.canaux.telegram import en_html
from backend.canaux.whatsapp import HORS_FENETRE_24H, ErreurWhatsApp, WhatsApp
from backend.config import Config
from backend.conversation import Bouton, Reponse

VERDICT = {"categorie": "faux_gain", "confiance": "haute", "indices": ["annonce un gain"],
           "question_a_poser": "Quel jeu ?", "action": "Ne paie rien.", "repli": False, "mode_degrade": False}


def config(**autres):
    c = Config(sel="sel-de-test-assez-long", cle_chiffrement=Fernet.generate_key().decode(), base=":memory:",
               wa_jeton="jeton", wa_id_numero="123", wa_secret_app="secret", wa_jeton_verification="verif",
               tg_jeton="tg", tg_secret="tgsecret", **autres)
    c.canaux = ["whatsapp", "telegram"]
    return c


def webhook_whatsapp(texte="Vous avez gagné", id_="wamid.1"):
    return {"object": "whatsapp_business_account", "entry": [{"changes": [{"value": {
        "messages": [{"from": "22997000001", "id": id_, "type": "text", "text": {"body": texte}}],
        "statuses": []}}]}]}


class TestApi(unittest.TestCase):
    def setUp(self):
        self.service = construire(config(limite_par_minute=3), verificateur=lambda t: dict(VERDICT))
        self.client = TestClient(creer_app(self.service))

    def test_analyser(self):
        r = self.client.post("/api/analyser", json={"texte": "Vous avez gagné"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["categorie"], "faux_gain")
        self.assertEqual(r.headers["cache-control"], "no-store")

    def test_analyser_erreurs_et_limite(self):
        self.assertEqual(self.client.post("/api/analyser", json={"texte": "  "}).status_code, 400)
        self.assertEqual(self.client.post("/api/analyser", json={"texte": "x" * 20_000}).status_code, 413)
        # Limite de 3 par minute : la 3e passe, la 4e est refusée.
        self.assertEqual(self.client.post("/api/analyser", json={"texte": "ok"}).status_code, 200)
        r = self.client.post("/api/analyser", json={"texte": "ok"})
        self.assertEqual(r.status_code, 429)
        self.assertEqual(r.headers["retry-after"], "60")

    def test_limite_non_contournable_derriere_un_proxy(self):
        service = construire(config(limite_par_minute=1, derriere_proxy=True), verificateur=lambda t: dict(VERDICT))
        client = TestClient(creer_app(service))
        # Même IP réelle (ajoutée en dernier par le proxy), fausse IP différente à chaque fois devant.
        codes = [client.post("/api/analyser", json={"texte": "ok"},
                             headers={"X-Forwarded-For": f"10.0.0.{i}, 203.0.113.7"}).status_code
                 for i in range(2)]
        self.assertEqual(codes, [200, 429])

    def test_ip_lue_dans_l_entete_de_l_hebergeur(self):
        c = config(limite_par_minute=1, derriere_proxy=True)
        c.entetes_ip = ["cf-connecting-ip", "true-client-ip"]
        client = TestClient(creer_app(construire(c, verificateur=lambda t: dict(VERDICT))))
        # Le dernier élément de X-Forwarded-For est le proxy, commun à tous : il ne compte plus.
        proxy = {"X-Forwarded-For": "10.0.0.1, 198.51.100.9"}
        envoi = lambda ip, entete="CF-Connecting-IP": client.post(
            "/api/analyser", json={"texte": "ok"}, headers={**proxy, entete: ip}).status_code
        self.assertEqual([envoi("203.0.113.1"), envoi("203.0.113.1")], [200, 429])
        self.assertEqual(envoi("203.0.113.2"), 200)  # un autre visiteur n'est pas bloqué
        self.assertEqual(envoi("203.0.113.3", "True-Client-IP"), 200)  # en-tête de repli

    def test_signaler_depuis_la_page(self):
        r = self.client.post("/api/signaler", json={"categorie": "faux_gain", "commune": "cotonou"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["deja_signale"], False)
        self.assertEqual(r.json()["commune_nom"], "Cotonou")
        # Même visiteur, même arnaque, même commune : compté une seule fois.
        r = self.client.post("/api/signaler", json={"categorie": "faux_gain", "commune": "cotonou"})
        self.assertEqual(r.json()["deja_signale"], True)
        self.assertEqual(self.client.get("/api/signalements").json()["communes"],
                         [{"id": "cotonou", "signalements": {"faux_gain": 1}}])
        # Rien d'autre n'est gardé : ni IP, ni texte.
        lignes = self.service.donnees._db.execute("SELECT * FROM signalements").fetchall()
        self.assertEqual([l[1:3] for l in lignes], [("faux_gain", "cotonou")])

    def test_signaler_refuse_les_valeurs_inconnues(self):
        envoi = lambda **c: self.client.post("/api/signaler", json=c).status_code
        self.assertEqual(envoi(categorie="aucune", commune="cotonou"), 400)
        self.assertEqual(envoi(categorie="<script>", commune="cotonou"), 400)
        self.assertEqual(envoi(categorie="faux_gain", commune="paris"), 400)
        self.assertEqual(envoi(categorie="faux_gain"), 400)

    def test_signaler_refuse_les_types_inattendus(self):
        # Une liste ou un objet JSON à la place d'un texte : 400, pas d'erreur 500.
        envoi = lambda **c: self.client.post("/api/signaler", json=c).status_code
        self.assertEqual(envoi(categorie=["faux_gain"], commune="cotonou"), 400)
        self.assertEqual(envoi(categorie="faux_gain", commune={"id": "cotonou"}), 400)
        self.assertEqual(envoi(categorie=None, commune=["cotonou"]), 400)

    def test_signaler_limite(self):
        codes = [self.client.post("/api/signaler", json={"categorie": "faux_gain", "commune": c}).status_code
                 for c in ["cotonou", "ouidah", "abomey", "allada", "kandi", "djougou"]]
        self.assertEqual(codes, [200] * 5 + [429])

    def test_alertes_d_une_commune(self):
        d = self.service.donnees
        d.signaler("telegram", "1", "faux_agent_momo", "ouidah")
        r = self.client.get("/api/alertes", params={"commune": "ouidah"}).json()
        self.assertEqual(r["alertes"], [])  # un seul signalement : sous le seuil (2)
        self.assertEqual(r["semaine"], {"faux_agent_momo": 1})
        d.signaler("telegram", "2", "faux_agent_momo", "ouidah")
        r = self.client.get("/api/alertes", params={"commune": "ouidah"}).json()
        self.assertEqual([a["categorie"] for a in r["alertes"]], ["faux_agent_momo"])
        self.assertTrue(r["alertes"][0]["question_a_poser"])
        self.assertEqual(self.client.get("/api/alertes", params={"commune": "paris"}).status_code, 404)

    def test_page_toujours_revalidee(self):
        self.assertEqual(self.client.get("/").headers["cache-control"], "no-cache")
        self.assertNotIn("cache-control", self.client.get("/style.css").headers)

    def test_sante(self):
        r = self.client.get("/api/sante").json()
        self.assertTrue(r["ok"])
        self.assertIn("ia", r)

    def test_signalements_et_page(self):
        self.service.donnees.signaler("whatsapp", "1", "faux_gain", "cotonou")
        r = self.client.get("/api/signalements")
        self.assertEqual(r.json()["communes"], [{"id": "cotonou", "signalements": {"faux_gain": 1}}])
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/contenu/reponses.json").status_code, 200)

    def test_verification_du_webhook_whatsapp(self):
        params = {"hub.mode": "subscribe", "hub.verify_token": "verif", "hub.challenge": "42"}
        self.assertEqual(self.client.get("/webhook/whatsapp", params=params).text, "42")
        params["hub.verify_token"] = "faux"
        self.assertEqual(self.client.get("/webhook/whatsapp", params=params).status_code, 403)

    def test_signature_whatsapp_obligatoire(self):
        corps = json.dumps(webhook_whatsapp()).encode()
        r = self.client.post("/webhook/whatsapp", content=corps, headers={"X-Hub-Signature-256": "sha256=00"})
        self.assertEqual(r.status_code, 401)

    def test_message_whatsapp_traite_une_seule_fois(self):
        corps = json.dumps(webhook_whatsapp()).encode()
        signature = "sha256=" + hmac.new(b"secret", corps, hashlib.sha256).hexdigest()
        with mock.patch.object(WhatsApp, "_poster", return_value={}) as poster:
            for _ in range(2):  # Meta renvoie parfois le même message
                r = self.client.post("/webhook/whatsapp", content=corps, headers={"X-Hub-Signature-256": signature})
                self.assertEqual(r.status_code, 200)
        types = [appel.args[0]["type"] for appel in poster.call_args_list]
        # accueil, suite de l'accueil, « J'analyse… », verdict à boutons
        self.assertEqual(types, ["text", "text", "text", "interactive"])
        self.assertEqual(poster.call_args_list[-1].args[0]["to"], "22997000001")

    def test_secret_telegram_obligatoire(self):
        self.assertEqual(self.client.post("/webhook/telegram", json={}).status_code, 401)


class TestWhatsApp(unittest.TestCase):
    def setUp(self):
        self.wa = WhatsApp(config(wa_modele_alerte="alerte_vigibenin"))

    def test_lire(self):
        donnees = {"entry": [{"changes": [{"value": {"messages": [
            {"from": "1", "id": "a", "type": "interactive",
             "interactive": {"type": "list_reply", "list_reply": {"id": "commune:cotonou", "title": "Cotonou"}}},
            {"from": "1", "id": "b", "type": "audio", "audio": {}},
        ]}}]}]}
        (_, liste), (_, vocal) = WhatsApp.lire(donnees)
        self.assertEqual(liste.choix, "commune:cotonou")
        self.assertTrue(vocal.non_gere)
        self.assertEqual(WhatsApp.lire({"entry": [{"changes": [{"value": {"statuses": [{}]}}]}]}), [])

    def test_texte_long_et_boutons_separes(self):
        with mock.patch.object(WhatsApp, "_poster", return_value={}) as poster:
            self.wa.envoyer("1", Reponse("x" * 1500, boutons=[Bouton("signaler", "Signaler l'arnaque")]))
        premier, second = (a.args[0] for a in poster.call_args_list)
        self.assertEqual(premier["type"], "text")
        self.assertLessEqual(len(second["interactive"]["body"]["text"]), 1024)

    def test_alerte_hors_fenetre_utilise_le_modele(self):
        refus = ErreurWhatsApp(400, HORS_FENETRE_24H, "hors fenêtre")
        with mock.patch.object(WhatsApp, "_poster", side_effect=[refus, {}]) as poster:
            self.wa.envoyer_alerte("1", "seme-kpodji", "faux_gain")
        modele = poster.call_args_list[1].args[0]["template"]
        self.assertEqual(modele["name"], "alerte_vigibenin")
        valeurs = [p["text"] for p in modele["components"][0]["parameters"]]
        self.assertEqual(valeurs[0], "Sèmè-Podji")
        self.assertEqual(len(valeurs), 3)


class TestTelegram(unittest.TestCase):
    def test_mise_en_forme(self):
        self.assertEqual(en_html("*Arnaque* <b> _peut-être_ mon_fichier"),
                         "<b>Arnaque</b> &lt;b&gt; <i>peut-être</i> mon_fichier")


if __name__ == "__main__":
    unittest.main()
