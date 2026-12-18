"""scripts/lib/template-scan.sh : verdict CLEAN / MISSING / LEGACY d'un pilote .tex.

Le même composant sert au détecteur et à la revérification après migration ;
un faux négatif ici ferme une issue de détection sur une migration incomplète."""

import unittest

from outils import CasScript

COMPAT = r"""
\NewDocumentEnvironment{vieillebox}{}{}{}
\ocotsaliasenv{vieuxthm}{theorem}
\NewDocumentEnvironment{ocots@interne}{}{}{}
\newcommand{\vieillecmd}{x}
\let\vieuxlet\relax
\DeclareRobustCommand{\ind}{\mathbb{1}}
\DeclareRobustCommand{\FM}{F}
\newcommand{\ocots@cache}{y}
"""

MODERNE = "\\documentclass{ocots-book}\n\\usepackage[poly]{ocots}\n"


class TemplateScan(CasScript):
    def setUp(self):
        super().setUp()
        (self.dossier / "compat.sty").write_text(COMPAT, encoding="utf-8")

    def fichier(self, chemin, texte):
        p = self.dossier / chemin
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(texte, encoding="utf-8")

    def scanner(self, *pilotes):
        r = self.lancer("lib/template-scan.sh", "compat.sty", *pilotes)
        self.assertEqual(r.returncode, 0, r.stderr)
        return [ligne.split("\t") for ligne in r.stdout.splitlines()]

    # -- verdicts ------------------------------------------------------------
    def test_pilote_sans_le_paquet_ocots_est_missing(self):
        self.fichier("poly.tex", "\\documentclass{book}\n\\begin{vieillebox}\\end{vieillebox}\n")
        self.assertEqual(self.scanner("poly.tex"), [["MISSING", "poly.tex", ""]])

    def test_pilote_migre_sans_nom_legacy_est_clean(self):
        self.fichier("poly.tex", MODERNE + "\\begin{theorem}x\\end{theorem}\n")
        self.assertEqual(self.scanner("poly.tex"), [["CLEAN", "poly.tex", ""]])

    def test_noms_legacy_listes_tries_et_dedoublonnes(self):
        self.fichier("poly.tex", MODERNE
                     + "\\begin{vieuxthm}\\end{vieuxthm}\n\\vieillecmd \\vieillecmd\n"
                     + "\\begin{vieillebox}\\end{vieillebox}\n\\vieuxlet\n")
        self.assertEqual(self.scanner("poly.tex"),
                         [["LEGACY", "poly.tex", "vieillebox vieillecmd vieuxlet vieuxthm"]])

    def test_options_du_paquet_sur_plusieurs_lignes(self):
        self.fichier("poly.tex", "\\documentclass{beamer}\n\\usepackage[\n  slides,\n]{ocots}\n")
        self.assertEqual(self.scanner("poly.tex")[0][0], "CLEAN")

    def test_plusieurs_pilotes_une_ligne_chacun(self):
        self.fichier("a.tex", MODERNE)
        self.fichier("b.tex", "\\documentclass{article}\n")
        self.assertEqual([l[:2] for l in self.scanner("a.tex", "b.tex")],
                         [["CLEAN", "a.tex"], ["MISSING", "b.tex"]])

    # -- chaîne \input / \include ------------------------------------------
    def test_nom_legacy_dans_un_fichier_inclus(self):
        self.fichier("poly/poly.tex", MODERNE + "\\input{chapitres/un}\n")
        self.fichier("poly/chapitres/un.tex", "\\include{deux.tex}\n")
        self.fichier("poly/chapitres/deux.tex", "\\vieillecmd\n")
        self.assertEqual(self.scanner("poly/poly.tex"),
                         [["LEGACY", "poly/poly.tex", "vieillecmd"]])

    def test_inclusion_circulaire_ne_boucle_pas(self):
        self.fichier("poly.tex", MODERNE + "\\input{a}\n")
        self.fichier("a.tex", "\\input{b}\n")
        self.fichier("b.tex", "\\input{a}\n\\vieillecmd\n")
        self.assertEqual(self.scanner("poly.tex"), [["LEGACY", "poly.tex", "vieillecmd"]])

    def test_inclusion_d_un_fichier_absent_est_ignoree(self):
        self.fichier("poly.tex", MODERNE + "\\input{absent}\n")
        self.assertEqual(self.scanner("poly.tex")[0][0], "CLEAN")

    # -- extraction des noms depuis ocots-compat.sty ------------------------
    def test_noms_internes_en_arobase_ignores(self):
        self.fichier("poly.tex", MODERNE + "\\makeatletter\\ocots@cache\\begin{ocots@interne}\n")
        self.assertEqual(self.scanner("poly.tex")[0][0], "CLEAN")

    def test_nom_suivi_d_un_souligne_est_detecte(self):
        # Régression (ocourses/mesure-integration-enseignants#130) : `\bNOM\b` ratait
        # `\ind_{A}` et `\FM_+`, `_` comptant comme caractère de mot pour grep.
        self.fichier("poly.tex", MODERNE + "$\\ind_{A}$ et $\\FM_+(x)$\n")
        self.assertEqual(self.scanner("poly.tex"), [["LEGACY", "poly.tex", "FM ind"]])

    def test_prefixe_d_un_nom_plus_long_n_est_pas_detecte(self):
        self.fichier("poly.tex", MODERNE + "\\indicatrice \\vieillecmdbis\n")
        self.assertEqual(self.scanner("poly.tex")[0][0], "CLEAN")

    def test_macro_redefinie_dans_le_cours_n_est_pas_signalee(self):
        self.fichier("poly.tex", MODERNE + "\\input{macros}\n\\vieillecmd \\ind\n")
        self.fichier("macros.tex", "\\renewcommand{\\vieillecmd}{z}\n")
        self.assertEqual(self.scanner("poly.tex"), [["LEGACY", "poly.tex", "ind"]])

    # -- erreurs d'usage ----------------------------------------------------
    def test_sans_pilote_sortie_2(self):
        r = self.lancer("lib/template-scan.sh", "compat.sty")
        self.assertEqual(r.returncode, 2)
        self.assertIn("usage", r.stderr)

    def test_compat_absent_sortie_2(self):
        self.fichier("poly.tex", MODERNE)
        r = self.lancer("lib/template-scan.sh", "absent.sty", "poly.tex")
        self.assertEqual(r.returncode, 2)
        self.assertIn("compat introuvable", r.stderr)

    def test_compat_sans_nom_avertit_sans_echouer(self):
        (self.dossier / "compat.sty").write_text("% vide\n", encoding="utf-8")
        self.fichier("poly.tex", MODERNE)
        r = self.lancer("lib/template-scan.sh", "compat.sty", "poly.tex")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("aucun nom legacy extrait", r.stderr)
        self.assertEqual(r.stdout, "CLEAN\tpoly.tex\t\n")


if __name__ == "__main__":
    unittest.main()
