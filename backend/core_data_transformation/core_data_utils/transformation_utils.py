# core_data_transformation/core_data_utils/transformation_utils.py
import pandas as pd
import numpy as np
from typing import Any, Optional, Dict, List, Tuple
from datetime import datetime
import re

class TransformationUtils:
    """
    Utility class for specific data value transformations.
    DataFrame-level operations are delegated to utils.dataframe_utils.
    """
    
    @staticmethod
    def safe_convert_numeric(value: Any) -> Optional[float]:
         """Safely convert value to numeric, handling currencies and standard formats."""
         if value is None or pd.isna(value):
             return None
         if isinstance(value, (int, float)):
             return float(value)
         
         try:
             s_val = str(value).strip()
             if not s_val: return None
             
             # Remove currency symbols and thousands separators
             # Keep decimal points and negative signs
             cleaned = re.sub(r'[^\d\.\-]', '', s_val)
             
             # Handle accounting format (100.00) -> -100.00
             if '(' in s_val and ')' in s_val:
                 cleaned = '-' + cleaned
             
             if not cleaned: return None
             return float(cleaned)
         except (ValueError, TypeError):
             return None
    
    @staticmethod
    def safe_convert_currency(value: Any) -> Optional[float]:
        """Safely convert currency value to float"""
        if value is None:
            return None
        try:
             if isinstance(value, (int, float)):
                return float(value)
             cleaned = str(value).strip().replace(',', '').replace('$', '').replace('USD', '').replace('AED', '')
             if cleaned.startswith('(') and cleaned.endswith(')'):
                 cleaned = '-' + cleaned[1:-1]
             return float(cleaned) if cleaned else None
        except (ValueError, TypeError):
            return None
    
    @staticmethod
    def safe_convert_boolean(value: Any) -> Optional[bool]:
        """Safely convert value to boolean"""
        if pd.isna(value) or value is None: return None
        if isinstance(value, bool): return value
        if isinstance(value, (int, float)): return bool(value)
            
        s = str(value).strip().lower()
        if s in ['true', '1', 'yes', 'y', 'on', 'active', 'enabled', 'valid']: return True
        if s in ['false', '0', 'no', 'n', 'off', 'inactive', 'disabled', 'invalid']: return False
        return None

    @staticmethod
    def safe_convert_date(value: Any) -> Optional[datetime]:
         """Safely convert value to datetime"""
         if value is None or pd.isna(value): return None
         if isinstance(value, datetime): return value
         if isinstance(value, pd.Timestamp): return value.to_pydatetime()
         
         try:
             s = str(value).strip()
             if not s: return None
             # Common formats
             if re.match(r'^\d{4}-\d{2}-\d{2}$', s): return datetime.strptime(s, '%Y-%m-%d')
             if re.match(r'^\d{2}/\d{2}/\d{4}$', s): return datetime.strptime(s, '%d/%m/%Y')
             if re.match(r'^\d{2}/\d{2}/\d{2}$', s): return datetime.strptime(s, '%d/%m/%y')
             
             dt = pd.to_datetime(value, errors='coerce')
             return dt.to_pydatetime() if pd.notna(dt) else None
         except:
             return None
    
    @staticmethod
    def extract_email_from_contact(contact_str: str) -> Optional[str]:
        if not contact_str or not isinstance(contact_str, str): return None
        try:
            matches = re.findall(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', contact_str)
            return matches[0] if matches else None
        except: return None
    
    @staticmethod
    def extract_phone_from_contact(contact_str: str) -> Optional[str]:
        if not contact_str or not isinstance(contact_str, str): return None
        try:
             matches = re.findall(r'[\+]?[\s\-\(\.)0-9]{7,20}', contact_str)
             if matches:
                 phone = matches[0].strip()
                 if len(re.sub(r'\D', '', phone)) > 6: return phone
             return None
        except: return None

    @staticmethod
    def normalize_string(value: Any) -> Optional[str]:
        if value is None or pd.isna(value): return None
        return str(value).strip()

    @staticmethod
    def split_by_delimiter(value: str, rule: Dict[str, Any]) -> Dict[str, Any]:
        results = {}
        delimiter = rule.get("delimiter")
        target_fields = rule.get("target_fields", {})
        if not value or not isinstance(value, str) or not delimiter: return results
        parts = value.split(delimiter)
        for index_str, target_field in target_fields.items():
            try:
                index = int(index_str)
                if index < len(parts): results[target_field] = parts[index].strip()
                else: results[target_field] = None
            except: continue
        return results

    @staticmethod
    def extract_by_regex(value: str, rule: Dict[str, Any]) -> Dict[str, Any]:
        results = {}
        patterns = rule.get("patterns", {})
        if not value or not isinstance(value, str): return results
        for target_field, pattern in patterns.items():
            try:
                match = re.search(pattern, value)
                results[target_field] = match.group(1) if match and match.groups() else (match.group(0) if match else None)
            except: continue
        return results
    
    @staticmethod
    def apply_standard_transformations(df: pd.DataFrame, transformations: List[Dict[str, Any]]) -> pd.DataFrame:
        """Apply standard transformations to dataframe."""
        transformed_df = df.copy()
        
        for transformation in transformations:
            if not isinstance(transformation, dict):
                continue
                
            transformation_type = transformation.get('type')
            source_column = transformation.get('source_column')
            
            if not source_column or source_column not in transformed_df.columns:
                continue
            
            if transformation_type == 'to_numeric':
                transformed_df[source_column] = transformed_df[source_column].apply(TransformationUtils.safe_convert_numeric)
            elif transformation_type == 'to_datetime':
                transformed_df[source_column] = transformed_df[source_column].apply(TransformationUtils.safe_convert_date)
            elif transformation_type == 'normalize_string':
                transformed_df[source_column] = transformed_df[source_column].apply(TransformationUtils.normalize_string)
            elif transformation_type == 'extract_email':
                target_field = transformation.get('target_field', f"{source_column}_email")
                transformed_df[target_field] = transformed_df[source_column].apply(TransformationUtils.extract_email_from_contact)
            elif transformation_type == 'extract_phone':
                target_field = transformation.get('target_field', f"{source_column}_phone")
                transformed_df[target_field] = transformed_df[source_column].apply(TransformationUtils.extract_phone_from_contact)
        
        return transformed_df
    
transformation_utils = TransformationUtils()