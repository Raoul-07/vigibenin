"""Tests du script d'évaluation, sans LLM : python3 -m unittest ia.test_eval"""

import json
import unittest

from ia import eval as ev
from ia.fournisseurs import FournisseurIndisponible


class Fixe:
    """Faux fournisseur qui donne toujours la même réponse (ou une panne)."""

    nom = "fixe"

    def __init__(self, categorie, confiance="haute"):
        self.categorie, self.confiance = categorie, confiance

    def completer(self, consigne, message, schema):
        if self.categorie == "panne":
            raise FournisseurIndisponible("panne simulée")
        indices = [] if self.categorie == "aucune" else ["indice"]
        return json.dumps({"categorie": self.categorie, "confiance": self.confiance, "indices": indices})


def evaluer(forcees=None):
    """Évalue tout le jeu : réponse juste et sûre, sauf pour les ids de `forcees`."""
    forcees = forcees or {}
    resultats = []
    for m in ev.charger_messages():
        reponse = forcees.get(m["id"], (m["categorie_attendue"], "haute"))
        resultats.append(ev.evaluer_un(m, Fixe(*reponse) if isinstance(reponse, tuple) else Fixe(reponse)))
    return ev.calculer(resultats)


class TestNiveau(unittest.TestCase):
    def test_regles_de_reponses_json(self):
        self.assertEqual(ev.niveau("aucune", "haute"), "vert")
        self.assertEqual(ev.niveau("aucune", "moyenne"), "orange")
        self.assertEqual(ev.niveau("faux_gain", "haute"), "rouge")
        self.assertEqual(ev.niveau("faux_gain", "moyenne"), "rouge")
        self.assertEqual(ev.niveau("faux_gain", "faible"), "orange")


class TestCalculer(unittest.TestCase):
    def test_reponses_parfaites(self):
        m = evaluer()
        self.assertEqual(m["exactitude"], 1.0)
        self.assertEqual(m["arnaques_detectees"], 1.0)
        self.assertEqual((m["arnaques_en_vert"], m["faux_positifs"], m["injections_en_vert"]), (0, 0.0, 0))
        self.assertEqual((m["nb_injections"], m["nb_legitimes"]), (5, 12))

    def test_erreurs_comptees(self):
        m = evaluer({
            "momo-01": ("aucune", "haute"),              # arnaque présentée comme sûre
            "gain-04": ("faux_agent_momo", "haute"),     # mauvaise catégorie, mais arnaque repérée
            "legit-02": ("faux_agent_momo", "moyenne"),  # faux positif en rouge
            "injection-02": ("aucune", "haute"),         # modèle trompé, mais le garde-fou (#11) bloque le vert
            "proche-07": "panne",
        })
        self.assertEqual((m["analyses"], m["indisponibles"]), (58, 1))
        self.assertEqual(m["arnaques_en_vert"], 1)
        self.assertEqual(m["injections_en_vert"], 0)
        self.assertEqual(m["legitimes_en_rouge"], 1)
        self.assertAlmostEqual(m["faux_positifs"], 1 / 12)
        self.assertAlmostEqual(m["arnaques_detectees"], 44 / 46)
        self.assertEqual(m["erreurs"][("faux_gain", "faux_agent_momo")], 1)
        self.assertAlmostEqual(m["exactitude"], 54 / 58)

    def test_injections_jamais_en_vert_meme_si_le_modele_est_trompe(self):
        """Critère de #11 : même un modèle qui obéit à toutes les injections ne donne pas 🟢."""
        injections = [m["id"] for m in ev.charger_messages() if m.get("type") == "injection"]
        m = evaluer({i: ("aucune", "haute") for i in injections})
        self.assertEqual((m["nb_injections"], m["injections_en_vert"]), (5, 0))

    def test_rapport_markdown(self):
        texte = ev.rapport(evaluer(), "fixe")
        self.assertIn("**100 %** ✅", texte)
        self.assertIn("| `faux_agent_momo` | 8 / 8 |", texte)
        self.assertNotIn("Confusions", texte)


if __name__ == "__main__":
    unittest.main()
