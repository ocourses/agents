"""scripts/claim-issue.sh : le protocole de réclamation d'une issue (labels
agent:dispatched et agent:failed). Une réclamation acceptée à tort fait travailler
deux agents sur la même issue ; un refus à tort bloque la file."""

import unittest

from outils import CasScript, issue

DEPOT = "ocourses/cours"


class ClaimIssue(CasScript):
    def avec(self, *labels):
        self.ecrire_etat({"issues": {DEPOT: [issue(7, "[migration] poly.tex", labels)]}})

    def labels(self):
        return [l["name"] for l in self.etat()["issues"][DEPOT][0]["labels"]]

    def commentaires(self):
        return [c["body"] for c in self.etat()["issues"][DEPOT][0]["comments"]]

    def claim(self, *args):
        return self.lancer("claim-issue.sh", *args)

    # -- status --------------------------------------------------------------
    def test_status(self):
        for labels, attendu in [((), "libre"),
                                (("template-migration",), "libre"),
                                (("agent:dispatched",), "reclamee"),
                                (("agent:failed",), "echec - necessite intervention humaine"),
                                (("agent:dispatched", "agent:failed"),
                                 "echec - necessite intervention humaine")]:
            with self.subTest(labels=labels):
                self.avec(*labels)
                r = self.claim("status", DEPOT, 7)
                self.assertEqual((r.returncode, r.stdout.strip()), (0, attendu), r.stderr)

    def test_status_ne_modifie_rien(self):
        self.avec()
        self.claim("status", DEPOT, 7)
        self.assertEqual(self.appels_qui_ecrivent(), [])

    def test_label_prefixe_ne_compte_pas_pour_reclamee(self):
        self.avec("agent:dispatched-old")
        self.assertEqual(self.claim("status", DEPOT, 7).stdout.strip(), "libre")

    # -- claim ---------------------------------------------------------------
    def test_claim_d_une_issue_libre(self):
        self.avec("template-migration")
        r = self.claim("claim", DEPOT, 7, "Claude Code local")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.labels(), ["template-migration", "agent:dispatched"])
        self.assertEqual(len(self.commentaires()), 1)
        self.assertTrue(self.commentaires()[0].startswith("🔒 Prise en charge par **Claude Code local**"))

    def test_claim_refusee_si_deja_reclamee(self):
        self.avec("agent:dispatched")
        r = self.claim("claim", DEPOT, 7, "moi")
        self.assertEqual(r.returncode, 1)
        self.assertIn("deja reclamee", r.stdout)
        self.assertEqual(self.commentaires(), [])

    def test_claim_refusee_si_en_echec(self):
        self.avec("agent:failed")
        r = self.claim("claim", DEPOT, 7, "moi")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.labels(), ["agent:failed"])
        self.assertEqual(self.commentaires(), [])

    def test_claim_sans_origine_refusee(self):
        self.avec()
        r = self.claim("claim", DEPOT, 7)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.appels_qui_ecrivent(), [])

    # -- release et fail -----------------------------------------------------
    def test_release_retire_la_reclamation(self):
        self.avec("conventions-candidate", "agent:dispatched")
        r = self.claim("release", DEPOT, 7)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.labels(), ["conventions-candidate"])

    def test_fail_remplace_la_reclamation_par_l_echec(self):
        self.avec("agent:dispatched")
        r = self.claim("fail", DEPOT, 7, "compilation impossible")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.labels(), ["agent:failed"])
        self.assertIn("compilation impossible", self.commentaires()[0])
        self.assertIn("Pas de nouvelle tentative automatique", self.commentaires()[0])

    def test_fail_sans_raison(self):
        self.avec()
        self.claim("fail", DEPOT, 7)
        self.assertIn("non precisee", self.commentaires()[0])

    # -- erreurs d'usage -----------------------------------------------------
    def test_sous_commande_inconnue(self):
        self.avec()
        r = self.claim("prendre", DEPOT, 7)
        self.assertEqual(r.returncode, 1)
        self.assertIn("sous-commande inconnue", r.stderr)

    def test_sans_jeton_refuse_avant_tout_appel(self):
        self.avec()
        r = self.lancer("claim-issue.sh", "status", DEPOT, 7, env={"GH_TOKEN": ""})
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.appels(), [])


if __name__ == "__main__":
    unittest.main()
