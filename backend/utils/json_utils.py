# utils/json_utils.py
import json
import re
import ast
from typing import Dict, Any, List, Optional, Union
from utils.logger import logger
import pandas as pd
import numpy as np
from datetime import datetime, date, time, timedelta
from decimal import Decimal
from enum import Enum as PyEnum
from uuid import UUID

class JSONExtractor:
    """Unified JSON extraction with multiple fallback strategies and robust repair"""
    
    @staticmethod
    def extract_json_from_response(response: str, context: str = "unknown") -> Union[Dict[str, Any], List[Any]]:
        """
        Extract JSON from AI response with multiple fallback strategies.
        Args:
            response: Raw AI response string
            context: Context for logging
            
        Returns:
            Extracted JSON as dictionary or list, empty dict if extraction fails
        """
        if not response or not isinstance(response, str):
            logger.warning(f"Empty or invalid response in {context}")
            return {}
        
        # Strategy 1: Direct JSON parsing
        result = JSONExtractor._try_direct_json(response, context)
        if result is not None:
            return result
        
        # Strategy 2: Extract JSON from markdown code blocks (Enhanced)
        result = JSONExtractor._extract_from_markdown(response, context)
        if result is not None:
            return result
        
        # Strategy 3: Stack-based brace matching (Handles nested structures better than regex)
        result = JSONExtractor._extract_with_brace_matching(response, context)
        if result is not None:
            return result
        
        # Strategy 4: Repair and Parse (New Robust Strategy)
        result = JSONExtractor._repair_and_parse(response, context)
        if result is not None:
            return result

        # Strategy 5: Extract JSON using regex patterns (Last resort for simple structures)
        result = JSONExtractor._extract_with_regex(response, context)
        if result is not None:
            return result
        
        # Strategy 6: Safe Python literal evaluation
        result = JSONExtractor._try_literal_eval(response, context)
        if result is not None:
            return result
        
        logger.warning(f"All JSON extraction strategies failed for {context}")
        return {}
    
    @staticmethod
    def _try_direct_json(response: str, context: str) -> Optional[Union[Dict, List]]:
        """Try direct JSON parsing"""
        try:
            return json.loads(response.strip())
        except json.JSONDecodeError:
            return None
    
    @staticmethod
    def _extract_from_markdown(response: str, context: str) -> Optional[Union[Dict, List]]:
        """Extract JSON from markdown code blocks using robust regex"""
        try:
            cleaned = response.strip()
            
            # Robust Regex for ```json ... ``` blocks
            # Finds ALL blocks, then tries to parse them. Prioritizes the largest block or last block.
            json_block_pattern = r'```(?:json)?\s*(.*?)\s*```'
            matches = re.findall(json_block_pattern, cleaned, re.DOTALL | re.IGNORECASE)
            
            valid_jsons = []
            for match in matches:
                content = match.strip()
                # Skip if obviously not JSON (e.g., Python code)
                if not (content.startswith('{') or content.startswith('[')):
                    continue
                    
                try:
                    parsed = json.loads(content)
                    valid_jsons.append(parsed)
                except json.JSONDecodeError:
                    # Try repairing the content inside the block
                    repaired = JSONExtractor._repair_json_string(content)
                    if repaired:
                        valid_jsons.append(repaired)

            if valid_jsons:
                # Heuristic: The most complex object (longest string representation) is usually the payload
                # Or if explicit "Corrected Mappings" is likely the last one.
                # We return the longest valid JSON found.
                return max(valid_jsons, key=lambda x: len(str(x)))

            return None
        except Exception:
            return None

    @staticmethod
    def _extract_with_brace_matching(response: str, context: str) -> Optional[Union[Dict, List]]:
        """Extract JSON using stack-based brace matching to handle deep nesting"""
        try:
            text = response.strip()
            candidates = []
            
            # Find all starting braces/brackets
            start_indices = [i for i, char in enumerate(text) if char in ['{', '[']]
            
            for start in start_indices:
                opening = text[start]
                closing = '}' if opening == '{' else ']'
                
                brace_count = 0
                in_string = False
                escape = False
                
                for i in range(start, len(text)):
                    char = text[i]
                    
                    if char == '"' and not escape:
                        in_string = not in_string
                    
                    if not in_string:
                        if char == opening:
                            brace_count += 1
                        elif char == closing:
                            brace_count -= 1
                            
                        if brace_count == 0:
                            # Potential complete JSON object
                            candidate = text[start:i+1]
                            candidates.append(candidate)
                            break
                    
                    if char == '\\' and not escape:
                        escape = True
                    else:
                        escape = False
            
            # Try to parse candidates, starting with the longest
            candidates.sort(key=len, reverse=True)
            
            for candidate in candidates:
                try:
                    return json.loads(candidate)
                except json.JSONDecodeError:
                    # Try repair
                    repaired = JSONExtractor._repair_json_string(candidate)
                    if repaired:
                        return repaired
                    continue
                    
            return None
            
        except Exception as e:
            return None

    @staticmethod
    def _repair_and_parse(response: str, context: str) -> Optional[Union[Dict, List]]:
        """Attempt to repair common LLM JSON errors and parse"""
        # 1. Remove comments
        txt = re.sub(r'//.*', '', response) # Single line
        txt = re.sub(r'/\*.*?\*/', '', txt, flags=re.DOTALL) # Multi line
        
        # 2. Extract potential JSON part if mixed with text
        # Look for first { or [ and last } or ]
        match_obj = re.search(r'(\{.*\}|\[.*\])', txt, re.DOTALL)
        if match_obj:
            txt = match_obj.group(1)
            
        return JSONExtractor._repair_json_string(txt)

    @staticmethod
    def _repair_json_string(json_str: str) -> Optional[Union[Dict, List]]:
        """
        Aggressively repair a JSON string.
        Handles: trailing commas, single quotes, unquoted keys, comments.
        """
        try:
            # First attempt: strict parse
            return json.loads(json_str)
        except json.JSONDecodeError:
            pass
            
        try:
            txt = json_str
            # Remove comments (C-style)
            txt = re.sub(r'//.*?\n', '\n', txt)
            
            # Replace single quotes with double quotes (naïve but effective for simple cases)
            # Avoid replacing apostrophes in text (hard to do perfectly with regex, but this covers 'key': 'value')
            # This regex looks for ' surrounded by whitespace or structural chars
            # txt = re.sub(r"(?<=[\s{\[,:])'(?=[^']*')|'(?=[\s}\],:])", '"', txt)
            
            # Remove trailing commas (before closing brackets)
            txt = re.sub(r',\s*([\]}])', r'\1', txt)
            
            return json.loads(txt)
        except json.JSONDecodeError:
            pass

        # Use Python's ast.literal_eval as a fallback for single-quoted JSON-like strings (Python dicts)
        try:
            val = ast.literal_eval(json_str)
            if isinstance(val, (dict, list)):
                return val
        except:
            pass
            
        return None
    
    @staticmethod
    def _extract_with_regex(response: str, context: str) -> Optional[Union[Dict, List]]:
        """Extract JSON using regex patterns"""
        try:
            # Pattern for JSON object
            json_object_pattern = r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}'
            match = re.search(json_object_pattern, response, re.DOTALL)
            if match:
                return json.loads(match.group())
            
            # Pattern for JSON array
            json_array_pattern = r'\[[^\[\]]*(?:\[[^\[\]]*\][^\[\]]*)*\]'
            match = re.search(json_array_pattern, response, re.DOTALL)
            if match:
                return json.loads(match.group())
            
            return None
        except (json.JSONDecodeError, re.error):
            return None
    
    @staticmethod
    def _try_literal_eval(response: str, context: str) -> Optional[Union[Dict, List]]:
        """Try safe Python literal evaluation"""
        try:
            dict_pattern = r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}'
            match = re.search(dict_pattern, response, re.DOTALL)
            
            if match:
                parsed = ast.literal_eval(match.group())
                if isinstance(parsed, dict):
                    return parsed
        except (ValueError, SyntaxError, MemoryError):
            pass
        
        return None
    
    @staticmethod
    def extract_json_array_from_response(response: str, context: str = "unknown") -> List[Dict[str, Any]]:
        """
        Extract JSON array from AI response.
        """
        extracted = JSONExtractor.extract_json_from_response(response, context)
        
        # If we got a dict but need an array, check for common array keys
        if isinstance(extracted, dict):
            # Check for common wrapper keys
            for key in ['mappings', 'results', 'data', 'items', 'anomalies', 'issues', 'validated_mappings']:
                if key in extracted and isinstance(extracted[key], list):
                    return extracted[key]
            
            # If the dict looks like a single item of the array (e.g. single mapping), wrap it
            return [extracted]
        
        if isinstance(extracted, list):
            return extracted
        
        # Try specific array regex if main extraction returned None
        try:
            json_array_pattern = r'\[\s*\{.*?\}\s*\]'
            match = re.search(json_array_pattern, response, re.DOTALL)
            if match:
                return json.loads(match.group())
        except:
            pass

        return []

    @staticmethod
    def make_data_serializable(data: Any) -> Any:
        """Convert data to JSON serializable format - enhanced version.

        Handles: Python primitives, numpy types, pandas types, Decimal,
        UUID, date/time variants, enums, bytes, sets, tuples, and more.
        """
        # --- Fast path: already JSON-native ---
        if data is None:
            return None
        if isinstance(data, (str, int, float, bool)):
            return data

        # --- Decimal (PostgreSQL NUMERIC / DECIMAL) ---
        if isinstance(data, Decimal):
            if data != data:  # Decimal('NaN')
                return None
            return int(data) if data == int(data) else float(data)

        # --- Numpy scalar types ---
        if isinstance(data, np.bool_):
            return bool(data)
        if isinstance(data, np.integer):
            return int(data)
        if isinstance(data, np.floating):
            return float(data) if not (np.isnan(data) or np.isinf(data)) else None
        if isinstance(data, np.complexfloating):
            return {"real": float(data.real), "imag": float(data.imag)}

        # --- Date / Time variants ---
        if isinstance(data, pd.Timestamp):
            return data.isoformat()
        if isinstance(data, datetime):
            return data.isoformat()
        if isinstance(data, date):
            return data.isoformat()
        if isinstance(data, time):
            return data.isoformat()
        if isinstance(data, (timedelta, pd.Timedelta)):
            return data.total_seconds()
        if isinstance(data, pd.Period):
            return str(data)

        # --- UUID ---
        if isinstance(data, UUID):
            return str(data)

        # --- Python enum ---
        if isinstance(data, PyEnum):
            return data.value

        # --- Bytes / bytearray ---
        if isinstance(data, (bytes, bytearray)):
            try:
                return data.decode("utf-8")
            except (UnicodeDecodeError, AttributeError):
                import base64
                return base64.b64encode(data).decode("ascii")

        # --- Pandas containers ---
        if isinstance(data, pd.Series):
            return data.apply(JSONExtractor.make_data_serializable).tolist()
        if isinstance(data, pd.DataFrame):
            try:
                from utils.dataframe_utils import dataframe_utils
                cleaned_df = dataframe_utils.clean_for_json_serialization(data)
                return cleaned_df.to_dict('records')
            except ImportError:
                return data.where(pd.notnull(data), None).to_dict('records')
        if isinstance(data, pd.Categorical):
            return [JSONExtractor.make_data_serializable(v) for v in data.tolist()]
        if isinstance(data, pd.Interval):
            return {"left": JSONExtractor.make_data_serializable(data.left),
                    "right": JSONExtractor.make_data_serializable(data.right)}

        # --- Collections ---
        if isinstance(data, dict):
            return {str(k): JSONExtractor.make_data_serializable(v) for k, v in data.items()}
        if isinstance(data, list):
            return [JSONExtractor.make_data_serializable(item) for item in data]
        if isinstance(data, (tuple, set, frozenset)):
            return [JSONExtractor.make_data_serializable(item) for item in data]

        # --- Numpy array ---
        if isinstance(data, np.ndarray):
            return [JSONExtractor.make_data_serializable(item) for item in data.tolist()]

        # --- pandas NA / NaT check (must come after container checks) ---
        try:
            if pd.isna(data):
                return None
        except (ValueError, TypeError):
            pass

        # --- Fallback ---
        try:
            if hasattr(data, 'tolist'):
                return JSONExtractor.make_data_serializable(data.tolist())
            # Attempt numeric conversion before falling back to str
            if hasattr(data, '__float__'):
                return float(data)
            if hasattr(data, '__int__'):
                return int(data)
            return str(data)
        except Exception:
            return None

    @staticmethod
    def serialize_plotly_figure(fig_dict: Dict[str, Any]) -> Dict[str, Any]:
        """Ensure Plotly figure dictionary is JSON serializable"""
        def clean_plotly_data(obj):
            if isinstance(obj, dict):
                return {k: clean_plotly_data(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [clean_plotly_data(item) for item in obj]
            elif isinstance(obj, (np.integer, np.int64, np.int32)):
                return int(obj)
            elif isinstance(obj, (np.floating, np.float64, np.float32)):
                return float(obj) if not (np.isnan(obj) or np.isinf(obj)) else None
            elif isinstance(obj, np.ndarray):
                return [clean_plotly_data(item) for item in obj.tolist()]
            elif pd.isna(obj):
                return None
            else:
                return obj
        
        return clean_plotly_data(fig_dict)

# Singleton instance
json_extractor = JSONExtractor()