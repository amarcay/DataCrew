# DataCrew — Analyse Excel IA multi-agents

> Système d'analyse automatisée de données Excel propulsé par CrewAI. Chargez un fichier, validez la stratégie d'analyse, et obtenez en retour votre fichier enrichi avec 5 feuilles d'analyse professionnelle et des graphiques natifs Excel interactifs.

---

## Aperçu

![Interface Streamlit](assets/screenshots/streamlit_home.png)

---

## Fonctionnalités

- **Multi-agents spécialisés** — 6 agents CrewAI avec des rôles distincts (stratège, analyste, graphistes ×3, reporter)
- **Génération parallèle de graphiques** — 3 agents chart lancés en async simultanément
- **Human-in-the-Loop (HITL)** — Validation interactive de la stratégie d'analyse avant exécution
- **Graphiques natifs Excel** — PieChart, BarChart, LineChart openpyxl (100% interactifs dans Excel)
- **Enrichissement non-destructif** — Les feuilles originales sont conservées, les feuilles d'analyse sont ajoutées
- **Interface web Streamlit** — Upload, aperçu, lancement, téléchargement
- **Confidentialité des données** — Traitement local, seul un échantillon est transmis aux LLMs

---

## Interface Streamlit

### Page principale — Upload et aperçu des données

![Streamlit — Aperçu complet](assets/screenshots/streamlit_full.png)

L'interface se déroule en 3 étapes :

| Étape | Description |
|-------|-------------|
| **1. Chargez votre fichier** | Upload `.xlsx` / `.xls` jusqu'à 200 MB |
| **2. Aperçu des données** | Statistiques rapides (lignes, colonnes) + tableau des premières lignes |
| **3. Configurer et lancer** | Contexte optionnel + bouton de lancement |

La barre latérale affiche la **pipeline d'analyse** avec les 4 étapes clés et permet de régler le nombre de lignes max à analyser (10–100, défaut 50).

---

## Rapport Excel généré

Le fichier original est enrichi avec **5 nouvelles feuilles** nommées en français.
Le fichier de sortie est sauvegardé sous `{nom_original}_analysé.xlsx`.

### Feuille 1 — Résumé Exécutif

![Excel — Resume Executif](assets/screenshots/excel_resume_executif.png)

- Bandeau titre avec date de génération
- **4 KPIs** : Enregistrements · Variables · Colonnes numériques · Insights générés
- Tableau synthèse du dataset (source, lignes, colonnes)
- Résumé exécutif narratif généré par l'IA

### Feuille 2 — Analyse Statistique

![Excel — Analyse Statistique](assets/screenshots/excel_analyse_statistique.png)

- **Métriques de performance** : mean, median, std, min, max, Q1, Q3, count par variable numérique
- Résumé du dataset (lignes, colonnes, répartition num/catégorique)
- **Analyse des corrélations** : table des paires significatives avec interprétation stylisée (positive / négative / faible)
- BarChart natif Excel des métriques clés

### Feuille 3 — Insights Clés

![Excel — Insights Cles](assets/screenshots/excel_insights_cles.png)

