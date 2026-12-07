"""Tests du cœur, sans réseau ni clé :  python3 -m unittest discover -s backend -t ."""

import sqlite3
import tempfile
import time
import unittest
from datetime import timedelta
from pathlib import Path

from cryptography.fernet import Fernet

import ia
from backend import communes
from backend.config import charger_env
from backend.degrade import analyser_sans_ia
from backend.donnees import Donnees, maintenant
from backend.textes import TEXTES, formater_verdict, niveau
from backend.verifier import TexteVide, verifier

ARNAQUE = {"categorie": "faux_agent_momo", "confiance": "haute", "indices": ["demande ton code secret"],
           "question_a_poser": "Ton matricule ?", "action": "Raccroche.", "repli": False, "mode_degrade": False}


def nouvelles_donnees(chemin=":memory:"):
    return Donnees(chemin, "sel-de-test-assez-long", Fernet.generate_key().decode())


class TestTextes(unittest.TestCase):
    def test_rouge(self):
        t = formater_verdict(ARNAQUE)
        self.assertTrue(t.startswith("🔴 *Arnaque très probable : faux agent Mobile Money.*"))
        self.assertIn("*Pourquoi :* demande ton code secret", t)
        self.assertIn("« Ton matricule ? »", t)
        self.assertTrue(t.endswith(TEXTES["verdict"]["limite"]))

    def test_vert_sans_question_avec_action_par_defaut(self):
        v = {"categorie": "aucune", "confiance": "haute", "indices": [], "question_a_poser": "", "action": ""}
        t = formater_verdict(v)
        self.assertEqual(niveau(v), "vert")
        self.assertNotIn("Demande-lui", t)
        self.assertIn(TEXTES["verdict"]["vert_action"], t)

    def test_incertain_et_mode_degrade_annonce(self):
        v = {"categorie": "aucune", "confiance": "faible", "indices": [], "mode_degrade": True}
        t = formater_verdict(v)
        self.assertTrue(t.startswith("🟠 *Je ne suis pas sûr.*"))
        self.assertIn(TEXTES["messages"]["mode_degrade"], t)


class TestModeDegrade(unittest.TestCase):
    def test_reconnait_un_faux_agent(self):
        r = analyser_sans_ia("MTN : votre compte est bloqué. Envoyez votre code secret pour le débloquer.")
        self.assertEqual(r["categorie"], "faux_agent_momo")
        self.assertEqual(r["confiance"], "moyenne")
        self.assertTrue(r["mode_degrade"])
        self.assertTrue(r["question_a_poser"])

    def test_jamais_vert(self):
        for message in ("On se voit demain à 18 h au marché ?", "Bonne fête maman"):
            r = analyser_sans_ia(message)
            self.assertNotEqual(niveau(r), "vert", message)

    def test_lien_douteux_compte(self):
        r = analyser_sans_ia("Félicitations, vous avez gagné ! Réclamez sur mtn-promo.example/gain")
        self.assertEqual(r["categorie"], "faux_gain")
        self.assertGreaterEqual(len(r["indices"]), 2)


class TestVerifier(unittest.TestCase):
    def test_ia_qui_repond(self):
        r = verifier("bonjour", analyseur=lambda t: dict(ARNAQUE))
        self.assertFalse(r["mode_degrade"])
        self.assertEqual(r["categorie"], "faux_agent_momo")

    def test_ia_indisponible(self):
        def panne(t):
            raise ia.FournisseurIndisponible("réseau")
        self.assertTrue(verifier("Envoie ton code PIN", analyseur=panne)["mode_degrade"])

    def test_ia_trop_lente(self):
        debut = time.monotonic()
        r = verifier("Envoie ton code PIN", delai=0.2, analyseur=lambda t: time.sleep(2) or ARNAQUE)
        self.assertTrue(r["mode_degrade"])
        self.assertLess(time.monotonic() - debut, 1)

    def test_erreur_inattendue(self):
        self.assertTrue(verifier("x", analyseur=lambda t: 1 / 0)["mode_degrade"])

    def test_texte_vide(self):
        with self.assertRaises(TexteVide):
            verifier("   ")


