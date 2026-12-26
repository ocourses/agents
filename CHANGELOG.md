<!-- LTeX: language=fr-FR -->

# Journal des versions

Format : une section par version, la plus récente en haut. La section
« Non publié » reçoit les changements au fil des PR ; elle devient
`## vX.Y.Z — AAAA-MM-JJ` dans la PR de version, dont la fusion publie la version.

---

## v0.1.0 — 2026-12-26

Première version. Un cours remplace `@main` par `@v0.1.0` dans ses appels à `check.yml` et à `latex-pr.yml` ; il n'a rien d'autre à changer.

### Versionné

- **Surveillance des versions** (`check.yml`, détecteur `versions`) : une issue par sous-module en retard sur la dernière version de son dépôt.
- **Compilation LaTeX des PR** (`latex-pr.yml`).

### Modifié

- **`check.yml`** exécute les scripts du commit appelé par `uses:`, et non plus ceux de `main` : épingler le workflow épingle aussi ses scripts. L'entrée `agents_ref` reste possible pour en choisir d'autres.

### Déprécié

- **La file d'agents** : `agent.yml`, `nettoyer.yml`, `queue.yml`, les rôles, et les détecteurs `template-migration` et `conventions`. Ils sont encore là pour les cours qui les appellent, et seront retirés dans une version suivante. Le tag `archive/file-agents` garde leur état complet.
