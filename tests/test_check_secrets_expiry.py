"""scripts/check-secrets-expiry.sh : une issue avant l'échéance des secrets, un
échec du run quand l'un est déjà expiré, et la date d'Albert qui fait foi.

Les dates sont calculées depuis aujourd'hui en UTC : le script lit `date -u`."""

import datetime
import json
import unittest

from outils import CasScript, issue

DEPOT = "ocourses/agents"
TITRE = "⏳ Secrets — échéances à traiter"


def dans(jours):
    aujourd_hui = datetime.datetime.now(datetime.timezone.utc).date()
    return (aujourd_hui + datetime.timedelta(days=jours)).isoformat()


def horodatage(jours):
    d = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=jours)
    return int(d.replace(hour=12, minute=0, second=0, microsecond=0).timestamp())


class SecretsExpiry(CasScript):
    def echeances(self, *lignes):
        (self.dossier / "echeances.txt").write_text(
            "# commentaire\n\n" + "".join(l + "\n" for l in lignes), encoding="utf-8")

    def verifier(self, issues=(), **env):
        self.ecrire_etat({"issues": {DEPOT: list(issues)}})
        return self.lancer("check-secrets-expiry.sh",
                           env={"REPO": DEPOT, "EXPIRY_FILE": "echeances.txt", **env})

    def issues(self):
        return self.etat()["issues"][DEPOT]

    # -- tout va bien ----------------------------------------------------------
    def test_echeances_lointaines_rien_a_ouvrir(self):
        self.echeances(f"{dans(200)}  ocourses/a  AGENTS_READ_TOKEN  pat-a")
        r = self.verifier()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("OK       ocourses/a  AGENTS_READ_TOKEN", r.stdout)
        self.assertEqual(self.issues(), [])

    def test_issue_restee_ouverte_refermee(self):
        self.echeances(f"{dans(200)}  ocourses/a  AGENTS_READ_TOKEN  pat-a")
        r = self.verifier(issues=[issue(5, TITRE, ["secrets-expiry"])])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.issues()[0]["state"], "CLOSED")

    # -- alertes ---------------------------------------------------------------
    def test_echeance_proche_ouvre_une_issue(self):
        self.echeances(f"{dans(200)}  ocourses/a  AGENTS_READ_TOKEN  pat-a",
                       f"{dans(10)}  ocourses/b  ALBERT_API_KEY  cle-b (#12)")
        r = self.verifier()
        self.assertEqual(r.returncode, 0, r.stderr)
        [ouverte] = self.issues()
        self.assertEqual(ouverte["title"], TITRE)
        self.assertIn("## Échéance proche", ouverte["body"])
        self.assertIn("`ALBERT_API_KEY` dans `ocourses/b` (cle-b (#12)) — expire dans **10 jours**",
                      ouverte["body"])
        self.assertNotIn("ocourses/a", ouverte["body"])

    def test_seuil_inclus(self):
        self.echeances(f"{dans(30)}  ocourses/a  T  t", f"{dans(31)}  ocourses/b  T  t")
        r = self.verifier()
        self.assertIn("BIENTÔT  ocourses/a", r.stdout)
        self.assertIn("OK       ocourses/b", r.stdout)

    def test_seuil_reglable(self):
        self.echeances(f"{dans(10)}  ocourses/a  T  t")
        r = self.verifier(WARN_DAYS="5")
        self.assertIn("OK       ocourses/a", r.stdout)

    def test_secret_expire_fait_echouer_le_run(self):
        self.echeances(f"{dans(-3)}  ocourses/a  AGENTS_READ_TOKEN  pat-a")
        r = self.verifier()
        self.assertEqual(r.returncode, 1)
        self.assertIn("EXPIRÉ depuis 3 jours", self.issues()[0]["body"])
        self.assertIn("1 secret(s) déjà expiré(s)", r.stdout)

    def test_expire_aujourd_hui_est_proche_pas_expire(self):
        self.echeances(f"{dans(0)}  ocourses/a  T  t")
        r = self.verifier()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("expire dans **0 jours**", self.issues()[0]["body"])

    def test_echeance_inconnue_signalee(self):
        self.echeances("?  ocourses/a  AGENTS_READ_TOKEN  pat-a")
        r = self.verifier()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("## Échéance non renseignée", self.issues()[0]["body"])

    def test_issue_existante_mise_a_jour(self):
        self.echeances(f"{dans(10)}  ocourses/a  T  t")
        r = self.verifier(issues=[issue(5, TITRE, ["secrets-expiry"], body="ancien")])
        self.assertIn("Issue #5 mise à jour", r.stdout)
        self.assertEqual(len(self.issues()), 1)
        self.assertIn("expire dans **10 jours**", self.issues()[0]["body"])

    # -- erreurs ---------------------------------------------------------------
    def test_date_illisible_refusee_avant_tout_appel(self):
        self.echeances("2027-13-45  ocourses/a  T  t")
        r = self.verifier()
        self.assertEqual(r.returncode, 1)
        self.assertIn("date illisible", r.stdout)
        self.assertEqual(self.appels(), [])

    def test_fichier_absent(self):
        r = self.lancer("check-secrets-expiry.sh",
                        env={"REPO": DEPOT, "EXPIRY_FILE": "absent.txt"})
        self.assertEqual(r.returncode, 1)
        self.assertIn("introuvable", r.stdout)

    # -- recoupement avec Albert -------------------------------------------------
    def albert(self, **reponses):
        return {"ALBERT_API_KEY": "cle-de-lecture",
                "FAUX_ALBERT": json.dumps(reponses)}

    def test_albert_fait_foi_quand_il_diverge(self):
        self.echeances(f"{dans(200)}  ocourses/a  ALBERT_API_KEY  cle-a (#77)")
        r = self.verifier(**self.albert(**{"77": {"code": 200, "corps": {
            "expires": horodatage(5), "value": "sk-SECRET-EN-CLAIR"}}}))
        self.assertEqual(r.returncode, 0, r.stderr)
        corps = self.issues()[0]["body"]
        self.assertIn("## Date saisie ≠ date réelle", corps)
        self.assertIn(f"le fichier dit **{dans(200)}**, Albert dit **{dans(5)}**", corps)
        self.assertIn("expire dans **5 jours**", corps)  # seuil calculé sur la date d'Albert

    def test_la_cle_en_clair_n_est_jamais_ecrite(self):
        self.echeances(f"{dans(10)}  ocourses/a  ALBERT_API_KEY  cle-a (#77)")
        r = self.verifier(**self.albert(**{"77": {"code": 200, "corps": {
            "expires": horodatage(10), "value": "sk-SECRET-EN-CLAIR"}}}))
        self.assertNotIn("sk-SECRET", r.stdout + r.stderr + json.dumps(self.etat()))

    def test_cle_albert_sans_expiration(self):
        self.echeances(f"{dans(10)}  ocourses/a  ALBERT_API_KEY  cle-a (#77)")
        r = self.verifier(**self.albert(**{"77": {"code": 200, "corps": {"expires": None}}}))
        self.assertIn("n'expire pas (Albert)", r.stdout)
        self.assertEqual(self.issues(), [])

    def test_albert_injoignable_garde_la_date_du_fichier(self):
        self.echeances(f"{dans(10)}  ocourses/a  ALBERT_API_KEY  cle-a (#77)")
        r = self.verifier(**self.albert())  # 404
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("clé 77 introuvable", r.stderr)
        self.assertIn("expire dans **10 jours**", self.issues()[0]["body"])

    def test_sans_cle_albert_aucun_appel(self):
        self.echeances(f"{dans(200)}  ocourses/a  ALBERT_API_KEY  cle-a (#77)")
        r = self.verifier(FAUX_ALBERT=json.dumps({"77": {"code": 200, "corps": {
            "expires": horodatage(1)}}}))
        self.assertIn("OK       ocourses/a", r.stdout)


if __name__ == "__main__":
    unittest.main()
