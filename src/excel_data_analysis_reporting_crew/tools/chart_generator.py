from crewai.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Type, Dict, Any, List, Optional
import json


class ChartGeneratorInput(BaseModel):
    """Input schema for Chart Generator Tool."""
    data: Dict[str, List] = Field(
        ...,
        description="Dictionary containing the data with column names as keys and lists of values"
    )
    chart_type: str = Field(
        ...,
        description="Type of chart to generate: bar, line, scatter, pie, area, column"
    )
    title: str = Field(
        ...,
        description="Title for the chart"
    )
    x_column: Optional[str] = Field(
        None,
        description="Name of the column to use for x-axis/categories"
    )
    y_column: Optional[str] = Field(
        None,
        description="Name of the column to use for y-axis values"
    )
    description: Optional[str] = Field(
        None,
        description="Description of what the chart shows"
    )
    insights: Optional[List[str]] = Field(
        None,
        description="Key insights or observations from the chart"
    )


class ChartGeneratorTool(BaseTool):
    """Tool for generating chart specifications for Excel reports."""

    name: str = "Chart Generator"
    description: str = (
        "Generates chart specifications for Excel reports. "
        "Returns a JSON specification that can be used by the report generator "
        "to create native Excel charts. Supports: column, bar, line, pie, area, scatter charts. "
        "The chart will be created in the final Excel report by the report_generator tool."
    )
    args_schema: Type[BaseModel] = ChartGeneratorInput

    def _run(
        self,
        data: Dict[str, List],
        chart_type: str,
        title: str,
        x_column: Optional[str] = None,
        y_column: Optional[str] = None,
        description: Optional[str] = None,
        insights: Optional[List[str]] = None
    ) -> str:
        """Generate a chart specification (JSON) for the report generator."""
        try:
            # Validate chart type
            valid_types = ['bar', 'column', 'line', 'pie', 'area', 'scatter', 'horizontal_bar']
            chart_type_lower = chart_type.lower()
            if chart_type_lower not in valid_types:
                chart_type_lower = 'column'  # Default to column chart

            # Validate data
            if not data or not isinstance(data, dict):
                return json.dumps({
                    "status": "error",
                    "error": "Data must be a non-empty dictionary with column names as keys"
                })

            # Get column names
            columns = list(data.keys())
            if len(columns) < 1:
                return json.dumps({
                    "status": "error",
                    "error": "Data must have at least one column"
                })

            # Auto-detect x and y columns if not specified
            if not x_column and len(columns) >= 1:
                x_column = columns[0]
            if not y_column and len(columns) >= 2:
                y_column = columns[1]
            elif not y_column and len(columns) == 1:
                y_column = columns[0]

            # Build chart specification
            chart_spec = {
                "title": title,
                "chart_type": chart_type_lower,
                "data": data,
                "x_column": x_column,
                "y_column": y_column,
                "description": description or f"Graphique {chart_type_lower}: {title}",
                "insights": insights or []
            }

            result = {
                "status": "success",
                "chart_specification": chart_spec,
                "message": f"Chart specification '{title}' created successfully. "
                           f"This chart will be added to the final Excel report."
            }

            return json.dumps(result, indent=2, ensure_ascii=False)

        except Exception as e:
            return json.dumps({
                "status": "error",
                "error": f"Failed to generate chart specification: {str(e)}"
            }, indent=2)


def create_chart_spec(
    title: str,
    chart_type: str,
    data: Dict[str, List],
    x_column: Optional[str] = None,
    y_column: Optional[str] = None,
    description: Optional[str] = None,
    insights: Optional[List[str]] = None
) -> Dict[str, Any]:
    """
    Utility function to create a chart specification dictionary.
    Can be used directly by other tools or agents.

    Args:
        title: Chart title
        chart_type: Type of chart (column, bar, line, pie, area, scatter)
        data: Dictionary with column data
        x_column: Column name for x-axis
        y_column: Column name for y-axis
        description: Description of the chart
        insights: List of key insights

    Returns:
        Chart specification dictionary
    """
    columns = list(data.keys()) if data else []

    return {
        "title": title,
        "chart_type": chart_type.lower(),
        "data": data,
        "x_column": x_column or (columns[0] if columns else None),
        "y_column": y_column or (columns[1] if len(columns) > 1 else columns[0] if columns else None),
        "description": description or f"Graphique {chart_type}: {title}",
        "insights": insights or []
    }
