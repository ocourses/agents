# `ocourses/agents` — base d'agents IA pour les cours

Workflow GitHub Actions réutilisable qui fait travailler un agent IA sur un
dépôt de cours, **sans jamais perdre son travail** : chaque run laisse une
trace complète (issue, branche, fichier de suivi, commits, PR Draft,
commentaire de bilan).

- **Mécanique figée** — l'orchestration (issue → branche → suivi → commit
  *dummy* → PR Draft → travail → bilan) est en **scripts** (`bash` + `gh`),
  déterministe.
- **Liberté** — le travail lui-même est fait par **[OpenCode](https://opencode.ai)**
  (le moteur), modèle **Albert** (`deepseek-v4-flash`), avec tous ses outils.
- **Générique** — un rôle = un fichier Markdown, réutilisable pour n'importe
  quelle tâche (migration LaTeX, corrigés, rédaction, relecture…).

Deux parcours, qui ne se mélangent pas :

| Parcours | Ce qu'il fait | Modèle ? |
|---|---|---|
| **Surveiller** (`check.yml`) | un détecteur cherche ce qui n'est pas conforme dans un cours et ouvre une issue | non |
| **Travailler** (`agent.yml`) | un agent prend une issue, la traite, laisse une PR Draft à relire | oui |

Le fonctionnement interne et l'historique des décisions sont dans
[`ARCHITECTURE.md`](ARCHITECTURE.md), et dans [`docs/`](docs/) pour le détail par sujet.

## Versions

Chaque version est un tag `vX.Y.Z`, décrit dans [`CHANGELOG.md`](CHANGELOG.md).
Un cours appelle une version, jamais `@main` : `check.yml` prend ses scripts au
même commit que lui, et le cours ne change de version que par une PR chez lui.

Sont versionnés la surveillance des versions (`check.yml`, détecteur `versions`)
et la compilation LaTeX (`latex-pr.yml`). **La file d'agents est arrêtée**, par
décision de l'auteur (ocourses/demo-course.dev#181) : plus rien ne se lance tout
seul. `agent.yml`, `nettoyer.yml`, les rôles et les détecteurs `template-migration`
et `conventions` restent sur `main` tant qu'un cours les appelle, puis seront
retirés. Le tag `archive/file-agents` garde l'état complet, file comprise.

Publier : dans une PR, écrire la section `## vX.Y.Z — AAAA-MM-JJ` en haut du
journal. Sa fusion pose le tag et crée la release (`release.yml`).

## Mise en place dans un cours

Sur plan GitHub Free, les secrets d'**organisation** n'atteignent pas les dépôts
privés. Chaque dépôt de cours pose donc ses propres secrets :

```bash
gh secret set ALBERT_API_KEY    -R ocourses/<cours>   # clé Albert
gh secret set AGENTS_READ_TOKEN -R ocourses/<cours>   # PAT fine-grained, Contents:Read
                                                      # sur `agents` + le sous-module template
```

Réglages org (une fois) : *Actions → « Allow GitHub Actions to create and
approve pull requests »* ; et sur ce dépôt, *Actions → Access →
« Accessible from repositories in the organization »*. Les échéances de ces
secrets sont suivies : voir [Maintenance](#maintenance).

## Appeler l'agent depuis un dépôt de cours

```yaml
name: Agent IA
on:
  workflow_dispatch:
    inputs:
      role: { required: true, type: string }
      task: { required: true, type: string }

permissions:
  contents: write
  issues: write
  pull-requests: write

jobs:
  run:
    uses: ocourses/agents/.github/workflows/agent.yml@main
    with:
      role: ${{ inputs.role }}
      task: ${{ inputs.task }}
    secrets:
      ALBERT_API_KEY: ${{ secrets.ALBERT_API_KEY }}
      AGENTS_READ_TOKEN: ${{ secrets.AGENTS_READ_TOKEN }}
```

### Entrées

| Entrée | Défaut | Rôle |
|---|---|---|
| `role` | — | fichier `roles/<role>.md` (override `.agents/roles/<role>.md` prioritaire) |
| `task` | — | la tâche |
| `title` | le rôle | titre court des issue / PR |
| `model` | `deepseek-v4-flash` | id de modèle Albert ([catalogue](docs/exploitation.md#modèles-albert)) |
| `agents_ref` | `main` | ref de ce dépôt |
| `base_branch` | branche par défaut | base de la PR |
| `assignee` | `ocots` | login assigné aux issue / PR |
| `link_issue` | *(vide)* | numéro d'une issue métier qui existe déjà avant le run (template-migration, conventions-candidate, conventions-style) — sert ELLE-MÊME de fil de suivi, aucune issue dédiée n'est créée en plus |
| `close_on_merge` | `true` | si `"false"`, la PR n'ajoute pas `Closes #N` : à utiliser pour un rôle de **triage** (`conventions-reviewer`) dont la PR ne livre aucun correctif de contenu et dont `link_issue` doit pouvoir rester ouverte après fusion — sinon la fusion la ferme avant que le vrai correctif (`conventions-fixer`) n'ait eu lieu |

Un run : `scaffold.sh` met en place le chantier (issue, branche, suivi, PR Draft),
`run-opencode.sh` lance OpenCode, `finalize.sh` poste le bilan. La PR **reste en
Draft** : la relecture est humaine. [Le détail](ARCHITECTURE.md#séquence-dun-run).

## Arborescence

```
.github/workflows/agent.yml      workflow réutilisable (issue → PR → travail → bilan)
.github/workflows/check.yml     workflow réutilisable, générique (détecteurs, pas de modèle)
.github/workflows/latex-pr.yml  workflow réutilisable (compilation LaTeX sur PR non-Draft)
.github/workflows/nettoyer.yml  workflow réutilisable (corrections mécaniques d'ocots-lint, sans modèle)
.github/workflows/secrets-expiry.yml  tourne ICI — relève les échéances de secrets, ouvre une issue
scripts/scaffold.sh           couche A — mise en place du chantier
scripts/run-opencode.sh       couche B — assemble AGENTS.md + lance OpenCode
scripts/finalize.sh           couche A — clôture (suivi + bilan)
scripts/checkers/             un détecteur par fichier (template-migration, conventions, …)
scripts/lib/template-scan.sh  conformité d'un pilote au template, appelée par checkers/template-migration.sh
scripts/check-secrets-expiry.sh  relit config/secrets-expiry.txt, alerte à J-30
config/opencode.json          provider Albert, permissions
config/AGENTS.base.md         socle commun injecté dans AGENTS.md
config/secrets-expiry.txt     échéances des PAT et clés Albert (saisies à la main)
roles/                        un fichier par rôle
docs/                         le détail par sujet (détecteurs, exploitation)
```

## Détecteurs — ce qui n'est pas (encore) conforme

`check.yml` (workflow réutilisable, générique) exécute **un** détecteur
`scripts/checkers/<checker>.sh` sur un dépôt de cours et ouvre une issue par
infraction trouvée. **Scripts déterministes, pas des agents** : `grep` /
Python, aucun appel modèle, aucun budget Albert consommé — tournent sur un
cron sans y penser. Un détecteur = un fichier, même principe que `roles/` pour
les agents : ajouter un détecteur, c'est écrire `scripts/checkers/<nom>.sh`,
rien d'autre à toucher dans `check.yml`.

| Checker | Détecte | Label | Source |
|---|---|---|---|
| `template-migration` | document `.tex` pas (ou pas complètement) migré vers le template `ocots` | `template-migration` | extrait `template/tex/ocots-compat.sty` à chaque run |
| `conventions` | **candidats bruts** (pas un verdict) aux règles mécaniques de `ocourses/conventions` (P2, P3, P5, C4 au 2026-09-11) | `conventions-candidate` | `ocots-lint synchroniser`, par `conventions/bin/ocots-lint` |
| `versions` | sous-module (template, conventions…) en retard sur la dernière release `vX.Y.Z` de son dépôt — une issue `[versions] <chemin>` avec les versions à franchir (majeures signalées) et leurs sections du CHANGELOG ; fermée seule une fois à jour. Pour l'auteur, aucun agent ne la prend | `versions` | tags et CHANGELOG du dépôt du sous-module (API GitHub) |

Ce que fait chacun, en détail : [`docs/detecteurs.md`](docs/detecteurs.md).
Le détecteur `conventions` **n'affirme jamais qu'il y a une vraie infraction** :
chaque candidat est à juger par un agent ou par l'auteur.

### Appel depuis un dépôt de cours

Un seul cron, un job par détecteur activé. Par exemple, `versions` :

```yaml
name: Check — versions
on:
  schedule: [{ cron: "0 6 * * 1" }]
  workflow_dispatch: {}
permissions: { contents: read, issues: write, pull-requests: read }
jobs:
  versions:
    uses: ocourses/agents/.github/workflows/check.yml@v0.1.0
    with:
      checker: versions
    secrets:
      AGENTS_READ_TOKEN: ${{ secrets.AGENTS_READ_TOKEN }}
```

Les détecteurs `template-migration` et `conventions` s'ajoutent de la même façon,
avec `checker: template-migration` ou `checker: conventions`, sur `@main` tant
qu'ils ne sont pas versionnés.

À blanc, sans rien toucher : `REPO=ocourses/<cours> GH_TOKEN=$(gh auth
token) DRY_RUN=1 bash scripts/checkers/versions.sh` depuis le clone du cours.

### Exclure des documents (`.agents-ignore`)

Les deux détecteurs excluent déjà `template/` et `conventions/` (sous-modules)
en dur. Pour exclure autre chose — propre à **un** cours, ex. des slides pas
encore prêtes pour ce traitement — un fichier `.agents-ignore` à la racine du
dépôt de cours, un préfixe de chemin par ligne (`#` pour commenter) :

```
# .agents-ignore
slides/
```

Un fichier exclu voit ses issues déjà ouvertes se fermer au run suivant
([l'effet, détecteur par détecteur](docs/detecteurs.md#effet-de-agents-ignore)).

## Compilation LaTeX sur PR (`latex-pr.yml`)

Workflow réutilisable : compile les documents `.tex` touchés par une PR (une
PR d'agent ou une PR humaine), poste le résultat en commentaire, joint les
PDF/logs en artefact. Ne tourne que sur PR **non-Draft** — centralisé ici
depuis (ocourses/agents#2) parce qu'il était dupliqué au caractère près dans
chaque dépôt de cours.

```yaml
name: Compilation LaTeX (PR)
on:
  pull_request:
    types: [synchronize, ready_for_review, reopened]
    paths: ["**/*.tex", "**/*.sty", "**/*.cls", "**/.latexmkrc", ".gitmodules"]
permissions: { contents: read, pull-requests: write }
jobs:
  compile:
    if: github.event.pull_request.draft == false
    uses: ocourses/agents/.github/workflows/latex-pr.yml@v0.1.0
    secrets:
      AGENTS_READ_TOKEN: ${{ secrets.AGENTS_READ_TOKEN }}
```

Le déclencheur et la condition Draft restent dans le cours
([pourquoi, et les documents liés par `\externaldocument`](ARCHITECTURE.md#compilation-latex-sur-pr-latex-pryml)).

## Lancer un agent sur une issue

Rien ne part tout seul : la file d'attente, qui prenait les issues une à une
chaque nuit, est arrêtée. Un agent se lance à la main, depuis le dépôt du cours :

```bash
gh workflow run <workflow> -R ocourses/<cours> -f target=<fichier> -f issue=<numéro>
```

| Label de l'issue | Workflow du cours | Rôle | Résultat |
|---|---|---|---|
| `template-migration` | `agent-migrate-latex.yml` | `latex-template-migrator` | une PR Draft à relire |
| `conventions-candidate` | `agent-review-conventions.yml` | `conventions-reviewer` | l'issue est fermée, ou devient `conventions-style` |
| `conventions-style` | `agent-fix-conventions.yml` | `conventions-fixer` | une PR Draft à relire |
| `conventions-mecanique` | `agent-nettoyer.yml` | aucun (`scripts/nettoyer-pr.sh`) | une PR Draft, ou l'issue fermée s'il n'y a rien à corriger |

Lancer un seul agent à la fois : `agent.yml` empêche deux runs simultanés dans un
même cours, pas dans deux cours différents, et tous partagent le budget Albert.

## Rôles fournis

**Ces rôles servent aux cours en LaTeX**, qui suivent la version 2 des conventions : ils
lisent des fichiers `.tex`, et les règles qu'ils citent (TD6, par exemple) sont celles de
cette version. Un cours en Quarto suit la version 3 et n'a pas de rôle ici : son moteur,
[`doc-engine`](https://github.com/ocots/doc-engine), vérifie ses sources à la construction.
Un rôle pour ces cours s'écrira quand un travail précis le demandera.

| Rôle | Mission |
|---|---|
| `latex-template-migrator` | passe un document `.tex` (et ses `\input`) au template `ocots`, sans toucher au fond |
| `exercise-corrector` | rédige les corrigés d'un TD |
| `course-author` | complète / rédige une section de poly |
| `reviewer` | relit et produit un rapport, sans réécrire |
| `conventions-reviewer` | trie un candidat `conventions-candidate` (sortie brute d'`ocots-lint`) : confirme, rejette (exemption posée par `ocots-lint exempter`) ou complète — jamais de réécriture du contenu |
| `conventions-fixer` | corrige les points **confirmés** d'une issue `conventions-style`, remède documenté par `ocourses/conventions` — ne tranche pas un choix d'auteur (ex. C2) |
| `judgment-reviewer` | relit un chapitre de polycopié pour les règles de jugement (P1, P3, P4, P7) à partir d'`ocots-lint extraire` : rapport boîte par boîte et section par section, propositions concrètes — aucune écriture dans le cours |
| `td-exam-reviewer` | relit un TD ou un sujet d'examen pour les règles de jugement (TD4–TD6, EX1, EX2, EX4–EX6) à partir d'`ocots-lint extraire --exercices` : rapport exercice par exercice et document par document, propositions concrètes — aucune écriture dans le cours |

### Ajouter un rôle

Créer `roles/<nom>.md` : Mission · Périmètre (interdits) · Cible/références ·
Méthode · Diff idéal. Pas d'instructions sur les outils (OpenCode s'en charge),
pas de scission plan/travail. Le workflow le trouve par son nom.

## Maintenance

- **OpenCode est épinglé** (`OPENCODE_VERSION` dans `scripts/run-opencode.sh`) :
  le bumper de temps en temps, tester via un run avant de merger.
- **Runner** : quand le quota de minutes GitHub des dépôts privés est épuisé, on
  bascule à la main sur le runner `occidata-cpu`, puis on revient :

  ```bash
  bin/runner-switch occidata   # tous les dépôts privés sur Occidata
  bin/runner-switch github     # retour à ubuntu-latest
  bin/runner-switch status     # état actuel, dépôt par dépôt
  ```

  Tout nouveau workflow lit la variable `OCOURSES_RUNNER` :
  `runs-on: ${{ fromJSON(vars.OCOURSES_RUNNER || '"ubuntu-latest"') }}`, jamais
  `ubuntu-latest` en dur ([la règle et ses raisons](docs/exploitation.md#runner--bascule-manuelle-vers-occidata)).
- **Échéances des secrets** : `secrets-expiry.yml` (hebdomadaire) relit
  `config/secrets-expiry.txt` et ouvre une issue sous 30 jours. **Après chaque
  rotation, mettre ce fichier à jour** : GitHub n'expose pas l'échéance d'un PAT
  ([le fonctionnement](docs/exploitation.md#échéances-des-secrets)).

## Tests

```bash
python3 -m unittest discover -s tests          # les scripts, sans réseau ni jeton
shellcheck -S warning scripts/*.sh scripts/*/*.sh bin/*
actionlint                                     # les workflows
```

Les trois tournent en CI sur chaque PR. Toute modification d'un script vient
avec ses tests, dans la même PR ([comment ils sont écrits, et ce qui reste à couvrir](ARCHITECTURE.md#tests)).

## Licence

[MIT](LICENSE).
