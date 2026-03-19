from crewai.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Type, Dict, Any, List, Optional
import json
import warnings
import pandas as pd
import numpy as np

# Import global accessors shared with ReportGeneratorTool
from excel_data_analysis_reporting_crew.tools.report_generator import set_analysis_results, get_input_excel_path

class StatisticalAnalysisInput(BaseModel):
    """Input schema for Statistical Data Analyzer Tool."""
    data: List[Dict[str, Any]] = Field(..., description="List of dictionaries representing rows of data")
    column_info: Optional[Dict[str, str]] = Field(None, description="Optional dictionary mapping column names to data types (numeric, categorical, datetime)")

class StatisticalDataAnalyzer(BaseTool):
    """Tool for comprehensive statistical analysis of structured data."""

    name: str = "Statistical Data Analyzer"
    description: str = (
        "Performs comprehensive statistical analysis on structured JSON data. "
        "Calculates basic statistics, correlation matrices, outlier detection, "
        "trend analysis, and provides actionable insights and recommendations."
    )
    args_schema: Type[BaseModel] = StatisticalAnalysisInput

    def _run(self, data: List[Dict[str, Any]], column_info: Optional[Dict[str, str]] = None) -> str:
        try:
            if not data:
                return json.dumps({"error": "No data provided"})

            # Load full dataset from the original Excel file when available,
            # so that statistics cover all rows (not just the sample the agent sees).
            input_path = get_input_excel_path()
            if input_path:
                try:
                    df = pd.read_excel(input_path)
                    print(f"[StatisticalDataAnalyzer] Using full dataset from file: {len(df)} rows")
                except Exception:
                    df = pd.DataFrame(data)
                    print(f"[StatisticalDataAnalyzer] Fallback to sample data: {len(df)} rows")
            else:
                df = pd.DataFrame(data)

            # Prepare DataFrame with proper types and column classifications
            df, numeric_cols, categorical_cols, datetime_cols = self._prepare_dataframe(df, column_info)

            # Perform statistical analysis
            results = {
                "dataset_summary": self._get_dataset_summary(df, numeric_cols, categorical_cols, datetime_cols),
                "basic_statistics": self._calculate_basic_statistics(df, numeric_cols),
                "missing_values": self._analyze_missing_values(df),
                "correlation_analysis": self._calculate_correlations(df, numeric_cols),
                "outlier_detection": self._detect_outliers(df, numeric_cols),
                "distribution_analysis": self._analyze_distributions(df, numeric_cols, categorical_cols),
                "trend_analysis": self._analyze_trends(df, numeric_cols),
                "insights_and_recommendations": self._generate_insights(df, numeric_cols, categorical_cols)
            }

            # Store results globally for ReportGeneratorTool to access
            set_analysis_results(results)
            print(f"[StatisticalDataAnalyzer] Results stored globally with keys: {list(results.keys())}")

            return json.dumps(results, indent=2, default=str)

        except Exception as e:
            return json.dumps({"error": f"Analysis failed: {str(e)}"})

    def _prepare_dataframe(self, df: pd.DataFrame, column_info: Optional[Dict[str, str]]) -> tuple:
        """Prepare DataFrame with proper types and classify columns."""
        numeric_cols = []
        categorical_cols = []
        datetime_cols = []

        for col in df.columns:
            # Replace empty strings with NaN for consistent missing value handling
            mask = df[col] == ''
            if mask.any():
                df.loc[mask, col] = np.nan

            if column_info and col in column_info:
                col_type = column_info[col].lower()
            else:
                col_type = self._infer_column_type(df[col])

            if col_type == "numeric":
                df[col] = pd.to_numeric(df[col], errors='coerce')
                numeric_cols.append(col)
            elif col_type == "datetime":
                df[col] = pd.to_datetime(df[col], errors='coerce')
                datetime_cols.append(col)
            else:
                categorical_cols.append(col)

        return df, numeric_cols, categorical_cols, datetime_cols

    def _infer_column_type(self, series: pd.Series) -> str:
        """Infer column data type from its values."""
        non_null = series.dropna()
        if non_null.empty:
            return "categorical"

        sample = non_null.head(100)

        # Check numeric
        numeric_converted = pd.to_numeric(sample, errors='coerce')
        if numeric_converted.notna().mean() > 0.8:
            return "numeric"

        # Check datetime
        if sample.dtype == object:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                datetime_converted = pd.to_datetime(sample, errors='coerce')
            if datetime_converted.notna().mean() > 0.6:
                return "datetime"

        return "categorical"

    def _get_dataset_summary(self, df: pd.DataFrame, numeric_cols: List[str],
                             categorical_cols: List[str], datetime_cols: List[str]) -> Dict[str, Any]:
        """Get basic dataset summary."""
        return {
            "total_rows": df.shape[0],
            "total_columns": df.shape[1],
            "numeric_columns": len(numeric_cols),
            "categorical_columns": len(categorical_cols),
            "datetime_columns": len(datetime_cols),
            "column_names": df.columns.tolist()
        }

    def _calculate_basic_statistics(self, df: pd.DataFrame, numeric_cols: List[str]) -> Dict[str, Any]:
        """Calculate basic statistics for numeric columns."""
        if not numeric_cols:
            return {}

        stats = {}
        desc = df[numeric_cols].describe()

        for col in numeric_cols:
            if col not in desc.columns:
                continue

            col_desc = desc[col]
            count = int(col_desc['count'])
            if count == 0:
                continue

            mode_result = df[col].mode()

            stats[col] = {
                "count": count,
                "mean": col_desc['mean'],
                "median": col_desc['50%'],
                "std_deviation": col_desc['std'],
                "min": col_desc['min'],
                "max": col_desc['max'],
                "q1": col_desc['25%'],
                "q3": col_desc['75%'],
                "range": col_desc['max'] - col_desc['min'],
                "mode": mode_result.iloc[0] if not mode_result.empty else None
            }

        return stats

    def _analyze_missing_values(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Analyze missing values in each column."""
        missing_count = df.isnull().sum()
        missing_pct = df.isnull().mean() * 100
        total = len(df)

        return {
            col: {
                "missing_count": int(missing_count[col]),
                "missing_percentage": missing_pct[col],
                "non_missing_count": total - int(missing_count[col])
            }
            for col in df.columns
        }

    def _calculate_correlations(self, df: pd.DataFrame, numeric_cols: List[str]) -> Dict[str, Any]:
        """Calculate correlation matrix for numeric columns."""
        if len(numeric_cols) < 2:
            return {"message": "Need at least 2 numeric columns for correlation analysis"}

        corr_matrix = df[numeric_cols].corr()
        # Convert to nested dict, replacing NaN with 0.0 for JSON compatibility
        return {
            col: {row: (0.0 if pd.isna(val) else val) for row, val in corr_matrix[col].items()}
            for col in corr_matrix.columns
        }

    def _detect_outliers(self, df: pd.DataFrame, numeric_cols: List[str]) -> Dict[str, Any]:
        """Detect outliers using IQR method."""
        outliers = {}

        for col in numeric_cols:
            series = df[col].dropna()
            if len(series) < 4:
                continue

            q1 = series.quantile(0.25)
            q3 = series.quantile(0.75)
            iqr = q3 - q1

            lower_bound = q1 - 1.5 * iqr
            upper_bound = q3 + 1.5 * iqr

            outlier_mask = (series < lower_bound) | (series > upper_bound)
            outlier_values = series[outlier_mask].tolist()

            outliers[col] = {
                "outlier_count": len(outlier_values),
                "outlier_percentage": (len(outlier_values) / len(series) * 100),
                "outlier_values": outlier_values[:10],
                "lower_bound": lower_bound,
                "upper_bound": upper_bound
            }

        return outliers

    def _analyze_distributions(self, df: pd.DataFrame, numeric_cols: List[str],
                               categorical_cols: List[str]) -> Dict[str, Any]:
        """Analyze data distributions."""
        distributions = {}

        # Numeric columns
        for col in numeric_cols:
            series = df[col].dropna()
            if series.empty:
                continue

            skew = series.skew() if len(series) > 1 else 0.0
            kurtosis = series.kurtosis() if len(series) > 1 else 0.0

            distributions[col] = {
                "distribution_type": "numeric",
                "skewness": skew,
                "kurtosis": kurtosis,
                "distribution_shape": "normal" if abs(skew) < 0.5 else ("right-skewed" if skew > 0 else "left-skewed")
            }

        # Categorical columns
        for col in categorical_cols:
            series = df[col].dropna()
            value_counts = series.value_counts()
            unique_values = series.nunique()

            # Convert top 10 to list of [value, count] pairs for JSON compatibility
            most_common = [[str(idx), int(count)] for idx, count in value_counts.head(10).items()]

            distributions[col] = {
                "distribution_type": "categorical",
                "unique_values": unique_values,
                "most_common": most_common,
                "uniformity": "uniform" if value_counts.nunique() == 1 else "varied"
            }

        return distributions

    def _analyze_trends(self, df: pd.DataFrame, numeric_cols: List[str]) -> Dict[str, Any]:
        """Analyze trends in data."""
        trends = {}

        for col in numeric_cols:
            series = df[col].dropna()
            if len(series) < 3:
                continue

            values = series.values
            n = len(values)

            # Linear regression via numpy
            slope, _ = np.polyfit(range(n), values, 1)

            mean_val = series.mean()
            volatility = (series.std() / mean_val) if mean_val != 0 else 0.0

            trends[col] = {
                "trend": "increasing" if slope > 0.01 else ("decreasing" if slope < -0.01 else "stable"),
                "slope": float(slope),
                "volatility": float(volatility)
            }

        return trends

    def _generate_insights(self, df: pd.DataFrame, numeric_cols: List[str],
                           categorical_cols: List[str]) -> Dict[str, List[str]]:
        """Generate insights and recommendations based on analysis."""
        insights = []
        recommendations = []

        # Dataset size insights
        total_rows = len(df)
        if total_rows < 100:
            insights.append("Small dataset size may limit statistical reliability")
            recommendations.append("Consider collecting more data for robust analysis")

        # Missing values insights
        missing_pct = df.isnull().mean() * 100
        for col in df.columns:
            if missing_pct[col] > 20:
                insights.append(f"Column '{col}' has {missing_pct[col]:.1f}% missing values")
                recommendations.append(f"Consider data imputation or investigation for column '{col}'")

        # Data type insights
        if len(numeric_cols) == 0:
            insights.append("No numeric columns detected for statistical analysis")
            recommendations.append("Ensure numeric data is properly formatted for analysis")

        # Correlation insights
        if len(numeric_cols) > 1:
            corr_matrix = df[numeric_cols].corr()
            # Find strong correlations (>0.7, excluding self-correlation)
            strong_corrs = []
            for i, col1 in enumerate(numeric_cols):
                for col2 in numeric_cols[i+1:]:
                    corr_val = corr_matrix.loc[col1, col2]
                    if pd.notna(corr_val) and abs(corr_val) > 0.7:
                        strong_corrs.append((col1, col2, corr_val))

            if strong_corrs:
                for col1, col2, corr_val in strong_corrs:
                    insights.append(f"Strong correlation ({corr_val:.2f}) between '{col1}' and '{col2}'")
                recommendations.append("Investigate strongly correlated variables for potential causal relationships")
            else:
                insights.append(f"Dataset has {len(numeric_cols)} numeric columns suitable for correlation analysis")
                recommendations.append("Explore relationships between numeric variables for insights")

        # Categorical insights
        if len(categorical_cols) > 0:
            insights.append(f"Dataset contains {len(categorical_cols)} categorical variables")
            recommendations.append("Analyze categorical distributions for business insights")

        return {
            "insights": insights,
            "recommendations": recommendations
        }
