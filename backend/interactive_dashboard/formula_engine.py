import pandas as pd
import numpy as np
from typing import Dict, Any, List, Union
import re
from utils.logger import logger

class FormulaEngine:
    # Pre-compile regex patterns for performance optimization
    CASE_PATTERN = re.compile(r'CASE\s+WHEN\s+(.+?)\s+THEN\s+(.+?)\s+ELSE\s+(.+?)\s+END', re.IGNORECASE)
    OVER_PATTERN = re.compile(r'\s+OVER\s*\([^)]*\)', re.IGNORECASE)
    FIELD_PATTERN = re.compile(r'\[([^\]]+)\]')

    def __init__(self):
        self.functions = self._initialize_functions()
    
    def _initialize_functions(self) -> Dict[str, Any]:
        """Initialize available formula functions with robust numpy/pandas wrappers"""
        return {
            'SUM': self._sum,
            'AVG': self._average,
            'MEAN': self._average,
            'COUNT': self._count,
            'MAX': self._max,
            'MIN': self._min,
            'ABS': np.abs,
            'GROWTH': self._growth_rate,
            'CAGR': self._cagr,
            'YOY': self._year_over_year,
            'MOM': self._month_over_month,
            'FORECAST': self._forecast,
            'VARIANCE': self._variance,
            'STDDEV': self._stddev,
            'PERCENTILE': self._percentile,
            'RANK': self._rank,
            'NULLIF': self._nullif,
            'COALESCE': self._coalesce,
            'LAG': self._lag,
            'np': np,
            'pd': pd
        }
    
    # --- Helper Functions (Previously Nested) ---
    @staticmethod
    def _nullif(x, y):
        # If inputs are series, use numpy where, else standard comparison
        if hasattr(x, 'iloc') or hasattr(y, 'iloc'):
            return np.where(x == y, None, x)
        return None if x == y else x

    @staticmethod
    def _lag(series, offset=1):
        if hasattr(series, 'shift'):
            return series.shift(offset)
        return 0

    @staticmethod
    def _coalesce(*args):
        if not args: return None
        res = args[0]
        for arg in args[1:]:
            if hasattr(res, 'fillna'):
                res = res.fillna(arg)
            else:
                res = res if res is not None else arg
        return res

    def evaluate_formula(self, formula: str, data: pd.DataFrame, context: Dict[str, Any] = None) -> Any:
        """
        Evaluate formula with data context on the FULL dataframe.
        """
        try:
            if data is None or data.empty:
                return 0

            # Check if this looks like complex SQL that Pandas eval can't handle
            if "CASE WHEN" in formula.upper() or " OVER " in formula.upper():
                logger.warning(f"Formula '{formula}' contains complex SQL syntax not supported by Pandas eval. Returning 0.")
                return 0

            # 1. Parse Fields & Translate SQL logic to Python
            parsed_formula = self._parse_formula(formula, data, context)
            
            # 2. Context Setup
            # Optimized: Create context once
            clean_columns = {
                col.replace(" ", "_").replace("-", "_"): data[col] 
                for col in data.columns
            }
            
            safe_context = {
                "__builtins__": {}, 
                "data": data,
                "series": data, 
                "df": data,
                **self.functions,
                **(context or {}),
                **clean_columns
            }
            
            # 3. Evaluate - FIX: Handle groupby formulas properly
            try:
                # Try direct evaluation first
                result = eval(parsed_formula, safe_context)
            except Exception as eval_error:
                # If eval fails, try to execute as a pandas expression
                logger.debug(f"Direct eval failed, trying pandas expression: {eval_error}")
                
                # Handle common groupby patterns
                if "groupby" in parsed_formula.lower() and "sum()" in parsed_formula.lower():
                    # Extract column names from the formula
                    match = re.search(r"groupby\('([^']+)'\)\['([^']+)'\]\.sum\(\)", parsed_formula)
                    if match:
                        group_col = match.group(1)
                        value_col = match.group(2)
                        if group_col in data.columns and value_col in data.columns:
                            result = data.groupby(group_col)[value_col].sum()
                        else:
                            result = 0
                    else:
                        result = 0
                elif "pct_change" in parsed_formula.lower() and "mean()" in parsed_formula.lower():
                    # Handle the specific error from logs
                    match = re.search(r"groupby\('([^']+)'\)\['([^']+)'\]\.sum\(\)\.pct_change\(\)\.mean\(\)", parsed_formula)
                    if match:
                        group_col = match.group(1)
                        value_col = match.group(2)
                        if group_col in data.columns and value_col in data.columns:
                            daily_sums = data.groupby(group_col)[value_col].sum()
                            if len(daily_sums) > 1:
                                result = daily_sums.pct_change().mean()
                            else:
                                result = 0
                        else:
                            result = 0
                    else:
                        result = 0
                else:
                    result = 0
            
            # 4. Handle Result Types (Ensure scalar return for KPIs)
            if isinstance(result, pd.Series):
                # If it's a Series with one value, extract it
                if len(result) == 1:
                    return result.iloc[0]
                else:
                    return result.sum()
            elif isinstance(result, (np.ndarray, list)):
                return np.sum(result)
            
            return result if result is not None else 0
            
        except Exception as e:
            if "syntax" not in str(e).lower():
                logger.error(f"Formula evaluation failed for '{formula}': {str(e)}")
            return 0

    def _parse_formula(self, formula: str, data: pd.DataFrame, context: Dict[str, Any] = None) -> str:
        """Parse formula and replace field references."""
        # 0. Pre-processing: Translate SQL to Python
        formula = self._translate_sql_logic(formula)
        
        # Mapping of clean column names to actual column names
        col_map = {c.lower().strip().replace(" ", ""): c for c in data.columns}
        
        def replace_field(match):
            original_ref = match.group(1)
            clean_ref = original_ref.lower().strip().replace(" ", "")
            
            if original_ref in data.columns:
                return f"data['{original_ref}']"
            elif clean_ref in col_map:
                actual_col = col_map[clean_ref]
                return f"data['{actual_col}']"
            elif context and original_ref in context:
                return str(context[original_ref])
            else:
                return "0"
        
        formula = formula.strip()
        formula = formula.replace("%", "")
        
        return self.FIELD_PATTERN.sub(replace_field, formula)

    def _translate_sql_logic(self, formula: str) -> str:
        """Translate common SQL patterns generated by AI into Python/Numpy syntax."""
        # 1. Handle CASE WHEN
        formula = self.CASE_PATTERN.sub(r'np.where(\1, \2, \3)', formula)
        
        # 2. Strip SQL Window functions
        formula = self.OVER_PATTERN.sub('', formula)
        
        return formula

    # --- Robust Aggregation Functions ---
    def _sum(self, series):
        return series.sum(skipna=True) if hasattr(series, 'sum') else np.sum(series)
    
    def _average(self, series):
        return series.mean(skipna=True) if hasattr(series, 'mean') else np.mean(series)
    
    def _count(self, series):
        return series.count() if hasattr(series, 'count') else len(series)
    
    def _max(self, series):
        return series.max(skipna=True) if hasattr(series, 'max') else np.max(series)
    
    def _min(self, series):
        return series.min(skipna=True) if hasattr(series, 'min') else np.min(series)
    
    def _growth_rate(self, current, previous):
        try:
            curr_val = current.sum() if hasattr(current, 'sum') else current
            prev_val = previous.sum() if hasattr(previous, 'sum') else previous
            
            if prev_val == 0 or pd.isna(prev_val):
                return 0
            return ((curr_val - prev_val) / prev_val) * 100
        except:
            return 0
    
    def _cagr(self, start_val, end_val, periods):
        try:
            s_val = start_val.sum() if hasattr(start_val, 'sum') else start_val
            e_val = end_val.sum() if hasattr(end_val, 'sum') else end_val
            
            if s_val <= 0 or periods <= 0: 
                return 0
            return ((e_val / s_val) ** (1 / periods) - 1) * 100
        except:
            return 0

    def _year_over_year(self, current_data, previous_data):
        return self._growth_rate(current_data, previous_data)
    
    def _month_over_month(self, current_data, previous_data):
        return self._growth_rate(current_data, previous_data)
    
    def _forecast(self, data: pd.Series, periods: int = 12) -> List[float]:
        try:
            clean_data = data.dropna()
            if len(clean_data) < 2:
                 last_val = clean_data.iloc[-1] if len(clean_data) > 0 else 0
                 return [last_val] * periods

            x = np.arange(len(clean_data))
            y = clean_data.values
            slope, intercept = np.polyfit(x, y, 1)
            future_x = np.arange(len(clean_data), len(clean_data) + periods)
            forecast_values = slope * future_x + intercept
            return forecast_values.tolist()
        except Exception:
            return [0.0] * periods
        
    def _variance(self, series):
        return series.var() if hasattr(series, 'var') else np.var(series)
    
    def _stddev(self, series):
        return series.std() if hasattr(series, 'std') else np.std(series)
    
    def _percentile(self, series, percentile):
        try:
            return np.percentile(series.dropna(), percentile)
        except:
            return 0
    
    def _rank(self, series):
        return series.rank()