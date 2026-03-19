"""
Crew with async sub-tasks for parallel chart generation.
"""
from crewai import LLM, Agent, Crew, Process, Task
from crewai.project import CrewBase, agent, crew, task

from excel_data_analysis_reporting_crew.tools.statistical_data_analyzer import StatisticalDataAnalyzer
from excel_data_analysis_reporting_crew.tools.chart_generator import ChartGeneratorTool
from excel_data_analysis_reporting_crew.tools.report_generator import ReportGeneratorTool


@CrewBase
class ExcelDataAnalysisReportingCrewAsync:
    """
    Excel Data Analysis Crew with async chart generation.

    This crew uses async_execution for chart generation tasks to run them in parallel,
    improving overall execution time.
    """

    def _get_llm(self):
        """Get the configured LLM."""
        return LLM(
            model="openai/gpt-4.1-mini",
            temperature=0.7,
        )

    # ==================== AGENTS ====================

    @agent
    def data_analysis_strategist(self) -> Agent:
        """Agent for planning analysis strategy."""
        return Agent(
            role="Stratège en Analyse de Données",
            goal="Analyser la structure et le contenu des jeux de données Excel/CSV en tenant compte du contexte et des objectifs de l'utilisateur afin de déterminer les analyses les plus pertinentes.",
            backstory="Expert chevronné en stratégie data avec une compréhension approfondie de la business intelligence et de l'analytique. Votre force principale est votre capacité à écouter les besoins de l'utilisateur et à adapter votre stratégie d'analyse en conséquence.",
            tools=[],
            allow_delegation=False,
            max_iter=25,
            llm=self._get_llm(),
        )

    @agent
    def data_analyst(self) -> Agent:
        """Agent for statistical analysis."""
        return Agent(
            role="Analyste de Données",
            goal="Exécuter des analyses statistiques complètes, identifier les tendances et extraire des insights significatifs.",
            backstory="Analyste de données compétent avec une expertise en analyse statistique, data mining et reconnaissance de patterns.",
            tools=[StatisticalDataAnalyzer()],
            allow_delegation=False,
            max_iter=25,
            llm=self._get_llm(),
        )

    @agent
    def chart_specialist_metrics(self) -> Agent:
        """Specialized agent for metrics charts."""
        return Agent(
            role="Spécialiste Graphiques Métriques",
            goal="Créer des graphiques de métriques et KPIs clairs et professionnels",
            backstory="Expert en visualisation de données spécialisé dans les graphiques de métriques et indicateurs de performance.",
            tools=[ChartGeneratorTool()],
            allow_delegation=False,
            max_iter=10,
            llm=self._get_llm(),
        )

    @agent
    def chart_specialist_distribution(self) -> Agent:
        """Specialized agent for distribution charts."""
        return Agent(
            role="Spécialiste Graphiques Distribution",
            goal="Créer des graphiques de distribution et répartition des données",
            backstory="Expert en visualisation de données spécialisé dans les histogrammes, camemberts et graphiques de distribution.",
            tools=[ChartGeneratorTool()],
            allow_delegation=False,
            max_iter=10,
            llm=self._get_llm(),
        )

    @agent
    def chart_specialist_trends(self) -> Agent:
        """Specialized agent for trend charts."""
        return Agent(
            role="Spécialiste Graphiques Tendances",
            goal="Créer des graphiques de tendances et évolutions temporelles",
            backstory="Expert en visualisation de données spécialisé dans les graphiques linéaires et d'évolution.",
            tools=[ChartGeneratorTool()],
            allow_delegation=False,
            max_iter=10,
            llm=self._get_llm(),
        )

    @agent
    def data_reporting_and_visualization_specialist(self) -> Agent:
        """Agent for assembling the final report."""
        return Agent(
            role="Spécialiste en Reporting et Visualisation de Données",
            goal="Transformer les résultats analytiques en rapports professionnels Excel avec des graphiques et des explications claires.",
            backstory="Expert en visualisation de données et reporting qui se spécialise dans le fait de rendre les insights complexes accessibles et actionnables. Vous avez un sens aigu du design et comprenez comment présenter les données de manière à raconter des histoires convaincantes.",
            tools=[ReportGeneratorTool()],
            allow_delegation=False,
            max_iter=25,
            llm=self._get_llm(),
        )

    # ==================== TASKS ====================

    @task
    def data_strategy_planning(self) -> Task:
        """Task for planning analysis strategy."""
        return Task(
            config=self.tasks_config["data_strategy_planning"],
            markdown=False,
        )

    @task
    def statistical_analysis_execution(self) -> Task:
        """Task for executing statistical analysis."""
        return Task(
            config=self.tasks_config["statistical_analysis_execution"],
            markdown=False,
        )

    @task
    def generate_metrics_charts(self) -> Task:
        """
        Async task: Generate metrics and KPI charts.
        Runs in parallel with other chart tasks.
        """
        return Task(
            description="""
            Créer des graphiques de métriques clés à partir des résultats d'analyse statistique.

            A partir des données d'analyse, identifier les métriques numériques importantes et créer:
            1. Un graphique en colonnes pour les statistiques de base (moyenne, médiane, etc.)
            2. Un graphique en barres pour comparer les métriques entre variables

            Utiliser l'outil "Chart Generator" avec:
            - chart_type: "column" ou "bar"
            - data: Les données des métriques au format {"metrique": [...], "valeur": [...]}
            - title: Titre descriptif du graphique

            Retourner les spécifications des graphiques créés au format JSON.
            """,
            expected_output="Spécifications JSON des graphiques de métriques créés avec leurs chemins de fichiers Excel.",
            agent=self.chart_specialist_metrics(),
            async_execution=True,  # Run in parallel
            context=[self.statistical_analysis_execution()],
        )

    @task
    def generate_distribution_charts(self) -> Task:
        """
        Async task: Generate distribution charts.
        Runs in parallel with other chart tasks.
        """
        return Task(
            description="""
            Créer des graphiques de distribution à partir des résultats d'analyse statistique.

            A partir des données d'analyse, créer:
            1. Un graphique circulaire (pie) pour la répartition des catégories si applicable
            2. Un graphique en colonnes pour la distribution des valeurs

            Utiliser l'outil "Chart Generator" avec:
            - chart_type: "pie" ou "column"
            - data: Les données de distribution au format {"categorie": [...], "nombre": [...]}
            - title: Titre descriptif du graphique

            Retourner les spécifications des graphiques créés au format JSON.
            """,
            expected_output="Spécifications JSON des graphiques de distribution créés avec leurs chemins de fichiers Excel.",
            agent=self.chart_specialist_distribution(),
            async_execution=True,  # Run in parallel
            context=[self.statistical_analysis_execution()],
        )

    @task
    def generate_trend_charts(self) -> Task:
        """
        Async task: Generate trend charts.
        Runs in parallel with other chart tasks.
        """
        return Task(
            description="""
            Créer des graphiques de tendances à partir des résultats d'analyse statistique.

            A partir des données d'analyse (trend_analysis), créer:
            1. Un graphique en lignes pour visualiser les tendances
            2. Un graphique aire (area) si pertinent pour les évolutions cumulatives

            Utiliser l'outil "Chart Generator" avec:
            - chart_type: "line" ou "area"
            - data: Les données de tendance au format approprié
            - title: Titre descriptif du graphique

            Si aucune donnée de tendance n'est disponible, créer un graphique simple
            montrant l'évolution des valeurs.

            Retourner les spécifications des graphiques créés au format JSON.
            """,
            expected_output="Spécifications JSON des graphiques de tendances créés avec leurs chemins de fichiers Excel.",
            agent=self.chart_specialist_trends(),
            async_execution=True,  # Run in parallel
            context=[self.statistical_analysis_execution()],
        )

    @task
    def assemble_final_report(self) -> Task:
        """
        Final task: Assemble all charts and data into the report.
        Waits for all async chart tasks to complete via context.
        """
        return Task(
            description="""
            Assembler le rapport Excel final en utilisant les résultats de l'analyse
            et tous les graphiques générés par les sous-agents.

            ETAPES:
            1. Collecter les résultats des tâches de génération de graphiques (métriques,
               distribution, tendances)
            2. Extraire les spécifications de graphiques de chaque résultat
            3. Utiliser l'outil "report_generator" pour créer le rapport final avec:
               - analysis_results: Les résultats de l'analyse statistique
               - charts: La liste combinée de tous les graphiques des sous-agents
               - report_title: "{dataset_name} - Rapport d'Analyse"
               - dataset_info: Informations du dataset

            Le rapport final doit contenir toutes les feuilles standard plus les
            graphiques générés en parallèle.
            """,
            expected_output="Chemin vers le fichier Excel du rapport final contenant tous les graphiques.",
            agent=self.data_reporting_and_visualization_specialist(),
            context=[
                self.data_strategy_planning(),
                self.statistical_analysis_execution(),
                self.generate_metrics_charts(),
                self.generate_distribution_charts(),
                self.generate_trend_charts(),
            ],
        )

    # ==================== CREW ====================

    @crew
    def crew(self) -> Crew:
        """Creates the async Excel Data Analysis crew."""
        return Crew(
            agents=self.agents,  # type: ignore[attr-defined]
            tasks=self.tasks,  # type: ignore[attr-defined]
            process=Process.sequential,
            verbose=True,
            chat_llm=LLM(model="openai/gpt-4.1"),
        )
