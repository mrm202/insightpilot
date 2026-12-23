# utils/dataframe_utils.py
from io import BytesIO
import pandas as pd
import numpy as np
from typing import Dict, Any, List, Optional, Union
from datetime import datetime
from utils.logger import logger
from utils.json_utils import json_extractor

class DataFrameUtils:
    """
    Comprehensive dataframe utilities.
    Merges functionality from DataUtils and DataFrameUtils to create a Single Source of Truth.
    """
    
    @staticmethod
    def clean_dataframe(df: pd.DataFrame) -> pd.DataFrame:
        """Enhanced dataframe cleaning with duplicate column handling."""
        if df.empty:
            return df
            
        # Remove completely empty rows and columns
        df = df.dropna(how='all')
        df = df.dropna(axis=1, how='all')
        
        # Handle duplicate column names
        df = DataFrameUtils.handle_duplicate_columns(df)
        
        # Reset index
        df = df.reset_index(drop=True)
        
        return df

    @staticmethod
    def handle_duplicate_columns(df: pd.DataFrame) -> pd.DataFrame:
        """Handle duplicate column names by applying suffixes."""
        if df.empty:
            return df
            
        columns = df.columns
        if columns.duplicated().any():
            logger.warning("Duplicate column names detected, applying suffixes")
            new_columns = []
            count_dict = {}
            
            for col in columns:
                col_str = str(col)
                if col_str in count_dict:
                    count_dict[col_str] += 1
                    new_columns.append(f"{col_str}_{count_dict[col_str]}")
                else:
                    count_dict[col_str] = 1
                    new_columns.append(col_str)
            
            df.columns = new_columns
        
        return df
    
    @staticmethod
    def make_value_serializable(value: Any) -> Any:
        """Convert value to JSON-serializable format."""
        if pd.isna(value) or value is None:
            return None
        elif isinstance(value, (datetime, pd.Timestamp)):
            return value.isoformat() if hasattr(value, 'isoformat') else str(value)
        elif isinstance(value, (np.integer, np.int64, np.int32, np.int8)):
            return int(value)
        elif isinstance(value, (np.floating, np.float64, np.float32, np.float16)):
            return float(value) if not (np.isnan(value) or np.isinf(value)) else None
        elif isinstance(value, np.bool_):
            return bool(value)
        elif isinstance(value, (int, float, str, bool)):
            return value
        else:
            try:
                return str(value)
            except:
                return None

    @staticmethod
    def generate_statistical_summary(df: pd.DataFrame) -> Dict[str, Any]:
        """Generate statistical summary for dataframe."""
        if df.empty:
            return {}
        
        summary = {}
        
        # Numeric columns summary
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        for col in numeric_cols:
            summary[col] = {
                'mean': float(df[col].mean()),
                'std': float(df[col].std()) if df[col].count() > 1 else 0.0,
                'min': float(df[col].min()),
                'max': float(df[col].max()),
                'count': int(df[col].count()),
                'trend': DataFrameUtils.calculate_trend(df[col])
            }
        
        # Categorical columns summary
        categorical_cols = df.select_dtypes(include=['object']).columns
        for col in categorical_cols:
            value_counts = df[col].value_counts().head(10).to_dict()
            summary[col] = {
                'unique_count': int(df[col].nunique()),
                'top_values': {str(k): int(v) for k, v in value_counts.items()}
            }
        
        return summary

    @staticmethod
    def calculate_trend(series: pd.Series, window: int = 5) -> float:
        """
        Calculate trend percentage based on recent values.
        """
        if series is None or len(series) < window * 2:
            return 0.0

        try:
            s = pd.to_numeric(series, errors="coerce").fillna(0)
            recent = s.iloc[-window:].mean()
            previous = s.iloc[-window * 2:-window].mean()

            if previous == 0:
                return 100.0 if recent > 0 else 0.0

            return float(((recent - previous) / previous) * 100)
        except Exception:
            return 0.0

    @staticmethod
    def calculate_growth_rate(series: pd.Series) -> float:
        """
        Calculate Compound Annual Growth Rate (CAGR) equivalent.
        """
        try:
            s = pd.to_numeric(series, errors="coerce").dropna()
            if len(s) < 2:
                return 0.0

            start = s.iloc[0]
            end = s.iloc[-1]
            periods = len(s) - 1

            if start <= 0:
                return 0.0

            return float(((end / start) ** (1 / periods) - 1) * 100)
        except Exception:
            return 0.0

    @staticmethod
    def detect_anomalies_iqr(df: pd.DataFrame, columns: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Detect anomalies using IQR method.
        """
        if df.empty:
            return {}

        if columns is None:
            columns = DataFrameUtils.get_numeric_columns(df, exclude_ids=False)

        anomalies = {}

        for col in columns[:5]:  # Limit to first 5 numeric columns for performance
            try:
                s = pd.to_numeric(df[col], errors="coerce").dropna()
                if len(s) < 10:
                    continue

                q1 = s.quantile(0.25)
                q3 = s.quantile(0.75)
                iqr = q3 - q1
                lower = q1 - 1.5 * iqr
                upper = q3 + 1.5 * iqr

                outliers = s[(s < lower) | (s > upper)]
                count = len(outliers)

                if count > 0:
                    anomalies[col] = {
                        "anomaly_count": int(count),
                        "anomaly_percentage": round((count / len(s)) * 100, 2),
                        "bounds": {"lower": float(lower), "upper": float(upper)},
                        "method": "IQR",
                        "impact": "High" if count > len(s) * 0.1 else "Low"
                    }
            except Exception:
                continue

        return anomalies

    @staticmethod
    def calculate_data_quality_score(df: pd.DataFrame) -> float:
        """Calculate overall data quality score."""
        if df.empty:
            return 0.0
        
        scores = []
        
        # Completeness score
        total_cells = df.size
        missing_cells = df.isnull().sum().sum()
        completeness = 1 - (missing_cells / total_cells) if total_cells > 0 else 0
        scores.append(completeness)
        
        # Uniqueness score (limit check to reasonable size)
        if len(df) <= 10000:
            duplicate_score = 1 - (df.duplicated().sum() / len(df))
            scores.append(duplicate_score)
        
        # Data type consistency
        type_consistency = DataFrameUtils._calculate_type_consistency(df)
        scores.append(type_consistency)
        
        return float(sum(scores) / len(scores))

    @staticmethod
    def _calculate_type_consistency(df: pd.DataFrame) -> float:
        """Calculate data type consistency score."""
        if df.empty:
            return 1.0
            
        consistent_columns = 0
        for col in df.columns:
            if df[col].dtype != 'object':
                # For numeric columns, check if they contain only numeric values
                try:
                    pd.to_numeric(df[col], errors='raise')
                    consistent_columns += 1
                except:
                    pass
            else:
                # For object columns, check type consistency
                unique_types = df[col].apply(type).nunique()
                if unique_types <= 1:
                    consistent_columns += 1
        
        return consistent_columns / len(df.columns) if df.columns.any() else 1.0

    @staticmethod
    def clean_for_json_serialization(df: pd.DataFrame) -> pd.DataFrame:
        """Clean dataframe for JSON serialization."""
        if df.empty:
            return df
            
        df_clean = df.copy()
        
        # Convert all values to serializable format
        for col in df_clean.columns:
            df_clean[col] = df_clean[col].apply(DataFrameUtils.make_value_serializable)
        
        return df_clean

    @staticmethod
    def safe_convert_to_dict(df: pd.DataFrame, records: bool = True) -> Any:
        """Safely convert dataframe to dictionary."""
        if df.empty:
            return [] if records else {}
            
        df_clean = DataFrameUtils.clean_for_json_serialization(df)
        return df_clean.to_dict('records') if records else df_clean.to_dict()

    @staticmethod
    def prepare_dataframe_for_ai(df: pd.DataFrame, sample_rows: int = 10) -> List[Dict[str, Any]]:
        """Prepare dataframe for AI analysis."""
        if df.empty:
            return []
            
        sample_data = df.head(sample_rows).fillna('')
        serializable_data = []
        
        for _, row in sample_data.iterrows():
            serializable_row = {}
            for col in sample_data.columns:
                value = row[col]
                serializable_row[col] = DataFrameUtils.make_value_serializable(value)
            serializable_data.append(serializable_row)
        
        return serializable_data

    @staticmethod
    def calculate_comprehensive_metrics(df: pd.DataFrame) -> Dict[str, Any]:
        """Calculate comprehensive dataframe metrics."""
        if df.empty:
            return {}
            
        return {
            "row_count": len(df),
            "column_count": len(df.columns),
            "completeness": 1 - (df.isnull().sum().sum() / df.size) if df.size > 0 else 0,
            "data_quality_score": DataFrameUtils.calculate_data_quality_score(df),
            "memory_usage_mb": df.memory_usage(deep=True).sum() / 1024**2,
            "duplicate_rows": int(df.duplicated().sum()),
            "numeric_columns": len(df.select_dtypes(include=[np.number]).columns),
            "categorical_columns": len(df.select_dtypes(include=['object']).columns),
            "date_columns": len([col for col in df.columns if any(keyword in col.lower() for keyword in ['date', 'time'])]),
            "empty_cells": int(df.isnull().sum().sum()),
            "anomalies": DataFrameUtils.detect_anomalies_iqr(df)
        }

    @staticmethod
    def detect_header_row(df: pd.DataFrame, sample_size: int = 5) -> int:
        """Enhanced header row detection with multiple strategies."""
        if df.empty:
            return 0
            
        best_row = 0
        best_score = 0
        
        for row_idx in range(min(sample_size, len(df))):
            score = DataFrameUtils._calculate_header_score(df, row_idx)
            if score > best_score:
                best_score = score
                best_row = row_idx
        
        logger.info(f"Enhanced header detection selected row {best_row} with score {best_score:.2f}")
        return best_row

    @staticmethod
    def _calculate_header_score(df: pd.DataFrame, row_idx: int) -> float:
        """Calculate header likelihood score for a specific row."""
        if row_idx >= len(df):
            return 0.0
            
        row = df.iloc[row_idx]
        score = 0.0
        
        # Check for string types (headers are usually strings)
        string_count = sum(isinstance(val, str) for val in row)
        score += (string_count / len(row)) * 0.4
        
        # Check for unique values (headers should be unique)
        unique_count = row.nunique()
        score += (unique_count / len(row)) * 0.3
        
        # Check for non-null values (headers shouldn't be null)
        non_null_count = row.notna().sum()
        score += (non_null_count / len(row)) * 0.2
        
        if row_idx == 0:
            score += 0.1
            
        return score

    @staticmethod
    def validate_dataframe_structure(df: pd.DataFrame, required_fields: List[str] = None) -> Dict[str, Any]:
        """Validate dataframe structure and required fields."""
        validation_result = {
            "is_valid": True,
            "missing_required_fields": [],
            "empty_columns": [],
            "validation_confidence": 1.0,
            "issues": []
        }
        
        if df.empty:
            validation_result["is_valid"] = False
            validation_result["issues"].append("DataFrame is empty")
            validation_result["validation_confidence"] = 0.0
            return validation_result
        
        if required_fields:
            missing_fields = [field for field in required_fields if field not in df.columns]
            if missing_fields:
                validation_result["missing_required_fields"] = missing_fields
                validation_result["is_valid"] = False
                validation_result["issues"].append(f"Missing required fields: {missing_fields}")
                validation_result["validation_confidence"] = 0.5
        
        empty_columns = df.columns[df.isnull().all()].tolist()
        if empty_columns:
            validation_result["empty_columns"] = empty_columns
            validation_result["issues"].append(f"Empty columns: {empty_columns}")
            validation_result["validation_confidence"] *= 0.8
        
        type_issues = DataFrameUtils._detect_data_type_issues(df)
        if type_issues:
            validation_result["issues"].extend(type_issues)
            validation_result["validation_confidence"] *= 0.9
        
        return validation_result

    @staticmethod
    def _detect_data_type_issues(df: pd.DataFrame) -> List[str]:
        """Detect potential data type issues in the dataframe."""
        issues = []
        for col in df.columns:
            if df[col].dtype == 'object':
                type_counts = df[col].apply(type).value_counts()
                if len(type_counts) > 1:
                    issues.append(f"Mixed types in column '{col}': {type_counts.to_dict()}")
            elif np.issubdtype(df[col].dtype, np.number):
                non_numeric = pd.to_numeric(df[col], errors='coerce').isna().sum()
                if non_numeric > 0:
                    issues.append(f"Column '{col}' has {non_numeric} non-numeric values")
        return issues
    
    @staticmethod
    def read_file_to_dataframe(file_content: bytes, filename: str) -> Optional[pd.DataFrame]:
        """
        Reads a file (CSV, Excel, JSON) into a DataFrame.
        """
        try:
            buffer = BytesIO(file_content)
            filename_lower = filename.lower()
            df = None

            logger.info(f"Attempting to read file: {filename}")

            if filename_lower.endswith(".csv"):
                df = pd.read_csv(buffer, encoding_errors='replace')
            elif filename_lower.endswith((".xlsx", ".xls")):
                df = pd.read_excel(buffer)
            elif filename_lower.endswith(".json"):
                df = pd.read_json(buffer)
            else:
                logger.error(f"Unsupported file format: {filename}")
                return None

            if df is not None:
                # Apply standard cleaning immediately
                return DataFrameUtils.clean_dataframe(df)
            return None

        except Exception as exc:
            logger.error(f"Failed to read file {filename}: {exc}", exc_info=True)
            return None
        
    @staticmethod
    def get_numeric_columns(
        df: pd.DataFrame,
        exclude_ids: bool = True
    ) -> List[str]:
        cols = df.select_dtypes(include=[np.number]).columns.tolist()
        if not exclude_ids:
            return cols

        return [
            c for c in cols
            if not c.lower().endswith(("id", "_id", "_key", "code"))
        ]

    @staticmethod
    def get_dataset_statistics(df: pd.DataFrame) -> Dict[str, Any]:
        """Get comprehensive dataset statistics."""
        if df.empty:
            return {}

        numeric_cols = DataFrameUtils.get_numeric_columns(df)
        categorical_cols = df.select_dtypes(include=["object"]).columns.tolist()
        date_cols = [
            c for c in df.columns
            if "date" in c.lower() or "time" in c.lower()
        ]

        numeric_summary = {}
        trends = {}

        if numeric_cols:
            # Use json_extractor to make data serializable
            numeric_summary = json_extractor.make_data_serializable(
                df[numeric_cols].describe().to_dict()
            )

            for col in numeric_cols[:5]:
                trends[col] = DataFrameUtils.calculate_trend(df[col])

        return {
            "rows": len(df),
            "columns": list(df.columns),
            "total_cells": int(df.size),
            "missing_cells": int(df.isnull().sum().sum()),
            "numeric_columns": numeric_cols,
            "categorical_columns": categorical_cols,
            "date_columns": date_cols,
            "numeric_summary": numeric_summary,
            "trends": trends,
            "sample_data": DataFrameUtils.safe_convert_to_dict(df.head(5)),
            "data_shape": df.shape,
            "generated_at": datetime.utcnow().isoformat()
        }

    @staticmethod
    def calculate_data_quality_metrics(df: pd.DataFrame) -> Dict[str, float]:
        """Calculate detailed data quality metrics."""
        if df.empty:
            return {}

        total_cells = df.size
        missing_cells = df.isnull().sum().sum()
        completeness = 1 - (missing_cells / total_cells) if total_cells else 0

        duplicate_rows = df.duplicated().sum()
        uniqueness = 1 - (duplicate_rows / len(df)) if len(df) else 0

        consistency_penalty = 0
        for col in df.columns:
            try:
                pd.to_numeric(df[col].dropna())
            except Exception:
                consistency_penalty += 5

        consistency = max(0, 100 - consistency_penalty) / 100

        return {
            "completeness_score": round(completeness * 100, 1),
            "uniqueness_score": round(uniqueness * 100, 1),
            "consistency_score": round(consistency * 100, 1),
            "overall_score": round(
                (completeness * 100 + uniqueness * 100 + consistency * 100) / 3,
                1
            )
        }

# Create singleton instance
dataframe_utils = DataFrameUtils()