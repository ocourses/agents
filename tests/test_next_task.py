"""scripts/lib/next-task.sh : le choix de la prochaine tâche de la file.

La file automatique (queue-next.sh) et le tick local (LOCAL-QUEUE.md) le lisent
tous deux : il doit sortir une seule ligne JSON, choisir la plus ancienne issue
éligible, écarter les issues réclamées ou en échec, et donner à chaque nature de
tâche son workflow et son rôle."""

import datetime
import json
import unittest

from outils import DATE_GNU, CasScript, issue

A, B = "ocourses/cours-a", "ocourses/cours-b"


def il_y_a(heures):
    t = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=heures)
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


class NextTask(CasScript):
    def depots(self, *depots):
        (self.dossier / "depots.txt").write_text(
            "# dépôts surveillés\n\n" + "".join(f"{d}\n" for d in depots), encoding="utf-8")

    def suivante(self, **env):
        r = self.lancer("lib/next-task.sh",
                        env={"COURSE_REPOS_FILE": "depots.txt", **env})
        self.assertEqual(r.returncode, 0, r.stderr)
        lignes = r.stdout.splitlines()
        self.assertEqual(len(lignes), 1, f"stdout doit tenir en une ligne JSON : {r.stdout!r}")
        return json.loads(lignes[0])

    # -- rien à faire ----------------------------------------------------------
    def test_aucun_depot_liste(self):
        self.depots()
        self.assertEqual(self.suivante(), {"eligible_count": 0})
        self.assertEqual(self.appels(), [])

    def test_aucune_issue(self):
        self.depots(A)
        self.assertEqual(self.suivante(), {"eligible_count": 0})

    def test_fichier_des_depots_absent(self):
        r = self.lancer("lib/next-task.sh", env={"COURSE_REPOS_FILE": "absent.txt"})
        self.assertEqual(r.returncode, 1)
        self.assertIn("introuvable", r.stderr)

    def test_issue_sans_label_de_file_ignoree(self):
        self.depots(A)
        self.ecrire_etat({"issues": {A: [issue(1, "[versions] template", ["versions"])]}})
        self.assertEqual(self.suivante(), {"eligible_count": 0})

    # -- éligibilité et ordre --------------------------------------------------
    def test_reclamees_et_en_echec_ecartees(self):
        self.depots(A)
        self.ecrire_etat({"issues": {A: [
            issue(1, "[migration] a.tex", ["template-migration", "agent:dispatched"],
                  cree="2026-01-01T00:00:00Z"),
            issue(2, "[migration] b.tex", ["template-migration", "agent:failed"],
                  cree="2026-01-02T00:00:00Z"),
            issue(3, "[migration] c.tex", ["template-migration"], cree="2026-01-03T00:00:00Z"),
        ]}})
        t = self.suivante()
        self.assertEqual((t["eligible_count"], t["number"]), (1, 3))

    def test_la_plus_ancienne_tous_depots_et_natures_confondus(self):
        self.depots(A, B)
        self.ecrire_etat({"issues": {
            A: [issue(10, "[migration] a.tex", ["template-migration"], cree="2026-03-01T00:00:00Z")],
            B: [issue(4, "[conventions] b.tex", ["conventions-style"], cree="2026-02-01T00:00:00Z"),
                issue(5, "[conventions] c.tex", ["conventions-candidate"],
                      cree="2026-02-15T00:00:00Z")],
        }})
        t = self.suivante()
        self.assertEqual((t["eligible_count"], t["repo"], t["number"], t["kind"]),
                         (3, B, 4, "fix"))

    def test_meme_date_departagee_par_le_numero(self):
        meme = "2026-01-01T12:00:00Z"
        self.depots(A, B)
        self.ecrire_etat({"issues": {
            A: [issue(125, "[migration] a.tex", ["template-migration"], cree=meme)],
            B: [issue(123, "[conventions] b.tex", ["conventions-candidate"], cree=meme)],
        }})
        self.assertEqual(self.suivante()["number"], 123)

    # -- correspondance nature → workflow, rôle, tâche ---------------------------
    def test_chaque_nature_a_son_workflow_et_son_role(self):
        cas = [("template-migration", "migration", "agent-migrate-latex.yml",
                "latex-template-migrator", "Migration poly/ch1.tex"),
               ("conventions-candidate", "conventions", "agent-review-conventions.yml",
                "conventions-reviewer", "Triage conventions poly/ch1.tex (#8)"),
               ("conventions-style", "fix", "agent-fix-conventions.yml",
                "conventions-fixer", "Correction conventions poly/ch1.tex"),
               ("conventions-mecanique", "mecanique", "agent-nettoyer.yml",
                "nettoyer", "Nettoyage poly/ch1.tex (#8)")]
        self.depots(A)
        for label, nature, workflow, role, titre_tache in cas:
            with self.subTest(label=label):
                self.ecrire_etat({"issues": {A: [issue(8, "[x] poly/ch1.tex", [label])]}})
                t = self.suivante()
                self.assertEqual(
                    (t["kind"], t["workflow"], t["role"], t["target"], t["task_title"]),
                    (nature, workflow, role, "poly/ch1.tex", titre_tache))
                self.assertIn("poly/ch1.tex", t["task"])

    def test_cible_extraite_du_titre_avec_espaces(self):
        self.depots(A)
        self.ecrire_etat({"issues": {A: [
            issue(2, "[migration] td/td 1.tex", ["template-migration"])]}})
        self.assertEqual(self.suivante()["target"], "td/td 1.tex")

    # -- ramasse-miettes des réclamations abandonnées ---------------------------
    @unittest.skipUnless(DATE_GNU, "date -d de GNU requis (gdate sous macOS)")
    def test_reclamation_abandonnee_marquee_en_echec(self):
        self.depots(A)
        vieille = issue(1, "[migration] a.tex", ["template-migration", "agent:dispatched"])
        vieille["comments"] = [{"body": "🔒 Prise en charge par **file** — x.",
                                "createdAt": il_y_a(5)}]
        recente = issue(2, "[migration] b.tex", ["template-migration", "agent:dispatched"])
        recente["comments"] = [{"body": "🔒 Prise en charge par **moi** — x.",
                                "createdAt": il_y_a(1)}]
        self.ecrire_etat({"issues": {A: [vieille, recente]}})

        self.assertEqual(self.suivante(STALE_HOURS="3"), {"eligible_count": 0})

        issues = {i["number"]: [l["name"] for l in i["labels"]]
                  for i in self.etat()["issues"][A]}
        self.assertEqual(issues[1], ["template-migration", "agent:failed"])
        self.assertEqual(issues[2], ["template-migration", "agent:dispatched"])

    def test_reclamation_sans_commentaire_laissee_en_place(self):
        self.depots(A)
        self.ecrire_etat({"issues": {A: [
            issue(1, "[migration] a.tex", ["template-migration", "agent:dispatched"])]}})
        self.suivante()
        self.assertEqual(self.appels_qui_ecrivent(), [])


if __name__ == "__main__":
    unittest.main()
