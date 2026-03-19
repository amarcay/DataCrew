#!/usr/bin/env python
import os
import sys
import json

# Add src to path
sys.path.insert(0, 'src')

# Load environment variables
from dotenv import load_dotenv
load_dotenv()

import openpyxl


def load_excel_data(file_path, max_rows=50):
    """Load Excel file and convert to list of dictionaries."""
    wb = openpyxl.load_workbook(file_path)
    sheet = wb.active

    headers = [cell.value for cell in sheet[1]]
    data = []
    total_rows = 0

    for row in sheet.iter_rows(min_row=2, values_only=True):
        row_dict = {}
        for i, value in enumerate(row):
            if i < len(headers):
                row_dict[headers[i]] = value
        if any(v is not None for v in row_dict.values()):
            total_rows += 1
            if len(data) < max_rows:
                data.append(row_dict)

    return data, headers, total_rows


def run():
    """Run the async crew on the Excel file."""
    excel_path = "/Users/alphonsemarcay/Documents/AI/DataCrew/data/output.xlsx"

    # Set the global input Excel path for the ReportGeneratorTool
    from excel_data_analysis_reporting_crew.tools.report_generator import set_input_excel_path
    set_input_excel_path(excel_path)

    # Load Excel data
    data, headers, total_rows = load_excel_data(excel_path, max_rows=20)

    print(f"Loaded {len(data)} rows (sample from {total_rows} total) from {excel_path}")
    print(f"Columns: {headers}")
    print("\nSample data (first 2 rows):")
    for row in data[:2]:
        print(row)

    # Prepare inputs for the crew
    inputs = {
        'dataset_name': f'Dataset (output.xlsx) - {total_rows} rows total, sample of {len(data)} rows',
        'excel_data': json.dumps(data),
        'column_names': json.dumps(headers),
        'row_count': total_rows,
        'sample_size': len(data),
        'column_count': len(headers)
    }

    print("\n" + "=" * 60)
    print("Starting CrewAI Analysis (ASYNC mode)...")
    print("=" * 60 + "\n")

    from excel_data_analysis_reporting_crew.crew import ExcelDataAnalysisReportingCrewAsync
    crew_instance = ExcelDataAnalysisReportingCrewAsync()
    result = crew_instance.crew().kickoff(inputs=inputs)

    print("\n" + "=" * 60)
    print("FINAL RESULT")
    print("=" * 60)
    print(result)

    return result


if __name__ == "__main__":
    run()
