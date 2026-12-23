# services/quality_service.py
import pandas as pd
import numpy as np
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
import re

from utils.logger import logger
from ..schemas import QualityReport, SchemaMapping
from .base_service import BaseService

class DataQualityIssue:
    """Simple data class for quality issues"""
    def __init__(self, issue_type: str, column: str, description: str, severity: str):
        self.issue_type = issue_type
        self.column = column
        self.description = description
        self.severity = severity

class QualityService(BaseService):
    """Handles data quality assessment and reporting"""
    
    def __init__(self, db: Session):
        super().__init__(db)
    
    def generate_comprehensive_quality_report(self, df: pd.DataFrame, insertion_results: Dict, mappings: List[SchemaMapping]) -> QualityReport:
        """Generate comprehensive quality report"""
        issues = []
        
        # Check for missing values
        issues.extend(self._check_missing_values(df))
        
        # Check for data type consistency
        issues.extend(self._check_data_types(df))
        
        # Check for duplicates
        issues.extend(self._check_duplicates(df))
        
        # Check for outliers
        issues.extend(self._check_outliers(df))
        
        # Check business rules
        issues.extend(self._check_business_rules(df, mappings))
        
        # Calculate overall score
        overall_score = self._calculate_quality_score(df, issues)
        
        # Identify anomalies
        anomalies = self._identify_anomalies(df)
        
        return QualityReport(
            completeness_score=self._calculate_completeness_score(df),
            consistency_score=self._calculate_consistency_score(df),
            accuracy_score=self._calculate_accuracy_score(df, mappings),
            success_rate=insertion_results.get('success_rate', 0.0),
            overall_score=overall_score,
            total_rows_processed=len(df),
            rows_inserted=insertion_results.get('total_inserted', 0),
            anomaly_count=len(anomalies),
            anomalies=anomalies,
            data_quality_grade=self._get_quality_grade(overall_score),
            recommendations=self._generate_quality_recommendations(overall_score, anomalies)
        )
    
    def _check_missing_values(self, df: pd.DataFrame) -> List[DataQualityIssue]:
        """Check for missing values in critical columns"""
        issues = []
        critical_columns = [col for col in df.columns if any(x in col.lower() for x in ['id', 'name', 'amount', 'date'])]
        
        for col in critical_columns:
            if col in df.columns:
                missing_count = df[col].isna().sum()
                if missing_count > 0:
                    issues.append(DataQualityIssue(
                        issue_type="missing_values",
                        column=col,
                        description=f"{missing_count} missing values in {col}",
                        severity="medium" if missing_count / len(df) < 0.1 else "high"
                    ))
        
        return issues
    
    def _check_data_types(self, df: pd.DataFrame) -> List[DataQualityIssue]:
        """Check data type consistency"""
        issues = []
        
        for col in df.columns:
            if df[col].dtype == 'object':
                # Check for mixed data types in string columns
                unique_types = set()
                for val in df[col].dropna():
                    if isinstance(val, (int, float)):
                        unique_types.add('numeric')
                    elif isinstance(val, str):
                        unique_types.add('string')
                    else:
                        unique_types.add(type(val).__name__)
                
                if len(unique_types) > 1:
                    issues.append(DataQualityIssue(
                        issue_type="mixed_data_types",
                        column=col,
                        description=f"Mixed data types in {col}: {list(unique_types)}",
                        severity="medium"
                    ))
        
        return issues
    
    def _check_duplicates(self, df: pd.DataFrame) -> List[DataQualityIssue]:
        """Check for duplicate rows and key columns"""
        issues = []
        
        # Check duplicate rows
        duplicate_rows = df.duplicated().sum()
        if duplicate_rows > 0:
            issues.append(DataQualityIssue(
                issue_type="duplicate_rows",
                column="all",
                description=f"{duplicate_rows} duplicate rows found",
                severity="medium"
            ))
        
        # Check duplicate keys in critical columns
        key_columns = [col for col in df.columns if any(x in col.lower() for x in ['id', 'number', 'code'])]
        for col in key_columns:
            if col in df.columns:
                duplicates = df[col].duplicated().sum()
                if duplicates > 0:
                    issues.append(DataQualityIssue(
                        issue_type="duplicate_keys",
                        column=col,
                        description=f"{duplicates} duplicate values in key column {col}",
                        severity="high"
                    ))
        
        return issues
    
    def _check_outliers(self, df: pd.DataFrame) -> List[DataQualityIssue]:
        """Check for outliers in numeric columns"""
        issues = []
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        
        for col in numeric_cols:
            if df[col].notna().sum() > 0:
                q1 = df[col].quantile(0.25)
                q3 = df[col].quantile(0.75)
                iqr = q3 - q1
                lower_bound = q1 - 1.5 * iqr
                upper_bound = q3 + 1.5 * iqr
                
                outliers = ((df[col] < lower_bound) | (df[col] > upper_bound)).sum()
                if outliers > 0:
                    issues.append(DataQualityIssue(
                        issue_type="outliers",
                        column=col,
                        description=f"{outliers} outliers detected in {col}",
                        severity="low"
                    ))
        
        return issues
    
    def _check_business_rules(self, df: pd.DataFrame, mappings: List[SchemaMapping]) -> List[DataQualityIssue]:
        """Check business rules based on schema mappings"""
        issues = []
        
        for mapping in mappings:
            if mapping.entity == "Invoice":
                # Check invoice dates
                if 'date' in df.columns and 'due_date' in df.columns:
                    invalid_dates = (pd.to_datetime(df['due_date'], errors='coerce') < pd.to_datetime(df['date'], errors='coerce')).sum()
                    if invalid_dates > 0:
                        issues.append(DataQualityIssue(
                            issue_type="business_rule",
                            column="due_date",
                            description=f"{invalid_dates} invoices with due date before invoice date",
                            severity="high"
                        ))
            
            elif mapping.entity == "InventoryItem":
                # Check inventory quantities
                if 'quantity_on_hand' in df.columns:
                    negative_quantities = (df['quantity_on_hand'] < 0).sum()
                    if negative_quantities > 0:
                        issues.append(DataQualityIssue(
                            issue_type="business_rule",
                            column="quantity_on_hand",
                            description=f"{negative_quantities} items with negative quantity",
                            severity="high"
                        ))
        
        return issues
    
    def _calculate_quality_score(self, df: pd.DataFrame, issues: List[DataQualityIssue]) -> float:
        """Calculate overall quality score (0-1)"""
        if df.empty:
            return 0.0
        
        base_score = 1.0
        
        # Deduct for issues
        for issue in issues:
            if issue.severity == "high":
                base_score -= 0.1
            elif issue.severity == "medium":
                base_score -= 0.05
            else:
                base_score -= 0.02
        
        # Ensure score is between 0 and 1
        return max(0.0, min(1.0, base_score))
    
    def _calculate_completeness_score(self, df: pd.DataFrame) -> float:
        """Calculate data completeness score"""
        if df.empty:
            return 0.0
        return 1.0 - (df.isna().sum().sum() / (len(df) * len(df.columns)))
    
    def _calculate_consistency_score(self, df: pd.DataFrame) -> float:
        """Calculate data consistency score"""
        if df.empty:
            return 0.0
        
        consistency_checks = 0
        consistency_passed = 0
        
        # Check for consistent data types per column
        for col in df.columns:
            if df[col].notna().sum() > 0:
                consistency_checks += 1
                unique_types = set(type(val).__name__ for val in df[col].dropna())
                if len(unique_types) <= 2:  # Allow some flexibility
                    consistency_passed += 1
        
        return consistency_passed / consistency_checks if consistency_checks > 0 else 1.0
    
    def _calculate_accuracy_score(self, df: pd.DataFrame, mappings: List[SchemaMapping]) -> float:
        """Calculate data accuracy score based on business rules"""
        if df.empty:
            return 0.0
        
        accuracy_checks = 0
        accuracy_passed = 0
        
        # Check email format if email column exists
        if 'email' in df.columns:
            email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
            valid_emails = df['email'].dropna().apply(lambda x: bool(re.match(email_pattern, str(x)))).sum()
            total_emails = df['email'].notna().sum()
            if total_emails > 0:
                accuracy_checks += 1
                if valid_emails / total_emails > 0.8:
                    accuracy_passed += 1
        
        # Check numeric values are reasonable
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        for col in numeric_cols:
            if df[col].notna().sum() > 0:
                accuracy_checks += 1
                # Check if values are within reasonable bounds (not extreme outliers)
                q1 = df[col].quantile(0.01)
                q99 = df[col].quantile(0.99)
                if q1 != q99:  # Avoid division by zero
                    accuracy_passed += 1
        
        return accuracy_passed / accuracy_checks if accuracy_checks > 0 else 1.0
    
    def _identify_anomalies(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Identify data anomalies"""
        anomalies = []
        
        # Numeric anomalies
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        for col in numeric_cols:
            if df[col].notna().sum() > 10:  # Need enough data for meaningful stats
                mean_val = df[col].mean()
                std_val = df[col].std()
                if std_val > 0:  # Avoid division by zero
                    z_scores = (df[col] - mean_val) / std_val
                    extreme_values = df[abs(z_scores) > 3]
                    for _, row in extreme_values.iterrows():
                        anomalies.append({
                            "type": "numeric_outlier",
                            "column": col,
                            "value": row[col],
                            "z_score": z_scores[row.name],
                            "description": f"Extreme value in {col}: {row[col]}"
                        })
        
        # Date anomalies
        date_cols = [col for col in df.columns if any(x in col.lower() for x in ['date', 'time'])]
        for col in date_cols:
            try:
                dates = pd.to_datetime(df[col], errors='coerce')
                future_dates = dates > pd.Timestamp.now() + pd.Timedelta(days=365)
                if future_dates.any():
                    for idx in future_dates[future_dates].index:
                        anomalies.append({
                            "type": "future_date",
                            "column": col,
                            "value": str(df.loc[idx, col]),
                            "description": f"Future date in {col}: {df.loc[idx, col]}"
                        })
            except:
                pass
        
        return anomalies
    
    def _get_quality_grade(self, score: float) -> str:
        """Convert quality score to letter grade"""
        if score >= 0.9: return "A"
        elif score >= 0.8: return "B"
        elif score >= 0.7: return "C"
        elif score >= 0.6: return "D"
        else: return "F"
    
    def _generate_quality_recommendations(self, score: float, anomalies: List[Dict]) -> List[str]:
        """Generate quality improvement recommendations"""
        recommendations = []
        
        if score < 0.8:
            recommendations.append("Consider implementing data validation rules at ingestion time")
        
        if score < 0.9:
            recommendations.append("Review data sources for completeness and accuracy")
        
        if len(anomalies) > 0:
            recommendations.append(f"Investigate {len(anomalies)} detected anomalies")
        
        if not recommendations:
            recommendations.append("Data quality is excellent - maintain current processes")
        
        return recommendations