class TestDonnees(unittest.TestCase):
    def test_signalement_sans_doublon(self):
        d = nouvelles_donnees()
        self.assertTrue(d.signaler("whatsapp", "22997000001", "faux_gain", "cotonou"))
        self.assertFalse(d.signaler("whatsapp", "22997000001", "faux_gain", "cotonou"))
        self.assertTrue(d.signaler("whatsapp", "22997000002", "faux_gain", "cotonou"))
        self.assertEqual(d.compter("cotonou", "faux_gain", 24), 2)
        # Après 24 h, la même personne peut signaler à nouveau.
        self.assertTrue(d.signaler("whatsapp", "22997000001", "faux_gain", "cotonou",
                                   quand=maintenant() + timedelta(hours=25)))

    def test_resume_au_format_de_la_page(self):
        d = nouvelles_donnees()
        d.signaler("whatsapp", "1", "faux_gain", "cotonou")
        d.signaler("whatsapp", "2", "fausse_offre", "cotonou")
        d.signaler("whatsapp", "3", "faux_gain", "parakou")
        r = d.resume(7)
        self.assertEqual(r["periode_jours"], 7)
        self.assertEqual(r["communes"][0], {"id": "cotonou", "signalements": {"faux_gain": 1, "fausse_offre": 1}})

    def test_rien_en_clair_dans_la_base(self):
        with tempfile.TemporaryDirectory() as dossier:
            chemin = Path(dossier) / "test.db"
            d = nouvelles_donnees(chemin)
            d.signaler("whatsapp", "22997123456", "faux_gain", "cotonou")
            d.abonner("whatsapp", "22997123456", "cotonou")
            self.assertEqual(d.abonnes("cotonou"), [("whatsapp", "22997123456")])
            brut = "".join(str(l) for l in sqlite3.connect(chemin).iterdump())
            self.assertNotIn("22997123456", brut)
            self.assertNotIn("97123456", brut)

    def test_cle_generee_par_l_hebergeur(self):
        d = Donnees(":memory:", "sel-de-test-assez-long", "U2VjcmV0R2VuZXJlUGFyUmVuZGVyUXVpTmVzdFBhc0Zlcm5ldA+/=")
        d.abonner("telegram", "42", "cotonou")
        self.assertEqual(d.abonnes("cotonou"), [("telegram", "42")])
        with self.assertRaises(ValueError):
            Donnees(":memory:", "sel-de-test-assez-long", "trop-court")

    def test_stop_efface(self):
        d = nouvelles_donnees()
        d.abonner("whatsapp", "1", "cotonou")
        d.abonner("whatsapp", "1", "ouidah")  # se réabonner change la commune
        self.assertEqual(d.abonnes("cotonou"), [])
        self.assertTrue(d.desabonner("whatsapp", "1"))
        self.assertFalse(d.desabonner("whatsapp", "1"))
        self.assertEqual(d.abonnes("ouidah"), [])

    def test_alerte_au_seuil_une_seule_fois(self):
        d = nouvelles_donnees()
        d.signaler("whatsapp", "1", "faux_gain", "cotonou")
        self.assertFalse(d.alerte_a_envoyer("cotonou", "faux_gain", 2, 24))
        d.signaler("telegram", "2", "faux_gain", "cotonou")
        self.assertTrue(d.alerte_a_envoyer("cotonou", "faux_gain", 2, 24))
        d.signaler("whatsapp", "3", "faux_gain", "cotonou")
        self.assertFalse(d.alerte_a_envoyer("cotonou", "faux_gain", 2, 24))


class TestConfig(unittest.TestCase):
    def test_derniere_ligne_du_fichier_l_emporte(self):
        import os
        with tempfile.TemporaryDirectory() as dossier:
            env = Path(dossier) / ".env"
            env.write_text("VIGI_TEST_A=\nVIGI_TEST_A='rempli'\nVIGI_TEST_B=fichier\n")
            os.environ["VIGI_TEST_B"] = "environnement"
            try:
                charger_env(env)
                self.assertEqual(os.environ["VIGI_TEST_A"], "rempli")
                self.assertEqual(os.environ["VIGI_TEST_B"], "environnement")
            finally:
                os.environ.pop("VIGI_TEST_A", None)
                os.environ.pop("VIGI_TEST_B", None)


class TestCommunes(unittest.TestCase):
    def test_noms_et_alias(self):
        self.assertEqual(len(communes.COMMUNES), 77)
        self.assertEqual(communes.trouver("Calavi"), "abomey-calavi")
        self.assertEqual(communes.trouver("seme podji"), "seme-kpodji")
        self.assertEqual(communes.trouver("Porto Novo"), "porto-novo")
        self.assertEqual(communes.trouver("Natitingu"), "natitingou")
        self.assertIsNone(communes.trouver("Paris"))
        self.assertTrue(all(c in communes.COMMUNES for c in communes.PRINCIPALES))


if __name__ == "__main__":
    unittest.main()
