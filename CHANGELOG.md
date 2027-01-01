<!-- LTeX: language=fr-FR -->

# Journal des versions

Format : une section par version, la plus récente en haut. La section
« Non publié » reçoit les changements au fil des PR ; elle devient
`## vX.Y.Z — AAAA-MM-JJ` dans la PR de version, dont la fusion publie la version.

---

## v0.2.0 — 2027-01-01

### Retiré

- **La file d'attente** : `queue.yml`, `scripts/queue-next.sh`, `scripts/claim-issue.sh`, `scripts/lib/next-task.sh`, `scripts/lib/rescan-migration.sh`, `config/course-repos.txt` et `LOCAL-QUEUE.md`. Plus aucun agent ne se lance tout seul ; les workflows que les cours appellent ne changent pas, et se lancent à la main. Le secret `AGENTS_DISPATCH_TOKEN` ne sert plus. Le tag `archive/file-agents` garde l'ancien état.

### Modifié

- **Documentation** : le `README.md` ne garde que le mode d'emploi (470 lignes avant, 288 maintenant). Le fonctionnement interne va dans `ARCHITECTURE.md` (séquence d'un run, compilation LaTeX, tests), le détail des détecteurs dans `docs/detecteurs.md`, le modèle, le runner et les échéances des secrets dans `docs/exploitation.md`. Rien n'est supprimé, seulement déplacé. Pour #49.

### Corrigé

- **Détecteur `versions`** : à blanc (`DRY_RUN=1`), le numéro de l'issue à mettre à jour s'affichait deux fois.

## v0.1.0 — 2026-12-26

Première version. Un cours remplace `@main` par `@v0.1.0` dans ses appels à `check.yml` et à `latex-pr.yml` ; il n'a rien d'autre à changer.

### Versionné

- **Surveillance des versions** (`check.yml`, détecteur `versions`) : une issue par sous-module en retard sur la dernière version de son dépôt.
- **Compilation LaTeX des PR** (`latex-pr.yml`).

### Modifié

- **`check.yml`** exécute les scripts du commit appelé par `uses:`, et non plus ceux de `main` : épingler le workflow épingle aussi ses scripts. L'entrée `agents_ref` reste possible pour en choisir d'autres.

### Déprécié

- **La file d'agents** : `agent.yml`, `nettoyer.yml`, `queue.yml`, les rôles, et les détecteurs `template-migration` et `conventions`. Ils sont encore là pour les cours qui les appellent, et seront retirés dans une version suivante. Le tag `archive/file-agents` garde leur état complet.
