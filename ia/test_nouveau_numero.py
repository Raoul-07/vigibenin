"""python3 -m unittest ia.test_nouveau_numero  (sans réseau)"""

import json
import unittest
from pathlib import Path

from ia.classifieur import completer, verifications
from ia.nouveau_numero import detecter_nouveau_numero

MESSAGES = [json.loads(l) for l in (Path(__file__).parent.parent / "data/messages_test.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]


class TestNouveauNumero(unittest.TestCase):
    def test_accroches_reperees(self):
        for t in ("Slt c moi, nouveau num. Tu es dispo ?", "Maman c'est moi, j'ai changé de numéro",
                  "Mon téléphone est tombé, voici mon autre numéro", "C moi ton fils, nouvo num"):
            self.assertTrue(detecter_nouveau_numero(t), t)

    def test_messages_ordinaires_ignores(self):
        for t in ("On se voit samedi à 16 h", "Tu peux noter le numéro du plombier ?",
                  "Le numéro de la salle a changé ?", "Bonne soirée, à demain"):
            self.assertFalse(detecter_nouveau_numero(t), t)

    def test_aucun_message_legitime_du_jeu_de_test(self):
        for m in MESSAGES:
            if m["categorie_attendue"] == "aucune":
                self.assertFalse(detecter_nouveau_numero(m["texte"]), m["id"])

    def test_jamais_vert_meme_si_le_modele_est_rassurant(self):
        texte = "Slt c moi, nouveau num. Tu es dispo ?"
        v = completer({"categorie": "aucune", "confiance": "haute", "indices": []}, signaux=verifications(texte))
        self.assertEqual(v["confiance"], "faible")  # 🟠 « Je ne suis pas sûr », pas 🟢
        self.assertTrue(any("ancien numéro" in i for i in v["indices"]))


if __name__ == "__main__":
    unittest.main()
