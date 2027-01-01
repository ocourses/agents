# Détecteurs — fonctionnement

Le mode d'emploi des détecteurs est dans le [`README.md`](../README.md#détecteurs--ce-qui-nest-pas-encore-conforme). Ici, ce que chacun fait, et pourquoi.

## `versions`

**Les conventions d'un cours en LaTeX restent en version 2.** La version 3 est
écrite pour les cours en Quarto, que le détecteur reconnaît à leur sous-module
`ocots/doc-engine`. Un cours sans ce sous-module n'est signalé que s'il est en
retard sur la dernière `v2.Y.Z` ; la v3 ne lui est jamais proposée.

## `template-migration`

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

## `conventions`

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
réutilisable [`nettoyer.yml`](../.github/workflows/nettoyer.yml) :
[`scripts/nettoyer-pr.sh`](../scripts/nettoyer-pr.sh) corrige le fichier et
ouvre ou met à jour une PR Draft sur la branche déterministe
`ocots-lint/nettoyer/<fichier>` — **aucun modèle, aucun budget Albert**. Le
tri (`conventions-reviewer`) ne voit plus ces lignes.

**Ce détecteur n'affirme jamais qu'il y a une vraie infraction.** L'outil
le dit lui-même (`conventions/README.md`, § « Ce que l'outil ne fait
pas ») : il rate des choses, il signale parfois du correct, zéro trouvaille
ne certifie pas la conformité. Chaque candidat est donc explicitement
marqué comme non relu, et **le jugement est délégué à un agent**
(`conventions-reviewer`, voir [« Lancer un agent sur une issue »](../README.md#lancer-un-agent-sur-une-issue)) — jamais
transformé en verdict par ce seul script. Nécessite le sous-module
`conventions/` ; s'il est absent, le checker sort proprement sans rien
faire (`::warning::`).

## Effet de `.agents-ignore`

Le fichier `.agents-ignore` se pose dans le dépôt du cours ([`README.md`](../README.md#exclure-des-documents-agents-ignore)).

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

## Exemple complet d'un `check.yml` de cours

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
