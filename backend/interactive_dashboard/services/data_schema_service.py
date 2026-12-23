import numpy as np
import pandas as pd
import json
from typing import Dict, Any, List
from datetime import datetime

from utils.watsonx import ai_service
from utils.logger import logger
from utils.dataframe_utils import dataframe_utils
from ..prompts import SCHEMA_ANALYSIS_PROMPT, DOMAIN_DETECTION_PROMPT

class DataSchemaUnderstandingService:
    def __init__(self):
        self.schema_cache = {}
    
    async def analyze_data_schema(self, df: pd.DataFrame, sample_size: int = 10) -> Dict[str, Any]:
        if df.empty:
            return {"error": "Empty dataframe provided"}
        
        try:
            cleaned_df = dataframe_utils.clean_dataframe(df)
            
            stats = dataframe_utils.get_dataset_statistics(cleaned_df)
            sample_data = stats.get("sample_data", [])
            basic_stats = {
                "rows": stats["rows"], 
                "columns": stats["columns"], 
                "missing": stats["missing_cells"]
            }
            
            # Detect domain
            domain_info = await self._detect_domain(cleaned_df, sample_data)
            domain = domain_info.get("business_domain", "general")
            
            # AI schema analysis
            schema_analysis = await self._ai_schema_analysis(cleaned_df, sample_data, basic_stats, sample_size, domain)
            
            if "domain" not in schema_analysis:
                schema_analysis["domain"] = domain

            return {
                "schema": schema_analysis,
                "stats": basic_stats,
                "analyzed_at": datetime.utcnow().isoformat()
            }
        except Exception as e:
            logger.error(f"Schema analysis failed: {e}")
            return {"schema": self._get_fallback_schema(df), "error": str(e)}

    def assess_data_quality(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Comprehensive data quality assessment.
        Bundles individual quality checks into a single result.
        """
        if df.empty:
            return {"overall_score": 0, "issues": {}}

        total_cells = df.size
        missing_cells = df.isnull().sum().sum()
        completeness = 1 - (missing_cells / total_cells) if total_cells > 0 else 0
        
        duplicate_rows = df.duplicated().sum()
        uniqueness = 1 - (duplicate_rows / len(df)) if len(df) > 0 else 0
        
        consistency_score = self._calculate_consistency_score(df)
        accuracy_score = self._estimate_accuracy_score(df)
        timeliness_score = self._calculate_timeliness_score(df)
        
        overall_score = round((completeness * 100 + uniqueness * 100 + consistency_score + accuracy_score + timeliness_score) / 5, 1)

        return {
            "completeness_score": round(completeness * 100, 1),
            "uniqueness_score": round(uniqueness * 100, 1),
            "consistency_score": consistency_score,
            "accuracy_score": accuracy_score,
            "timeliness_score": timeliness_score,
            "overall_score": overall_score,
            "issues": {
                "missing_values": int(missing_cells),
                "duplicate_rows": int(duplicate_rows),
                "data_type_issues": self._detect_data_type_issues(df),
                "out_of_range_values": self._detect_out_of_range_values(df)
            }
        }

    def _calculate_consistency_score(self, df: pd.DataFrame) -> float:
        score = 100
        for col in df.columns:
            try:
                # Check if object columns are actually numeric
                if df[col].dtype == 'object':
                     pd.to_numeric(df[col].dropna())
                     # If successful, it might be inconsistent (should be numeric)
                     score -= 5
            except Exception:
                pass
        return max(0, score)

    def _estimate_accuracy_score(self, df: pd.DataFrame) -> float:
        score = 100
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        
        for col in numeric_cols[:3]:
            try:
                q1 = df[col].quantile(0.01)
                q99 = df[col].quantile(0.99)
                outliers = ((df[col] < q1) | (df[col] > q99)).sum()
                outlier_pct = outliers / len(df) * 100
                if outlier_pct > 5:
                    score -= (outlier_pct - 5) * 2
            except Exception:
                continue
        return max(0, min(100, score))

    def _calculate_timeliness_score(self, df: pd.DataFrame) -> float:
        date_cols = [col for col in df.columns if 'date' in col.lower() or 'time' in col.lower()]
        if not date_cols:
            return 80  # Default
        
        try:
            latest_date = None
            for col in date_cols:
                try:
                    dates = pd.to_datetime(df[col], errors='coerce')
                    valid_dates = dates.dropna()
                    if len(valid_dates) > 0:
                        col_latest = valid_dates.max()
                        if latest_date is None or col_latest > latest_date:
                            latest_date = col_latest
                except Exception:
                    continue
            
            if latest_date:
                days_old = (pd.Timestamp.now() - latest_date).days
                if days_old <= 1: return 100
                elif days_old <= 7: return 90
                elif days_old <= 30: return 80
                elif days_old <= 90: return 60
                else: return 40
        except Exception:
            pass
        return 70

    def _detect_data_type_issues(self, df: pd.DataFrame) -> List[str]:
        issues = []
        for col in df.columns:
            if df[col].dtype == 'object':
                try:
                    numeric_test = pd.to_numeric(df[col].dropna())
                    if len(numeric_test) > 0:
                        issues.append(f"{col}: String column contains numeric data")
                except Exception:
                    pass
        return issues

    def _detect_out_of_range_values(self, df: pd.DataFrame) -> List[str]:
        issues = []
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        for col in numeric_cols[:3]:
            try:
                if len(df[col]) > 10:
                    p01 = df[col].quantile(0.01)
                    p99 = df[col].quantile(0.99)
                    lower_outliers = (df[col] < p01).sum()
                    upper_outliers = (df[col] > p99).sum()
                    if lower_outliers > 0 or upper_outliers > 0:
                        issues.append(f"{col}: {lower_outliers + upper_outliers} values outside normal range")
            except Exception:
                continue
        return issues
    
    async def _detect_domain(self, df: pd.DataFrame, sample_data: List[Dict]) -> Dict[str, Any]:
        try:
            prompt = DOMAIN_DETECTION_PROMPT.format(
                columns=list(df.columns),
                sample_data=json.dumps(sample_data[:3], default=str),
                shape=str(df.shape))
            response = ai_service.generate_response(prompt, "domain_detection")
            result = ai_service.extract_json_from_output(response)
            
            logger.info(f"LLM output for domain_detection: {json.dumps(result, default=str)}")
            return result or {"business_domain": "general"}
        except Exception:
            return {"business_domain": "general"}

    async def _ai_schema_analysis(self, df: pd.DataFrame, sample_data: List[Dict], 
                                basic_stats: Dict, sample_size: int, domain: str) -> Dict[str, Any]:
        try:
            prompt = SCHEMA_ANALYSIS_PROMPT.format(
                domain=domain,
                shape=str(df.shape),
                columns=list(df.columns),
                sample_data=json.dumps(sample_data, indent=2, default=str),
                dtypes=str(df.dtypes.astype(str).to_dict())
            )
            response = ai_service.generate_response(prompt, "schema_understanding")
            result = ai_service.extract_json_from_output(response)
            
            logger.info(f"LLM output for schema_analysis: {json.dumps(result, default=str)[:2000]}")
            return result or self._get_fallback_schema(df)
        except Exception:
            return self._get_fallback_schema(df)
    
    def _get_fallback_schema(self, df: pd.DataFrame) -> Dict[str, Any]:
        key_columns = []
        for col in df.columns:
            unique_count = len(df[col].unique())
            is_categorical = (df[col].dtype == 'object' and unique_count <= 20)
            key_columns.append({
                "name": col,
                "type": str(df[col].dtype),
                "role": "dimension" if is_categorical else "metric"
            })
        return {"domain": "general", "key_columns": key_columns}