- Liste numérotée des **insights principaux** identifiés par l'agent analyste
- Section **Conclusions Clés** avec recommandations condensées
- Badges colorés pour chaque insight (#1, #2, #3…)

### Feuille 4 — Graphiques

![Excel — Graphiques](assets/screenshots/excel_graphiques.png)

Feuille dédiée aux visualisations générées par les 3 agents graphistes (parallèle) :
- **PieCharts** — Distributions catégorielles (top 8 catégories)
- **BarCharts** — Statistiques par colonne (mean, median, std)
- **LineCharts** — Tendances et évolutions temporelles
- **Graphiques Min/Max** — Plages de valeurs par variable
- Tableaux de données associés à chaque graphique

> Tous les graphiques sont des **objets Excel natifs** (pas des images) — filtres, zoom, couleurs modifiables directement dans Excel.

### Feuille 5 — Recommandations

![Excel — Recommandations](assets/screenshots/excel_recommandations.png)

- **Actions Recommandées** avec 3 niveaux de priorité : Rouge Haute · Jaune Moyenne · Vert Standard
- Impact estimé par action (Élevé / Moyen / Standard)
- **Recommandations Générales** structurées par catégorie (Qualité des données, Plan d'action, Suivi, Documentation, Validation)

---

## Architecture

### Flux de données

```
Fichier Excel
     │
     ▼
Streamlit App ──► Aperçu (50 lignes max) ──► Contexte utilisateur
     │
     ▼
┌─────────────────────────────────────────────────────┐
│                    CrewAI Pipeline                   │
│                                                      │
│  1. data_strategy_planning  ◄── [HITL: Validation]  │
│          │                                           │
│  2. statistical_analysis_execution                   │
│          │                                           │
│  3a. generate_metrics_charts    ┐                    │
│  3b. generate_distribution_charts ├─ Async parallèle │
│  3c. generate_trend_charts      ┘                    │
│          │                                           │
│  4. assemble_final_report                            │
└─────────────────────────────────────────────────────┘
     │
     ▼
{nom}_analysé.xlsx  (original + 5 nouvelles feuilles)
```

### Agents

| Agent | Rôle | LLM |
|-------|------|-----|
| `data_analysis_strategist` | Analyse la structure, propose un plan d'analyse | gpt-4.1-mini |
| `data_analyst` | Exécute l'analyse statistique complète | gpt-4.1-mini |
| `chart_specialist_metrics` | Génère les specs graphiques métriques | gpt-4.1-mini |
| `chart_specialist_distribution` | Génère les specs graphiques distributions | gpt-4.1-mini |
| `chart_specialist_trends` | Génère les specs graphiques tendances | gpt-4.1-mini |
| `data_reporting_and_visualization_specialist` | Assemble le rapport Excel final | gpt-4.1 |

### Outils (Tools)

| Outil | Fichier | Description |
|-------|---------|-------------|
| `StatisticalDataAnalyzer` | `tools/statistical_data_analyzer.py` | Stats descriptives, corrélations, outliers (IQR), tendances (régression linéaire), skewness/kurtosis |
| `ChartGeneratorTool` | `tools/chart_generator.py` | Retourne des **spécifications JSON** de graphiques (ne crée pas de fichiers) |
| `ReportGeneratorTool` | `tools/report_generator.py` | Enrichit le fichier Excel original avec 5 feuilles stylisées et des graphiques natifs |

### Mécanisme HITL (Human-in-the-Loop)

Après la tâche de planification, CrewAI s'arrête pour demander validation humaine. Le flux dans Streamlit :

```
CrewAI (thread background)
  │  task: data_strategy_planning (human_input: true)
  │  ──► appelle input()  ──► bloqué sur Event
  │
Streamlit (thread principal)
  │  détecte l'attente
  │  affiche le plan d'analyse
  │  ──► 2 onglets : "Approuver" / "Demander des modifications"
  │
  └──► user.submit()  ──► débloque le thread CrewAI
```

---

## Installation

### Prérequis

- Python 3.10–3.13
- [`uv`](https://docs.astral.sh/uv/) (gestionnaire de paquets)
- Clé API OpenAI

### Étapes

```bash
# 1. Cloner le repo
git clone <url-du-repo>
cd DataCrew

# 2. Installer les dépendances
uv sync

# 3. Configurer l'environnement
echo "OPENAI_API_KEY=sk-proj-..." > .env
```

---

## Utilisation

### Interface web (recommandé)

```bash
uv run python src/app/streamlit_app.py
```

Puis ouvrir [http://localhost:8501](http://localhost:8501) dans votre navigateur.

**Workflow :**
1. Uploadez votre fichier Excel (`.xlsx` ou `.xls`)
2. Vérifiez l'aperçu des données (lignes, colonnes, premières valeurs)
3. Ajoutez un contexte optionnel (ex : _"Analyser les ventes par région, identifier les tendances saisonnières"_)
4. Cliquez **Lancer l'analyse**
5. Validez ou modifiez la stratégie proposée par l'agent stratège (HITL)
6. Attendez la génération (~2–5 min selon la taille des données)
7. Téléchargez le fichier `_analysé.xlsx`

### Ligne de commande (CLI)

```bash
uv run excel_data_analysis_reporting_crew
```

### Autres commandes

```bash
# Entraîner le crew (n itérations)
uv run train

# Rejouer depuis une tâche spécifique
uv run replay

# Tests
uv run test
```

---

## Structure du projet

```
DataCrew/
├── src/
│   ├── app/
│   │   ├── streamlit_app.py          # Interface web Streamlit
│   │   └── run_crew.py               # Point d'entrée CLI
│   └── excel_data_analysis_reporting_crew/
│       ├── crew.py                   # Orchestration CrewAI (async)
│       ├── main.py                   # Fonctions run/train/replay/test
│       ├── config/
│       │   ├── agents.yaml           # Définitions des agents
│       │   └── tasks.yaml            # Définitions des tâches
│       └── tools/
│           ├── statistical_data_analyzer.py
│           ├── chart_generator.py
│           └── report_generator.py
├── data/                             # Fichiers Excel d'exemple
├── reports/                          # Rapports générés (CLI)
├── assets/
│   └── screenshots/                  # Captures d'écran
├── pyproject.toml
├── uv.lock
└── .env
```

---

## Dépendances principales

| Package | Version | Usage |
|---------|---------|-------|
| `crewai[litellm,tools]` | 1.8.0 | Orchestration multi-agents |
| `openpyxl` | ≥3.1.2 | Génération de graphiques Excel natifs |
| `pandas` | ≥2.0.0 | Manipulation des données |
| `streamlit` | ≥1.31.0 | Interface web |
| `python-dotenv` | ≥1.0.0 | Gestion des variables d'environnement |
| `matplotlib` | ≥3.10.8 | Visualisations (usage interne) |
| `seaborn` | ≥0.13.2 | Statistiques visuelles |

---

## Personnalisation

### Modifier les agents

Éditez `src/excel_data_analysis_reporting_crew/config/agents.yaml` pour ajuster les rôles, objectifs et backstories.

### Modifier les tâches

Éditez `src/excel_data_analysis_reporting_crew/config/tasks.yaml`. Pour désactiver le HITL :

```yaml
data_strategy_planning:
  human_input: false   # désactive la validation manuelle
```

### Changer le LLM

Dans `crew.py`, modifiez `llm` et `manager_llm` :

```python
llm = LLM(model="openai/gpt-4o", temperature=0.2)
```

### Ajuster la limite de lignes

Dans l'interface Streamlit : slider **Lignes max à analyser** (10–100).
Par défaut : **50 lignes** — suffisant pour la plupart des datasets tout en restant dans les limites de contexte des LLMs.

---

## Contraintes et limites

| Contrainte | Détail |
|------------|--------|
| **Données transmises aux LLMs** | Échantillon de 50 lignes max (configurable). L'analyse statistique complète est faite localement. |
| **Format inter-agents** | JSON (liste de dicts) |
| **Temps d'exécution** | ~2–5 min selon le modèle et la complexité du dataset |
| **Graphiques** | Dépend de la qualité des specs retournées par les agents. Données peu structurées = graphiques potentiellement vides. |
| **LLM requis** | OpenAI GPT-4.1 / GPT-4.1-mini (modifiable dans `crew.py`) |

---

## Licence

Ce projet est distribué sous licence **MIT**. Voir le fichier [LICENSE](LICENSE) pour le texte complet.

```
MIT License — Copyright (c) 2026 Alphonse Marcay
```
