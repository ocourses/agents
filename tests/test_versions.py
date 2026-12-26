"""scripts/checkers/versions.sh : une issue `[versions] <chemin>` par sous-module en
retard sur la dernière release de son dépôt, fermée quand il est à jour."""

import subprocess
import unittest

from outils import CasScript, issue

COURS = "ocourses/cours"
TPL = "ocots/latex-template"
SHA = {v: f"{i:x}" * 40 for i, v in enumerate(
    ["v1.0.0", "v1.1.0", "v1.9.0", "v1.10.0", "v2.0.0"], start=1)}
ENTRE = "e" * 40  # un commit épinglé qui n'est pas une release

CHANGELOG = """# Changelog

## v2.0.0 — 2026-05-01

### Changed

- **Renommage** de `\\oldbox`.

---

## v1.10.0 — 2026-04-01

- Dixième.

## v1.1.0 — 2026-02-01

- Première montée.

## v1.0.0 — 2026-01-01

- Début.
"""


class Versions(CasScript):
    def setUp(self):
        super().setUp()
        self.cours = self.dossier / "cours"
        self.cours.mkdir()

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
                       cwd=self.cours, check=True, capture_output=True)

    def epingler(self, sha, url=f"https://github.com/{TPL}", chemin="template"):
        """Un dépôt de cours dont `chemin` est un sous-module épinglé sur `sha`."""
        if not (self.cours / ".git").exists():
            self.git("init", "-q", "-b", "main")
        with open(self.cours / ".gitmodules", "a", encoding="utf-8") as fh:
            fh.write(f'[submodule "{chemin}"]\n\tpath = {chemin}\n\turl = {url}\n')
        self.git("update-index", "--add", "--cacheinfo", f"160000,{sha},{chemin}")
        self.git("add", ".gitmodules")
        self.git("commit", "-q", "-m", "cours")

    def github(self, issues=(), tags=SHA, **api):
        reponses = {f"repos/{TPL}/tags": [{"name": v, "commit": {"sha": s}} for v, s in tags.items()],
                    f"repos/{TPL}/contents/CHANGELOG.md?ref=v2.0.0": CHANGELOG}
        reponses.update(api)
        self.ecrire_etat({"issues": {COURS: list(issues)}, "api": reponses})

    def verifier(self, **env):
        r = self.lancer("checkers/versions.sh", cwd=self.cours, env={"REPO": COURS, **env})
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        return r.stdout

    def issues(self):
        return self.etat()["issues"][COURS]

    # -- à jour ----------------------------------------------------------------
    def test_a_jour_rien_a_ouvrir(self):
        self.epingler(SHA["v2.0.0"])
        self.github()
        sortie = self.verifier()
        self.assertIn("template : à jour (v2.0.0)", sortie)
        self.assertIn("Sous-modules en retard : 0", sortie)
        self.assertEqual(self.appels_qui_ecrivent(), [])

    def test_a_jour_ferme_l_issue_restee_ouverte(self):
        self.epingler(SHA["v2.0.0"])
        self.github(issues=[issue(3, "[versions] template", ["versions"]),
                            issue(4, "[versions] conventions", ["versions"])])
        self.verifier()
        etats = {i["number"]: i["state"] for i in self.issues()}
        self.assertEqual(etats, {3: "CLOSED", 4: "OPEN"})

    # -- en retard -------------------------------------------------------------
    def test_en_retard_ouvre_une_issue_avec_les_versions_a_franchir(self):
        self.epingler(SHA["v1.1.0"])
        self.github()
        self.assertIn("Sous-modules en retard : 1", self.verifier())
        [ouverte] = self.issues()
        self.assertEqual(ouverte["title"], "[versions] template")
        self.assertEqual([l["name"] for l in ouverte["labels"]], ["versions"])
        corps = ouverte["body"]
        self.assertIn("épingle `v1.1.0`", corps)
        # tri par version, pas alphabétique : v1.9.0 avant v1.10.0
        franchir = corps.split("## Versions à franchir")[1].split("## Monter")[0]
        self.assertLess(franchir.index("`v1.9.0`"), franchir.index("`v1.10.0`"))
        self.assertNotIn("`v1.1.0`", franchir)
        self.assertNotIn("majeure", franchir.split("`v2.0.0`")[0])
        self.assertIn("`v2.0.0`](https://github.com/ocots/latex-template/releases/tag/v2.0.0)"
                      " — ⚠️ **majeure**", franchir)
        self.assertIn("git -C template checkout v2.0.0", corps)
        self.assertIn("Recompiler les documents", corps)

    def test_sections_du_changelog_exactes(self):
        self.epingler(SHA["v1.1.0"])
        self.github()
        self.verifier()
        corps = self.issues()[0]["body"]
        bloc = lambda v: corps.split(f"<summary><code>{v}</code></summary>")[1].split("</details>")[0]
        self.assertIn("Renommage", bloc("v2.0.0"))
        self.assertNotIn("Dixième", bloc("v2.0.0"))  # s'arrête au `---`
        self.assertIn("Dixième", bloc("v1.10.0"))
        self.assertNotIn("Première montée", bloc("v1.10.0"))
        self.assertIn("Pas de section `v1.9.0` dans le CHANGELOG", bloc("v1.9.0"))

    def test_commit_entre_deux_releases(self):
        self.epingler(ENTRE)
        compare = {f"repos/{TPL}/compare/{s}...{ENTRE}": {"status": "ahead"}
                   for v, s in SHA.items() if v in ("v1.0.0", "v1.1.0")}
        compare.update({f"repos/{TPL}/compare/{s}...{ENTRE}": {"status": "behind"}
                        for v, s in SHA.items() if v not in ("v1.0.0", "v1.1.0")})
        self.github(**compare)
        self.verifier()
        corps = self.issues()[0]["body"]
        self.assertIn("(`v1.1.0` + des commits, pas une release)", corps)
        self.assertNotIn("[`v1.1.0`]", corps)
        self.assertIn("[`v1.9.0`]", corps)

    def test_commit_anterieur_a_toute_release(self):
        self.epingler(ENTRE)
        self.github()  # aucune comparaison connue : le commit ne descend d'aucun tag
        self.verifier()
        corps = self.issues()[0]["body"]
        self.assertIn("(antérieur à toute release)", corps)
        self.assertIn("[`v1.0.0`]", corps)

    def test_issue_existante_mise_a_jour_puis_inchangee(self):
        self.epingler(SHA["v1.10.0"])
        self.github(issues=[issue(9, "[versions] template", ["versions"], body="ancien")])
        self.assertIn("#9 mise à jour", self.verifier())
        self.assertEqual(len(self.issues()), 1)
        self.assertIn("v2.0.0", self.issues()[0]["body"])
        self.assertIn("#9 inchangée", self.verifier())

    def test_dry_run_ne_touche_a_rien(self):
        self.epingler(SHA["v1.0.0"])
        self.github(issues=[issue(9, "[versions] template", ["versions"], body="ancien")])
        sortie = self.verifier(DRY_RUN="1")
        self.assertIn("  → mettre à jour #9\n", sortie)
        self.assertIn("    | ## Versions à franchir", sortie)
        self.assertEqual(self.appels_qui_ecrivent(), [])

    # -- conventions : un cours en LaTeX reste sur la version 2 ------------------
    CONV = "ocourses/conventions"
    CONV_SHA = {"v1.4.0": "a" * 40, "v2.9.0": "b" * 40, "v2.17.0": "c" * 40,
                "v3.0.0": "d" * 40, "v3.1.0": "f" * 40}

    def conventions(self, version, quarto=False, tags=None, issues=()):
        self.epingler(self.CONV_SHA.get(version, version),
                      url=f"https://github.com/{self.CONV}", chemin="conventions")
        if quarto:
            # doc-engine sans release : ignoré par le détecteur, mais il dit « Quarto »
            self.epingler("9" * 40, url="https://github.com/ocots/doc-engine.git", chemin="tools")
        tags = self.CONV_SHA if tags is None else tags
        self.github(issues=issues, **{
            f"repos/{self.CONV}/tags": [{"name": v, "commit": {"sha": s}} for v, s in tags.items()],
            "repos/ocots/doc-engine/tags": []})
        return self.verifier()

    def test_cours_latex_sur_la_derniere_v2_a_jour(self):
        sortie = self.conventions("v2.17.0", issues=[issue(5, "[versions] conventions", ["versions"])])
        self.assertIn("conventions : à jour (v2.17.0)", sortie)
        self.assertEqual(self.issues()[0]["state"], "CLOSED")

    def test_cours_latex_en_retard_monte_en_v2_seulement(self):
        self.conventions("v2.9.0")
        [ouverte] = self.issues()
        self.assertIn("la dernière release de la version 2, où reste un cours en LaTeX, est"
                      " [`v2.17.0`]", ouverte["body"])
        self.assertIn("git -C conventions checkout v2.17.0", ouverte["body"])
        self.assertNotIn("v3.", ouverte["body"])

    def test_cours_latex_en_v1_monte_jusqu_a_la_v2(self):
        self.conventions("v1.4.0")
        corps = self.issues()[0]["body"]
        self.assertIn("`v2.9.0`](https://github.com/ocourses/conventions/releases/tag/v2.9.0)"
                      " — ⚠️ **majeure**", corps)
        self.assertNotIn("v3.", corps)

    def test_cours_latex_epingle_hors_release_ne_va_pas_en_v3(self):
        self.conventions("e" * 40)
        self.assertIn("checkout v2.17.0", self.issues()[0]["body"])

    def test_cours_quarto_passe_en_v3(self):
        self.conventions("v2.17.0", quarto=True)
        [ouverte] = self.issues()
        self.assertIn("git -C conventions checkout v3.1.0", ouverte["body"])
        self.assertIn("la dernière release est [`v3.1.0`]", ouverte["body"])

    def test_cours_deja_en_v3_suit_la_v3(self):
        self.conventions("v3.0.0")
        self.assertIn("checkout v3.1.0", self.issues()[0]["body"])

    def test_avant_la_v3_rien_ne_change(self):
        self.conventions("v2.9.0", tags={v: s for v, s in self.CONV_SHA.items() if v < "v3"})
        self.assertIn("la dernière release est [`v2.17.0`]", self.issues()[0]["body"])

    # -- cas ignorés -----------------------------------------------------------
    def test_sans_sous_module(self):
        self.git("init", "-q", "-b", "main")
        self.assertIn("rien à vérifier", self.verifier())

    def test_sous_module_hors_github_ignore(self):
        self.epingler(SHA["v1.0.0"], url="https://gitlab.com/x/y")
        self.github()
        self.assertIn("pas un dépôt GitHub", self.verifier())
        self.assertEqual(self.appels(), [])

    def test_depot_sans_release_semver_ignore(self):
        self.epingler(SHA["v1.0.0"])
        self.github(tags={"latest": SHA["v1.0.0"], "v1.0": SHA["v1.1.0"]})
        self.assertIn("n'a pas de release vX.Y.Z", self.verifier())
        self.assertEqual(self.appels_qui_ecrivent(), [])

    def test_tags_illisibles_avertit_sans_echouer(self):
        self.epingler(SHA["v1.0.0"])
        self.ecrire_etat({"issues": {}, "api": {}})
        self.assertIn("::warning::template : tags de ocots/latex-template illisibles", self.verifier())

    def test_sans_repo_refuse(self):
        self.epingler(SHA["v1.0.0"])
        r = self.lancer("checkers/versions.sh", cwd=self.cours,
                        env={"REPO": "", "GITHUB_REPOSITORY": ""})
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.appels(), [])


if __name__ == "__main__":
    unittest.main()
