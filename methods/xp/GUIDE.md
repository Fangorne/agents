# Guide d'utilisation — Système XP Multi-Agents

## Vue d'ensemble

Ce système reproduit le workflow **Extreme Programming** avec des agents IA spécialisés. Chaque agent a un rôle unique et ne déborde jamais sur celui des autres. Toi, tu restes le **pair partner** — tu approuves, tu corriges, tu prends le clavier quand tu veux.

```
xp-init          → poser les fondations (une seule fois par projet)
xp-design        → concevoir l'interface (si le projet a un front)
xp              → développer feature par feature (en boucle)
```

---

## Étape 1 — Créer la constitution

> **Quand ?** Une seule fois, au tout début du projet.

Lance `xp-init` à la racine de ton repo.

L'agent scanne silencieusement ton projet (extensions, package.json, config linter…) puis t'interviewe en 17 questions réparties en 6 blocs :

| Bloc | Ce qu'il couvre |
|------|----------------|
| Identité | Objectif du projet, public cible |
| Stack | Langage, frameworks, dépendances interdites |
| Tests | Framework, conventions, niveau de couverture |
| Qualité | Type checker, linter, nommage |
| Architecture | Organisation des fichiers, règles, gestion des erreurs |
| Workflow | Conventions de commits, actions interdites aux agents |

**Résultat :** `/CONSTITUTION.md` à la racine du repo.

Ce fichier est la **source de vérité absolue** de tous les agents. Chaque agent le lit avant d'agir. Si un plan contredit la constitution, l'agent te le signale avant de procéder.

> 💡 Tu peux mettre à jour la constitution à tout moment en relançant `xp-init` et en choisissant "Mettre à jour".

---

## Étape 2a — Créer des tâches design (si ton projet a un front)

> **Quand ?** Avant de coder la moindre ligne d'interface.

Lance `xp-design`. L'orchestrateur enchaîne 6 agents spécialisés :

```
Brief → Sitemap + Contenu → Tokens → Maquettes → Revue → Handoff
```

**Ce que tu obtiens en sortie :**

| Fichier | Contenu |
|---------|---------|
| `specs/design/Brief.md` | Objectif, audience, ton, contraintes |
| `specs/design/Sitemap.md` | Arborescence des pages et routes |
| `specs/design/ContentPlan.md` | Sections et blocs de contenu par page |
| `specs/design/tokens.css` | Variables CSS — couleurs, typo, espacement, animations |
| `specs/design/tokens.js` | Export TypeScript pour React/Vue |
| `specs/design/Charte.md` | Documentation humaine de la charte |
| `specs/design/wireframe-*.html` | Une maquette HTML légère par page |
| `specs/design/ReviewReport.md` | Rapport WCAG, responsive, cohérence tokens |
| `specs/design/HandoffSpec.md` | Specs composants prêtes à coder |

À la fin, des tâches `TASK-D001`, `TASK-D002`… sont automatiquement ajoutées à `specs/tasks.md`, une par composant et une par page, dans le bon ordre de dépendances.

La constitution est également mise à jour avec les chemins des fichiers de tokens — tous les agents `xp` qui suivront connaîtront la charte graphique.

---

## Étape 2b — Créer des tâches fonctionnelles (logique métier)

> **Quand ?** Pour toute feature sans composant UI, ou en parallèle du design.

Il n'y a pas d'agent dédié à la création de tâches pures — tu les ajoutes directement dans `specs/tasks.md` :

```markdown
| TASK-001 | nom-de-la-feature | TODO | 2025-01-15 | 2025-01-15 |
```

Puis crée le fichier spec correspondant dans `specs/YYYY-MM-DD/nom-de-la-feature.md` avec les sections : Context, Objective, Micro Tasks, Acceptance Criteria, Test Strategy.

> 💡 Tu peux aussi lancer `xp` directement avec une description de feature — le Planner créera la spec pour toi.

---

## Étape 3 — Développer une tâche avec xp

> **Quand ?** Pour chaque tâche dans `specs/tasks.md`.

Lance `xp` en précisant la tâche. L'orchestrateur te demande d'abord ton **niveau de contrôle** :

| Mode | Comportement |
|------|-------------|
| 🤖 **AUTO** | Les agents enchaînent sans pause. Tu peux interrompre à tout moment. |
| 👁 **SUPERVISED** | Pause après chaque phase — tu approuves ou tu corriges. Mode recommandé. |
| 🕹 **MANUAL** | Pause après chaque action — tu valides fichier par fichier, test par test. |

**Le workflow enchaîne 5 phases :**

```
Planner  →  Tester Red  →  Coder  →  Reviewer  →  Tester Green  →  Refactorer
(spec)      (tests ❌)     (code)    (revue)       (tests ✅)       (cleanup)
```

À chaque pause, tu as toujours ces options :

| Signal | Ce que ça fait |
|--------|---------------|
| `✅ Approuve` | Passe à la phase suivante |
| `✏️ <tes instructions>` | L'agent reprend avec tes retours |
| `🖊 done` | Tu as édité les fichiers toi-même — l'agent relit et continue |
| `⏭ skip` | Saute cette phase |
| `🔁 redo` | Recommence la phase depuis zéro |
| `🛑 stop` | Ferme la tâche (statut INTERRUPTED) |

Ces signaux fonctionnent **à tout moment**, même en mode AUTO, même en plein milieu d'une phase.

---

## Détection automatique du contexte design

Quand tu lances `xp` sur une tâche de type composant (`TASK-D001`, `TASK-D002`…), l'orchestrateur détecte automatiquement la présence du HandoffSpec et bascule en mode design :

- Le **Planner** lit le HandoffSpec comme source primaire (props, états, responsive, a11y)
- Le **Coder** reçoit les règles design comme contraintes dures (zéro valeur hex hardcodée, tokens obligatoires)
- Le **Reviewer** ajoute 3 audits spécifiques : conformité tokens, conformité HandoffSpec, accessibilité

Tu n'as rien à faire — la détection est transparente.

---

## Arborescence typique d'un projet

```
/
├── CONSTITUTION.md              ← source de vérité globale
├── specs/
│   ├── tasks.md                 ← registre de toutes les tâches
│   ├── design/
│   │   ├── Brief.md
│   │   ├── Sitemap.md
│   │   ├── ContentPlan.md
│   │   ├── tokens.css
│   │   ├── tokens.js
│   │   ├── Charte.md
│   │   ├── wireframe-home.html
│   │   ├── ReviewReport.md
│   │   └── HandoffSpec.md
│   └── 2025-01-15/
│       ├── component-button.md
│       └── page-home.md
└── src/
    └── ...votre code...
```

---

## Ordre de lancement recommandé

```
1. xp-init          → constitution
2. xp-design        → si projet avec front (optionnel sinon)
3. xp (TASK-D001)   → composants simples en premier
4. xp (TASK-D002)   → composants complexes ensuite
5. xp (TASK-D00N)   → pages en dernier (assemblent les composants)
6. xp (TASK-001)    → features fonctionnelles en parallèle ou après
```

> Les tâches `TASK-D*` créées par `xp-design` sont déjà dans le bon ordre — composants simples (Button, Card) avant les complexes (NavBar), avant les pages.
