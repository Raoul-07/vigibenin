"""Tests de l'analyse des liens, sans réseau : python3 -m unittest ia.test_liens

Règle 6 : seulement des domaines fictifs (.example) et des IP réservées à la
documentation (192.0.2.0/24, 2001:db8::/32). Les listes de raccourcisseurs et
d'extensions sont remplacées le temps d'un test pour ne pas écrire de vrai domaine.
"""

import unittest
from unittest import mock

from ia import liens
from ia.liens import analyser_liens, extraire_liens, signaux_lien


def ids(lien):
    return [s.id for s in signaux_lien(lien)]


class TestExtraction(unittest.TestCase):
    def test_avec_et_sans_http(self):
        texte = "Va sur https://a.example/x, puis www.b.example ou c-d.example/e. Merci"
        self.assertEqual(extraire_liens(texte), ["https://a.example/x", "www.b.example", "c-d.example/e"])

    def test_mise_en_forme_whatsapp_et_ponctuation(self):
        self.assertEqual(extraire_liens("Clique *www.a.example* !"), ["www.a.example"])
        self.assertEqual(extraire_liens("(voir https://a.example/p)."), ["https://a.example/p"])

    def test_pas_les_e_mails(self):
        self.assertEqual(extraire_liens("Écris à bourse.horizon@mail-gratuit.example"), [])

    def test_pas_les_faux_amis(self):
        texte = "M.Dupont a payé 1.000.000.000 F, version 2.5, ok.Merci"
        self.assertEqual(extraire_liens(texte), [])

    def test_ip_sans_http_seulement_avec_chemin(self):
        self.assertEqual(extraire_liens("va sur 192.0.2.10/login"), ["192.0.2.10/login"])

    def test_doublons_et_limite(self):
        texte = " ".join(f"https://n{i}.example" for i in range(15)) + " https://n0.example"
        self.assertEqual(len(extraire_liens(texte)), liens.NB_MAX_LIENS)


class TestSignaux(unittest.TestCase):
    def test_imitation_d_une_marque(self):
        self.assertEqual(ids("celtiis-maj.example"), ["imitation"])
        self.assertEqual(ids("https://mtn.securite.example/login"), ["imitation"])
        self.assertEqual(signaux_lien("mtnbenin.example")[0].indice, "le lien imite le nom de MTN")
        self.assertEqual(signaux_lien("gouv-bj.example")[0].indice, "le lien imite un site de l'État")

    def test_imitation_avec_chiffres_ou_lettres_etrangeres(self):
        self.assertIn("imitation", ids("m0m0-bonus.example"))
        self.assertIn("imitation", ids("ce1tiis.example"))
        self.assertIn("imitation", ids("rntn-promo.example"))
        self.assertEqual(ids("https://mtп.example"), ["lettres_speciales", "imitation"])  # п cyrillique

    def test_domaine_exact_d_une_marque_accepte(self):
        # Suffixes officiels fictifs pour ne pas écrire les vrais domaines des opérateurs.
        with mock.patch.object(liens, "SUFFIXES_OFFICIELS", [["gouv", "example"], ["example"]]):
            self.assertEqual(ids("https://mtn.example"), [])
            self.assertEqual(ids("https://momo.mtn.example/aide"), [])
            self.assertEqual(ids("https://moov-africa.example"), [])
            self.assertEqual(ids("https://concours.gouv.example"), [])
            self.assertEqual(ids("https://mtn-bonus.example"), ["imitation"])

    def test_nom_de_marque_sur_une_mauvaise_extension(self):
        self.assertEqual(ids("https://celtiis.example"), ["imitation"])

    def test_mot_qui_contient_une_marque_courte(self):
        self.assertEqual(ids("https://smtnet.example"), [])  # « mtn » au milieu d'un mot

    def test_punycode(self):
        self.assertEqual(ids("https://xn--80ak6aa92e.example"), ["lettres_speciales"])

    def test_adresse_truquee_avec_arobase(self):
        self.assertEqual(ids("https://mtn.example@arnaque.example/x"), ["adresse_truquee"])

    def test_ip_brute(self):
        self.assertEqual(ids("https://192.0.2.10/momo"), ["ip_brute"])
        self.assertEqual(ids("https://[2001:db8::1]/momo"), ["ip_brute"])
        self.assertEqual(ids("https://3221225994/"), ["ip_brute"])  # 192.0.2.10 écrit en un nombre

    def test_http_sans_s(self):
        self.assertEqual(ids("http://boutique.example"), ["http"])
        self.assertEqual(ids("boutique.example"), [])  # sans http écrit, on ne sait pas

    def test_raccourcisseur(self):
        with mock.patch.object(liens, "RACCOURCISSEURS", {"court.example"}):
            self.assertEqual(ids("https://court.example/Ab3"), ["raccourci"])
            self.assertEqual(ids("https://www.court.example/Ab3"), ["raccourci"])
            self.assertEqual(ids("https://pascourt.example/Ab3"), [])

    def test_extension_inhabituelle(self):
        with mock.patch.object(liens, "TLD_INHABITUELS", {"example"}):
            self.assertEqual(signaux_lien("https://cadeau.example")[0].indice,
                             "le lien finit par « .example », rare chez les vraies entreprises")

    def test_adresse_mal_formee_ignoree(self):
        self.assertEqual(signaux_lien("https://[2001:db8::1/x"), [])

    def test_lien_propre(self):
        self.assertEqual(ids("https://www.journal.example/article"), [])


class TestAnalyserLiens(unittest.TestCase):
    def test_sans_doublon_et_le_plus_parlant_d_abord(self):
        texte = "http://a.example et http://celtiis-maj.example"
        self.assertEqual([s.id for s in analyser_liens(texte)], ["imitation", "http"])

    def test_message_sans_lien(self):
        self.assertEqual(analyser_liens("Bonne fête maman !"), [])

    def test_message_momo_06(self):
        """Le lien d'hameçonnage du jeu de test de #5 (momo-06)."""
        texte = ("Celtiis : votre SIM doit être réenregistrée avant le 30/11. Rendez-vous sur "
                 "celtiis-maj.example et saisissez votre numéro et votre code PIN.")
        self.assertEqual([s.indice for s in analyser_liens(texte)], ["le lien imite le nom de Celtiis"])


class TestRegles(unittest.TestCase):
    def test_fichier_coherent(self):
        for marque in liens.MARQUES:
            for motif in marque["motifs"]:
                self.assertRegex(motif, r"^[a-z0-9]+$", f"motif {motif!r} : minuscules, sans tiret")
        self.assertIn("bit.ly", liens.RACCOURCISSEURS)
        self.assertTrue(all(t.isalpha() and t.islower() for t in liens.TLD_INHABITUELS))
        self.assertNotIn("example", liens.TLD_INHABITUELS)


if __name__ == "__main__":
    unittest.main()
