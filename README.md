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

Voir [`ARCHITECTURE.md`](ARCHITECTURE.md) pour le détail et l'historique des
décisions.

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

## Séquence d'un run

1. `scaffold.sh` — issue (assignée `ocots`, label `agent`), branche
   `agent/<slug>-<run_id>`, fichier de suivi `.agents/runs/<slug>-<run_id>.md`
   (commit *dummy*), PR **Draft** (assignée `ocots`, « Closes #issue »).
2. `run-opencode.sh` — assemble `AGENTS.md` (socle + rôle + contexte) et
   `opencode.json`, lance `opencode run --auto`. OpenCode écrit son plan et son
   journal dans le fichier de suivi, édite, **commite lui-même** (Conventional
   Commits).
3. `finalize.sh` — met le suivi à jour, pousse, poste la section `## Bilan` du
   suivi en **commentaire de PR**. La PR **reste en Draft** (relecture humaine).

En cas d'échec : l'état partiel est poussé, un commentaire signale l'interruption.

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
| `model` | `deepseek-v4-flash` | id de modèle Albert |
| `agents_ref` | `main` | ref de ce dépôt |
| `base_branch` | branche par défaut | base de la PR |
| `assignee` | `ocots` | login assigné aux issue / PR |
| `link_issue` | *(vide)* | numéro d'une issue métier qui existe déjà avant le run (template-migration, conventions-candidate, conventions-style) — sert ELLE-MÊME de fil de suivi, aucune issue dédiée n'est créée en plus |
| `close_on_merge` | `true` | si `"false"`, la PR n'ajoute pas `Closes #N` : à utiliser pour un rôle de **triage** (`conventions-reviewer`) dont la PR ne livre aucun correctif de contenu et dont `link_issue` doit pouvoir rester ouverte après fusion — sinon la fusion la ferme avant que le vrai correctif (`conventions-fixer`) n'ait eu lieu |

### Secrets (au niveau du **dépôt** appelant)

Sur plan GitHub Free, les secrets d'**organisation** n'atteignent pas les dépôts
privés. Chaque dépôt de cours pose donc ses propres secrets :

```bash
gh secret set ALBERT_API_KEY    -R ocourses/<cours>   # clé Albert
gh secret set AGENTS_READ_TOKEN -R ocourses/<cours>   # PAT fine-grained, Contents:Read
                                                      # sur `agents` + le sous-module template
```

Réglages org (une fois) : *Actions → « Allow GitHub Actions to create and
approve pull requests »* ; et sur ce dépôt, *Actions → Access →
« Accessible from repositories in the organization »*.

## Modèles Albert

`GET /v1/models` fait foi (le catalogue bouge). Au 2026-09-08 :
`deepseek-v4-flash` (défaut, coding agentique, 131k), `openai/gpt-oss-120b`
(généraliste), `qwen3-coder-30b-A3b-instruct`, `gemma-4-31b-it`,
`mistral-small-3-2-24b-instruct-2506`, `ministral-3-8b-instruct-2512`.
Passe l'id exact en input `model`.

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

### `versions`

Dans le `check.yml` du cours :

```yaml
  versions:
    uses: ocourses/agents/.github/workflows/check.yml@v0.1.0
    with:
      checker: versions
    secrets:
      AGENTS_READ_TOKEN: ${{ secrets.AGENTS_READ_TOKEN }}
```

À la main, sans rien toucher : `REPO=ocourses/<cours> GH_TOKEN=$(gh auth
token) DRY_RUN=1 bash scripts/checkers/versions.sh` depuis le clone du cours.

**Les conventions d'un cours en LaTeX restent en version 2.** La version 3 est
écrite pour les cours en Quarto, que le détecteur reconnaît à leur sous-module
`ocots/doc-engine`. Un cours sans ce sous-module n'est signalé que s'il est en
retard sur la dernière `v2.Y.Z` ; la v3 ne lui est jamais proposée.

### `template-migration`

Deux statuts : `MISSING` (pilote sans `\usepackage[...]{ocots}` — jamais
migré) / `LEGACY` (pilote migré, mais lui ou sa chaîne `\input` utilise
encore un nom de `ocots-compat.sty`). La liste des noms « legacy » est
extraite du fichier à chaque run, pas codée en dur : il maigrit au fil des
migrations, le détecteur se resserre tout seul. Chaque issue contient le
statut, les macros en cause, et la commande prête à lancer
(`gh workflow run agent-migrate-latex.yml -f target=...`).

⚠️ Une ligne de `ocots-compat.sty` ne se supprime que quand **plus aucun
document, dans aucun dépôt de cours existant**, n'utilise ce nom — et un
cours pas encore créé ne peut de toute façon pas être scanné. Ce n'est donc
jamais *prouvable*, seulement *mesurable sur l'existant* : la suppression
reste une décision de dépréciation humaine, pas un geste automatique. Ce qui
est automatisable, en revanche, c'est d'empêcher la régression : qu'un
document **neuf** réintroduise un nom `my*` (à outiller en CI si besoin,
séparément de ce détecteur).

### `conventions`

Le détecteur délègue tout à `./conventions/bin/ocots-lint synchroniser`
([`ocots-lint`](https://github.com/ocourses/lint#les-issues-du-cours--synchroniser)),
en Python testé : une issue **candidate** par fichier (pas par ligne, label
`conventions-candidate`), `.agents-ignore` respecté, les empreintes et la voie
(`mecanique`, `correction`, `tri`) de chaque trouvaille dans l'issue, un rejet
qui n'est pas redemandé, une candidate fermée quand son fichier n'a plus de
trouvaille, et rien de touché si l'analyse échoue. Il demande
`ocourses/conventions` **v2.2.0 ou plus** (le relais `bin/ocots-lint`) : un cours
plus ancien fait échouer le job, avec la consigne de monter ses conventions.
L'ancien chemin en bash, qui enveloppait `conventions/bin/verifier`, est
retiré depuis que tous les cours sont montés (2026-10-01).

**Voie mécanique** : les trouvailles que `ocots-lint nettoyer` sait corriger
(`~:`, guillemets si `csquotes` est chargé) ont leur propre issue,
`[nettoyer] <fichier>` (label `conventions-mecanique`). Dans le
cours, `agent-nettoyer.yml`, lancé à la main, appelle le workflow
réutilisable [`nettoyer.yml`](.github/workflows/nettoyer.yml) :
[`scripts/nettoyer-pr.sh`](scripts/nettoyer-pr.sh) corrige le fichier et
ouvre ou met à jour une PR Draft sur la branche déterministe
`ocots-lint/nettoyer/<fichier>` — **aucun modèle, aucun budget Albert**. Le
tri (`conventions-reviewer`) ne voit plus ces lignes.

**Ce détecteur n'affirme jamais qu'il y a une vraie infraction.** L'outil
le dit lui-même (`conventions/README.md`, § « Ce que l'outil ne fait
pas ») : il rate des choses, il signale parfois du correct, zéro trouvaille
ne certifie pas la conformité. Chaque candidat est donc explicitement
marqué comme non relu, et **le jugement est délégué à un agent**
(`conventions-reviewer`, voir « Lancer un agent sur une issue » plus bas) — jamais
transformé en verdict par ce seul script. Nécessite le sous-module
`conventions/` ; s'il est absent, le checker sort proprement sans rien
faire (`::warning::`).

### Exclure des documents (`.agents-ignore`)

Les deux détecteurs excluent déjà `template/` et `conventions/` (sous-modules)
en dur. Pour exclure autre chose — propre à **un** cours, ex. des slides pas
encore prêtes pour ce traitement — un fichier `.agents-ignore` à la racine du
dépôt de cours, un préfixe de chemin par ligne (`#` pour commenter) :

```
# .agents-ignore
slides/
```

Absent = aucune exclusion, comportement inchangé. Ce n'est **pas** une règle
du template (sinon elle serait dans les détecteurs eux-mêmes, pas dans un
fichier par dépôt) : `automatique-enseignants`, par exemple, migre ses
slides normalement.

Effet différent selon le détecteur, à cause de leur mécanique respective :

- **`conventions`** : un fichier exclu n'entre jamais dans le regroupement,
  donc une candidate déjà ouverte pour lui se referme **automatiquement** au
  run suivant avec le motif GitHub `not planned` et un commentaire indiquant
  qu'elle est désormais hors périmètre. Une candidate non exclue qui n'a plus
  de trouvaille brute conserve sa fermeture `completed`.
- **`template-migration`** : les issues déjà ouvertes sont également relues au
  run suivant ; celles dont le pilote est désormais exclu se ferment
  automatiquement avec le motif `not planned` et une explication. Les issues
  simplement devenues conformes ne sont pas fermées par ce checker.

### Appel depuis un dépôt de cours

Un seul cron, un job par détecteur activé (le job « générique » ci-dessous
sert de modèle pour en ajouter d'autres) :

```yaml
name: Check — conformité (template + conventions)
on:
  schedule: [{ cron: "0 6 * * 1" }]
  workflow_dispatch: {}
permissions: { contents: read, issues: write, pull-requests: read }
jobs:
  template-migration:
    uses: ocourses/agents/.github/workflows/check.yml@main
    with: { checker: template-migration }
    secrets:
      AGENTS_READ_TOKEN: ${{ secrets.AGENTS_READ_TOKEN }}
  conventions:
    uses: ocourses/agents/.github/workflows/check.yml@main
    with: { checker: conventions }
    secrets:
      AGENTS_READ_TOKEN: ${{ secrets.AGENTS_READ_TOKEN }}
```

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

Le déclencheur (`on: pull_request`) et la condition Draft restent dans le
dépôt appelant : un workflow `workflow_call` ne peut pas être déclenché
directement par un événement `pull_request`.

**Documents liés par `\externaldocument`** (xr-hyper : un poly et ses
compléments se citent mutuellement) : chacun lit le `.aux` de l'autre, absent
d'un checkout propre. Avant la passe qui compte, le workflow compile donc une
fois (sans verdict) chaque document à compiler qui porte `\externaldocument`
et ceux qu'il désigne, même s'ils ne sont pas dans la PR. Sans cela, le premier
compilé gardait des `??` et la PR échouait à tort.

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

## Ajouter un rôle

Créer `roles/<nom>.md` : Mission · Périmètre (interdits) · Cible/références ·
Méthode · Diff idéal. Pas d'instructions sur les outils (OpenCode s'en charge),
pas de scission plan/travail. Le workflow le trouve par son nom.

## Maintenance

- **OpenCode est épinglé** (`OPENCODE_VERSION` dans `scripts/run-opencode.sh`).
  Bumper de temps en temps, tester via un run avant de merger.
- Les identifiants de modèles Albert peuvent devenir périmés — vérifier
  `GET /v1/models`.

### Runner : bascule manuelle vers Occidata

`agent.yml`, `check.yml`, `latex-pr.yml` et `nettoyer.yml` tournent sur
`ubuntu-latest`. Pour un dépôt privé, cela consomme les minutes GitHub de
l'organisation. Quand le quota est épuisé, on bascule à la main sur le runner
`occidata-cpu` (cluster Occidata de l'IRIT, labels `occidata,cpu`, dépôts privés
seulement), puis on revient :

```bash
bin/runner-switch occidata   # tous les dépôts privés sur Occidata
bin/runner-switch github     # retour à ubuntu-latest
bin/runner-switch status     # état actuel, dépôt par dépôt
```

Le script pose (ou retire) la variable `OCOURSES_RUNNER` sur **chaque dépôt
privé**. Une variable d'organisation ne marcherait pas : avec GitHub Free, les
variables d'organisation ne sont pas transmises aux dépôts privés. Un dépôt
privé créé après une bascule n'est pas couvert : relancer `runner-switch
occidata`. Pour ne basculer qu'un dépôt, `gh variable set OCOURSES_RUNNER -R
ocourses/<dépôt> --body '["self-hosted","occidata","cpu"]'`. Pour
`nettoyer.yml`, l'entrée `runs-on` de l'appelant, si elle est renseignée, garde
la priorité.

**Règle pour tout nouveau workflow.** La bascule ne couvre que les jobs qui lisent
la variable. Tout job qui tourne pour un dépôt privé écrit donc :

```yaml
runs-on: ${{ fromJSON(vars.OCOURSES_RUNNER || '"ubuntu-latest"') }}
```

et jamais `ubuntu-latest` en dur. Ça vaut aussi pour un petit job de préparation
(comme `liste` dans `agent-migrate-batch.yml`) : s'il ne démarre pas, tout le
workflow est bloqué. Ça vaut enfin pour un workflow réutilisable d'un autre dépôt
(comme `verifier-pr.yml` d'`ocots-lint`, depuis v0.5.1). `vars` y désigne les
variables du dépôt appelant. Pour vérifier qu'aucun job n'y échappe :

```bash
gh api repos/ocourses/<dépôt>/contents/.github/workflows --jq '.[].name'   # puis chercher `runs-on: ubuntu-latest`
```

Occidata n'a pas Docker. Sur un runner auto-hébergé (`runner.environment`),
`latex-pr.yml` et `bin/latex-compile` (`LATEX_RUNTIME=local`, posé par
`agent.yml`) utilisent le TeX Live du cluster (2025) au lieu de l'image
`texlive-full`. Sur GitHub, rien ne change. Le runner lui-même est documenté dans
control-toolbox/occidata, `docs/gha-runner-config.md` § 9.

### Échéances des secrets

Tous les jetons de ce montage expirent, à des dates échelonnées — quatre rien
que pour les PAT. Le jour où l'un tombe, le symptôme est muet et trompeur :
échec de checkout du dépôt privé `agents`, ou 401 d'Albert au milieu d'un run.
Rien ne dit « jeton expiré ».

`secrets-expiry.yml` (hebdomadaire) relit `config/secrets-expiry.txt` et ouvre
une issue dès qu'une échéance passe sous 30 jours, est dépassée, ou n'est pas
renseignée. **Après chaque rotation, mettre ce fichier à jour** : GitHub
n'expose pas l'échéance d'un PAT par l'API, les dates y sont saisies à la main
et le fichier ment dès qu'on l'oublie.

Ce workflow n'utilise que `github.token` et ne lit aucun des secrets qu'il
surveille : il ne peut donc pas tomber en panne pour la raison même qu'il
surveille. En contrepartie il suit des **dates**, il ne teste pas la validité
des clés — un secret ne se teste que depuis le dépôt qui le détient, ce qui
demanderait un job dans chacun des trois cours.

**Recoupement automatique côté Albert.** Contrairement à GitHub, Albert expose
l'échéance : `GET /v1/keys/{id}` renvoie un champ `expires` (timestamp Unix,
`null` si la clé n'expire jamais). C'est pourquoi la dernière colonne du
fichier porte l'identifiant numérique de la clé — `albert-api-key-automatique
(#50717)`. Si le secret **facultatif** `ALBERT_API_KEY` est posé sur
`ocourses/agents`, le job compare chaque date saisie à la date réelle, signale
les écarts, et **calcule l'alerte sur la date d'Albert** : une date saisie trop
optimiste ne peut donc plus masquer une échéance imminente. Sans ce secret,
tout fonctionne à l'identique sur les seules dates du fichier.

Le script ne journalise jamais la réponse d'Albert : `GET /v1/keys/{id}`
renvoie aussi un champ `value` qui est **la clé en clair**. Seul `expires` en
est extrait.

Rappel : chaque cours a ses propres `ALBERT_API_KEY` et `AGENTS_READ_TOKEN`
(valeurs distinctes sous des noms identiques). Il n'y a pas de rotation
groupée possible, et c'est voulu — une clé compromise sur un cours n'expose
pas les autres.

## Tests

```bash
python3 -m unittest discover -s tests          # les scripts, sans réseau ni jeton
shellcheck -S warning scripts/*.sh scripts/*/*.sh bin/*
actionlint                                     # les workflows
```

Les trois tournent en CI (`.github/workflows/tests.yml`) sur chaque PR. Les tests
lancent les scripts comme un workflow, dans un dossier temporaire, avec un faux
`gh` en tête du `PATH` (`tests/faux/gh`) : il répond à partir d'un état JSON
(issues, labels, réponses de l'API) et note chaque appel, pour vérifier ce que le
script a fait et ce qu'il n'a pas fait. `tests/faux/curl` tient le rôle de l'API
Albert. Sous macOS, `gdate` (coreutils) remplace le `date` de BSD : les scripts
emploient `date -d` de GNU, comme sur les runners Ubuntu.

Toute modification d'un script vient avec ses tests, dans la même PR, et la
correction d'un bug avec un test qui échouait avant elle (règle « Tests »
d'[`ocots/agent-rules`](https://github.com/ocots/agent-rules)). Sont couverts :
`lib/template-scan.sh`, `checkers/versions.sh` et `check-secrets-expiry.sh`. Restent à couvrir :
`scaffold.sh`, `finalize.sh`,
`run-opencode.sh`, `nettoyer-pr.sh`, `controle-tri.sh`,
`checkers/template-migration.sh` et `checkers/conventions.sh`.

## Licence

[MIT](LICENSE).
