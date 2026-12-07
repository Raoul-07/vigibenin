"""Scénario du bot de bout en bout, sans réseau :  python3 -m unittest discover -s backend -t ."""

import time
import unittest

from cryptography.fernet import Fernet

from backend.config import Config
from backend.conversation import Conversation, Evenement
from backend.donnees import Donnees
from backend.textes import texte

VERDICT = {"categorie": "faux_gain", "confiance": "haute", "indices": ["annonce un gain"],
           "question_a_poser": "À quel jeu ai-je participé ?", "action": "Ne paie rien.",
           "repli": False, "mode_degrade": False}


class FauxCanal:
    def __init__(self):
        self.alertes = []

    def envoyer(self, utilisateur, reponse):
        pass

    def envoyer_alerte(self, utilisateur, commune, categorie):
        self.alertes.append((utilisateur, commune, categorie))


class TestConversation(unittest.TestCase):
    def setUp(self):
        self.donnees = Donnees(":memory:", "sel-de-test-assez-long", Fernet.generate_key().decode())
        self.conv = Conversation(Config(seuil_alerte=2), self.donnees, verificateur=lambda t: dict(VERDICT))
        self.canal = FauxCanal()
        self.conv.canaux = {"whatsapp": self.canal}

    def dire(self, utilisateur, texte_=None, choix=None, **autres):
        recu = []
        self.conv.traiter(Evenement("whatsapp", utilisateur, texte=texte_, choix=choix, **autres), recu.append)
        return recu

    def test_premier_message_dit_ce_que_le_bot_garde(self):
        r = self.dire("1", "Bonjour")
        self.assertEqual([x.texte for x in r], [texte("messages.accueil"), texte("messages.accueil_suite")])
        # Un message transféré d'emblée reçoit l'accueil, puis le verdict.
        r = self.dire("2", "Vous avez gagné 500 000 F")
        self.assertEqual(r[0].texte, texte("messages.accueil"))
        self.assertEqual(r[2].texte, texte("messages.analyse_en_cours"))
        self.assertTrue(r[3].texte.startswith("🔴"))
        self.assertEqual([b.id for b in r[3].boutons], ["signaler", "ecouter_fongbe", "abonner"])

    def test_signalement_puis_alerte_aux_abonnes(self):
        self.dire("abonne", "Bonjour")
        self.dire("abonne", choix="abonner")
        r = self.dire("abonne", "Calavi")  # saisie libre au lieu de la liste
        self.assertIn("Abomey-Calavi", r[0].texte)

        for victime in ("v1", "v2"):
            self.dire(victime, "Vous avez gagné 500 000 F")
            r = self.dire(victime, choix="signaler")
            self.assertEqual(len(r[0].liste), 10)
            r = self.dire(victime, choix="commune:abomey-calavi")
            self.assertIn("Abomey-Calavi", r[0].texte)
            self.assertEqual(self.dire(victime, choix="signaler")[0].texte, texte("signalement.deja_signale"))

        for _ in range(50):  # l'alerte part dans un fil à part
            if self.canal.alertes:
                break
            time.sleep(0.02)
        self.assertEqual(self.canal.alertes, [("abonne", "abomey-calavi", "faux_gain")])

        r = self.dire("abonne", "STOP")
        self.assertEqual(r[0].texte, texte("abonnement.stop"))
        self.assertEqual(self.donnees.abonnes("abomey-calavi"), [])

    def test_rien_a_signaler_avant_un_verdict(self):
        self.dire("1", "Bonjour")
        self.assertEqual(self.dire("1", choix="signaler")[0].texte, texte("signalement.rien_a_signaler"))

    def test_commune_inconnue_puis_nouveau_message(self):
        self.dire("1", "Bonjour")
        self.dire("1", choix="abonner")
        self.assertEqual(self.dire("1", "Paris")[0].texte, texte("signalement.commune_inconnue"))
        r = self.dire("1", "Vous avez gagné un lot, envoyez 5 000 F de frais pour le recevoir")
        self.assertTrue(r[-1].texte.startswith("🔴"))

    def test_vocal_non_gere(self):
        self.dire("1", "Bonjour")
        self.assertEqual(self.dire("1", non_gere=True)[0].texte, texte("messages.type_non_gere"))

    def test_sans_base_pas_de_boutons_de_signalement(self):
        conv = Conversation(Config(), None, verificateur=lambda t: dict(VERDICT))
        recu = []
        conv.traiter(Evenement("whatsapp", "1", texte="Vous avez gagné"), recu.append)
        self.assertEqual([b.id for b in recu[-1].boutons], ["ecouter_fongbe"])

    def test_limite_de_debit(self):
        conv = Conversation(Config(limite_par_minute=2), None, verificateur=lambda t: dict(VERDICT))
        recu = []
        for _ in range(3):
            conv.traiter(Evenement("whatsapp", "1", texte="Vous avez gagné"), recu.append)
        self.assertEqual(recu[-1].texte, texte("messages.trop_vite"))


if __name__ == "__main__":
    unittest.main()
