"""Outils communs aux tests des scripts : un dossier temporaire, le faux gh en tête
du PATH, et l'exécution d'un script comme le fait un workflow."""

import atexit
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
SCRIPTS = RACINE / "scripts"
FAUX = Path(__file__).resolve().parent / "faux"


def _date_gnu():
    """Vrai si `date -d` est celui de GNU (Ubuntu en CI ; pas le date de macOS)."""
    r = subprocess.run(["date", "-u", "-d", "2000-01-01T00:00:00Z", "+%s"],
                       capture_output=True, text=True)
    return r.returncode == 0


def _cales():
    """Les scripts tournent sous Ubuntu et emploient `date -d` de GNU. Sous macOS,
    `gdate` (coreutils) le remplace, par un lien `date` dans un dossier mis en tête
    du PATH ; sans gdate, les tests qui en dépendent sont sautés (DATE_GNU faux)."""
    if _date_gnu() or not shutil.which("gdate"):
        return None
    dossier = Path(tempfile.mkdtemp(prefix="agents-cales-"))
    atexit.register(shutil.rmtree, dossier, True)
    (dossier / "date").symlink_to(shutil.which("gdate"))
    return dossier


CALES = _cales()
DATE_GNU = _date_gnu() or CALES is not None


class CasScript(unittest.TestCase):
    """Un test qui lance des scripts dans un dossier temporaire, avec un faux gh."""

    def setUp(self):
        self.dossier = Path(tempfile.mkdtemp(prefix="agents-test-"))
        self.addCleanup(shutil.rmtree, self.dossier, True)
        self.fichier_etat = self.dossier / "etat-gh.json"
        self.fichier_journal = self.dossier / "journal-gh.jsonl"
        self.ecrire_etat({"issues": {}, "api": {}})

    # -- état du faux gh ---------------------------------------------------
    def ecrire_etat(self, etat):
        self.fichier_etat.write_text(json.dumps(etat, ensure_ascii=False), encoding="utf-8")

    def etat(self):
        return json.loads(self.fichier_etat.read_text(encoding="utf-8"))

    def appels(self):
        """Les appels faits à gh, chacun comme une liste d'arguments."""
        if not self.fichier_journal.exists():
            return []
        return [json.loads(l) for l in self.fichier_journal.read_text(encoding="utf-8").splitlines()]

    def appels_qui_ecrivent(self):
        lecture = {("issue", "list"), ("issue", "view"), ("label", "create")}
        return [a for a in self.appels() if tuple(a[:2]) not in lecture and a[0] != "api"]

    # -- exécution ---------------------------------------------------------
    def lancer(self, script, *args, cwd=None, env=None):
        environ = {
            "PATH": os.pathsep.join([str(FAUX), *([str(CALES)] if CALES else []),
                                     os.environ["PATH"]]),
            "HOME": str(self.dossier),
            "LANG": "C.UTF-8",
            "GH_TOKEN": "jeton-factice",
            "FAUX_GH_ETAT": str(self.fichier_etat),
            "FAUX_GH_JOURNAL": str(self.fichier_journal),
        }
        environ.update(env or {})
        return subprocess.run(["bash", str(SCRIPTS / script), *map(str, args)],
                              cwd=cwd or self.dossier, env=environ,
                              capture_output=True, text=True, timeout=120)


def issue(numero, titre, labels=(), cree="2026-01-01T00:00:00Z", **autres):
    return {"number": numero, "title": titre, "createdAt": cree,
            "labels": [{"name": l} for l in labels], "comments": [],
            "body": "", "state": "OPEN", **autres}
