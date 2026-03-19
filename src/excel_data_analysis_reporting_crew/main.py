#!/usr/bin/env python
import sys
from excel_data_analysis_reporting_crew.crew import ExcelDataAnalysisReportingCrewAsync


def run():
    """
    Run the crew with async parallel chart generation.
    """
    inputs = {
        'dataset_name': 'sample_value',
        'user_context': 'Aucun contexte specifique fourni. Realiser une analyse exploratoire generale.',
        'excel_data': '[]',
        'column_names': '[]',
    }
    ExcelDataAnalysisReportingCrewAsync().crew().kickoff(inputs=inputs)


def train():
    """
    Train the crew for a given number of iterations.
    """
    inputs = {
        'dataset_name': 'sample_value',
        'user_context': 'Aucun contexte specifique fourni. Realiser une analyse exploratoire generale.',
        'excel_data': '[]',
        'column_names': '[]',
    }
    try:
        ExcelDataAnalysisReportingCrewAsync().crew().train(
            n_iterations=int(sys.argv[1]), filename=sys.argv[2], inputs=inputs
        )
    except Exception as e:
        raise Exception(f"An error occurred while training the crew: {e}")


def replay():
    """
    Replay the crew execution from a specific task.
    """
    try:
        ExcelDataAnalysisReportingCrewAsync().crew().replay(task_id=sys.argv[1])
    except Exception as e:
        raise Exception(f"An error occurred while replaying the crew: {e}")


def test():
    """
    Test the crew execution and returns the results.
    """
    inputs = {
        'dataset_name': 'sample_value',
        'user_context': 'Aucun contexte specifique fourni. Realiser une analyse exploratoire generale.',
        'excel_data': '[]',
        'column_names': '[]',
    }
    try:
        ExcelDataAnalysisReportingCrewAsync().crew().test(
            n_iterations=int(sys.argv[1]), openai_model_name=sys.argv[2], inputs=inputs
        )
    except Exception as e:
        raise Exception(f"An error occurred while testing the crew: {e}")
