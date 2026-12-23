# core_data_transformation/core_data_utils/file_processor.py
import pandas as pd
import numpy as np
import io
import json
from typing import Dict, Any, List, Tuple, Optional
from datetime import datetime
import tempfile
import os

from ..constants import HEADER_KEYWORDS
from utils.logger import logger
from utils.watsonx import ai_service
from ..prompts import HEADER_DETECTION_PROMPT
from utils.json_utils import json_extractor
from utils.dataframe_utils import dataframe_utils

class FileProcessor:
    """Enhanced file processor with robust AI-powered header detection"""
    
    @staticmethod
    def read_and_preprocess_file(file_content: bytes, source_type: str, file_name: str, sample_size=10) -> Tuple[pd.DataFrame, int]:
        """Read and preprocess file with robust AI-powered header detection"""
        try:
            if source_type.lower() in ['excel', 'xlsx', 'xls']:
                return FileProcessor._process_excel_with_ai(file_content, file_name)
            elif source_type.lower() == 'csv':
                return FileProcessor._process_csv_with_ai(file_content, file_name)
            else:
                raise ValueError(f"Unsupported file type: {source_type}")
        except Exception as e:
            logger.error(f"File processing failed: {e}")
            # Enhanced fallback to basic processing
            try:
                if source_type.lower() in ['excel', 'xlsx', 'xls']:
                     df = pd.read_excel(io.BytesIO(file_content))
                else:
                    df = pd.read_csv(io.BytesIO(file_content))
                return df, 0
            except Exception as e2:
                logger.error(f"Fallback processing completely failed: {e2}")
                return pd.DataFrame(), 0

    @staticmethod
    def _process_excel_with_ai(file_content: bytes, file_name: str) -> Tuple[pd.DataFrame, int]:
        """Process Excel file with robust AI-powered header detection"""
        try:
             # Read Excel file into DataFrame without header initially
            excel_file = pd.ExcelFile(io.BytesIO(file_content))
            first_sheet = excel_file.sheet_names[0]
            df = pd.read_excel(excel_file, sheet_name=first_sheet, header=None)
            
            return FileProcessor._find_best_header_with_ai(df, file_name)
            
        except Exception as e:
            logger.error(f"Excel processing failed: {e}")
            # Fallback: try reading with default parameters
            df = pd.read_excel(io.BytesIO(file_content))
            return df, 0

    @staticmethod
    def _process_csv_with_ai(file_content: bytes, file_name: str) -> Tuple[pd.DataFrame, int]:
        """Process CSV file with robust AI-powered header detection"""
        try:
            # Read CSV into DataFrame without header initially
            df = pd.read_csv(io.BytesIO(file_content), header=None, encoding_errors='ignore')
            return FileProcessor._find_best_header_with_ai(df, file_name)
            
        except Exception as e:
            logger.error(f"CSV processing failed: {e}")
            # Fallback: try reading with default parameters
            df = pd.read_csv(io.BytesIO(file_content), encoding_errors='ignore')
            return df, 0

    @staticmethod
    def _find_best_header_with_ai(df: pd.DataFrame, file_name: str) -> Tuple[pd.DataFrame, int]:
        """Use robust AI to find the best header row with comprehensive fallbacks"""
        if df.empty:
            return df, 0

        try:
            # Sample more rows for better AI analysis
            sample_rows = min(20, len(df))
            candidate_rows = df.head(sample_rows)
            
            candidate_data = []
            
            # Prepare candidate data with enhanced metadata - USING UNIFIED UTILITY
            for i, row in candidate_rows.iterrows():
                try:
                    # Convert row to serializable format FIRST using shared utility
                    safe_row = {}
                    for col_idx, value in row.items():
                        safe_row[str(col_idx)] = dataframe_utils.make_value_serializable(value)

                    row_analysis = {
                        "row_index": int(i),
                        "data": safe_row,
                        "data_types": FileProcessor._analyze_row_data_types(row),
                        "empty_cells": int(row.isna().sum()),
                        "numeric_cells": int(pd.to_numeric(row, errors='coerce').notna().sum()),
                        "string_cells": int((row.astype(str).str.len() > 0).sum())
                    }
                    candidate_data.append(row_analysis)
                except Exception as e:
                    logger.warning(f"Failed to serialize row {i}: {e}")
                    continue

            if not candidate_data:
                logger.warning("No valid candidate data for AI analysis")
                return FileProcessor._enhanced_fallback_header_detection(df, file_name)

            # Use enhanced AI prompt for header detection
            enhanced_prompt = HEADER_DETECTION_PROMPT.format(
                file_name=file_name,
                total_rows=len(df),
                total_columns=len(df.columns),
                sample_candidates=json.dumps(candidate_data, indent=2),
                column_names=[str(col) for col in df.columns],
                sample_size=sample_rows
            )
            
            try:
                response = ai_service.generate_response(enhanced_prompt, "enhanced_header_detection")
                
                analysis_result = json_extractor.extract_json_from_response(response, "header_detection")
                
                # Enhanced validation of AI response
                if not analysis_result or 'recommended_header_row' not in analysis_result:
                    logger.warning("AI header detection returned invalid response, using enhanced fallback")
                    return FileProcessor._enhanced_fallback_header_detection(df, file_name)
                
                header_row = analysis_result.get("recommended_header_row", 0)
                confidence = analysis_result.get("confidence", 0.0)
                
                # Validate header row is within bounds and reasonable
                if header_row >= len(df) or header_row < 0:
                    logger.warning(f"AI suggested invalid header row {header_row}, using fallback")
                    return FileProcessor._enhanced_fallback_header_detection(df, file_name)
                
                logger.info(f"🤖 AI Header Analysis: Row {header_row} (confidence: {confidence:.2f})")
                
                # Read with recommended header
                header_df = df.copy()
                if header_row > 0:
                    # New header is at header_row, data starts at header_row + 1
                    new_header = df.iloc[header_row]
                    header_df = df.iloc[header_row + 1:].copy()
                    header_df.columns = new_header
                    header_df = header_df.reset_index(drop=True)
                else:
                    # Header is at row 0, data starts at row 1
                    new_header = df.iloc[header_row]
                    header_df = df.iloc[header_row + 1:].copy()
                    header_df.columns = new_header
                    header_df = header_df.reset_index(drop=True)
               
                # USE UNIFIED UTILITY FOR CLEANING
                header_df = dataframe_utils.clean_dataframe(header_df)
                header_df = FileProcessor._ensure_serializable_columns(header_df)
                
                return header_df, header_row
        
            except Exception as e:
                logger.error(f"AI header detection failed: {e}")
                return FileProcessor._enhanced_fallback_header_detection(df, file_name)
           
        except Exception as e:
            logger.error(f"File processing failed: {e}")
            return FileProcessor._enhanced_fallback_header_detection(df, file_name)

    @staticmethod
    def _enhanced_fallback_header_detection(df: pd.DataFrame, file_name: str) -> Tuple[pd.DataFrame, int]:
        """Enhanced fallback header detection with multiple strategies"""
        logger.info(f"Using enhanced fallback header detection for {file_name}")
        
        # Simplified strategy list
        strategies = [
            FileProcessor._strategy_pattern_based,
            FileProcessor._strategy_data_type_analysis,
            FileProcessor._strategy_first_row_default
        ]
       
        best_df = None
        best_row = 0
        best_score = -1
        
        for strategy in strategies:
            try:
                df_candidate, row, score = strategy(df)
                if score > best_score:
                    best_df = df_candidate
                    best_row = row
                    best_score = score
            except Exception as e:
                logger.debug(f"Strategy {strategy.__name__} failed: {e}")
                continue
        
        if best_df is not None and best_score > 0.3:
            logger.info(f"Enhanced fallback selected row {best_row} with score {best_score:.2f}")
            return best_df, best_row
        
        # Ultimate fallback
        logger.info("Using ultimate fallback: first row with generated column names")
        fallback_df = df.copy()
        fallback_df.columns = [f"col_{i}" for i in range(len(df.columns))]
        fallback_df = dataframe_utils.clean_dataframe(fallback_df)
        return fallback_df, 0

    @staticmethod
    def _strategy_pattern_based(df: pd.DataFrame) -> Tuple[pd.DataFrame, int, float]:
        """Pattern-based header detection strategy"""
        best_row = -1
        best_score = -1
        
        # Check first 10 rows for header patterns
        # Consolidates "Pattern Based" and "Header Keywords" strategies
        for i in range(min(10, len(df))):
            row = df.iloc[i]
            score = FileProcessor._score_header_likelihood(row)
            
            if score > best_score:
                best_row = i
                best_score = score
        
        if best_row >= 0 and best_score > 0.3:
            # Data starts at best_row + 1
            new_header = df.iloc[best_row]
            header_df = df.iloc[best_row + 1:].copy()
            header_df.columns = new_header
            header_df = header_df.reset_index(drop=True)
            
            header_df = dataframe_utils.clean_dataframe(header_df)
            header_df = FileProcessor._ensure_serializable_columns(header_df)
            return header_df, best_row, best_score
        
        return df, 0, 0.0

    @staticmethod
    def _strategy_data_type_analysis(df: pd.DataFrame) -> Tuple[pd.DataFrame, int, float]:
        """Data type analysis strategy"""
        if len(df) < 2:
            return df, 0, 0.0
        
        best_row = 0
        best_score = 0.0
        
        # Analyze data type consistency across rows
        for i in range(min(5, len(df))):
            # Check if this row has consistent string types (likely header)
            row_types = df.iloc[i].apply(lambda x: type(x).__name__).value_counts()
            string_ratio = row_types.get('str', 0) / len(df.columns) if len(df.columns) > 0 else 0
            
            # Check next row for data consistency (should be different from header)
            if i + 1 < len(df):
                next_row_types = df.iloc[i + 1].apply(lambda x: type(x).__name__).value_counts()
                next_string_ratio = next_row_types.get('str', 0) / len(df.columns) if len(df.columns) > 0 else 0
                
                # High score if current is mostly string and next is mostly NOT string
                score = string_ratio * (1 - next_string_ratio)
                 
                if score > best_score:
                    best_row = i
                    best_score = score
        
        if best_score > 0.4:
            # Data starts at best_row + 1
            new_header = df.iloc[best_row]
            header_df = df.iloc[best_row + 1:].copy()
            header_df.columns = new_header
            header_df = header_df.reset_index(drop=True)
            
            header_df = dataframe_utils.clean_dataframe(header_df)
            header_df = FileProcessor._ensure_serializable_columns(header_df)
            return header_df, best_row, best_score
        
        return df, 0, 0.0

    @staticmethod
    def _strategy_first_row_default(df: pd.DataFrame) -> Tuple[pd.DataFrame, int, float]:
        """Default to first row strategy"""
        # Data starts at row 1
        new_header = df.iloc[0]
        header_df = df.iloc[1:].copy()
        header_df.columns = new_header
        header_df = header_df.reset_index(drop=True)

        header_df.columns = [f"column_{i}" for i in range(len(df.columns))]
        header_df = dataframe_utils.clean_dataframe(header_df)
        return header_df, 0, 0.5

    @staticmethod
    def _score_header_likelihood(row: pd.Series) -> float:
        """
        Score how likely a row is to be a header.
        Combines string density, uniqueness, and keyword matching.
        """
        score = 0.0
        
        # Check for string content (headers are usually strings)
        string_count = row.apply(lambda x: isinstance(x, str)).sum()
        string_ratio = string_count / len(row) if len(row) > 0 else 0
        score += string_ratio * 0.4
        
        # Check for header-like keywords
        row_text = ' '.join([str(x).lower() for x in row if pd.notna(x)])
        keyword_matches = sum(1 for keyword in HEADER_KEYWORDS if keyword in row_text)
        # Cap keyword bonus
        score += min((keyword_matches / max(len(row), 1)) * 0.5, 0.4)
        
        # Check for unique values (headers must be unique)
        if len(row) > 0:
            unique_ratio = row.nunique() / len(row)
            score += unique_ratio * 0.2
        
        return score

    @staticmethod
    def _analyze_row_data_types(row: pd.Series) -> Dict[str, str]:
        """Analyze data types in a row for enhanced header detection"""
        type_analysis = {}
        
        for idx, value in row.items():
            # Use unified utility for safe serialization handling
            safe_val = dataframe_utils.make_value_serializable(value)
            
            if safe_val is None:
                type_analysis[str(idx)] = "empty"
            elif isinstance(safe_val, int):
                type_analysis[str(idx)] = "integer"
            elif isinstance(safe_val, float):
                type_analysis[str(idx)] = "float"
            elif isinstance(safe_val, bool):
                type_analysis[str(idx)] = "boolean"
            elif isinstance(value, (datetime, pd.Timestamp)):
                type_analysis[str(idx)] = "datetime"
            elif isinstance(safe_val, str):
                # Specific check for numeric-strings (common in CSVs)
                cleaned = safe_val.replace('.', '').replace(',', '').replace('-', '')
                if cleaned.isdigit():
                    type_analysis[str(idx)] = "numeric_string"
                else:
                    # Check for date-string
                    try:
                        pd.to_datetime(safe_val, errors='raise')
                        type_analysis[str(idx)] = "date_string"
                    except:
                        type_analysis[str(idx)] = "text_string"
            else:
                type_analysis[str(idx)] = "unknown"
            
        return type_analysis

    @staticmethod
    def _ensure_serializable_columns(df: pd.DataFrame) -> pd.DataFrame:
        """Ensure all column names are serializable strings"""
        df = df.copy()
        
        # Convert column names to strings and handle duplicates
        new_columns = []
        for i, col in enumerate(df.columns):
            if pd.isna(col):
                new_columns.append(f"column_{i}")
            elif isinstance(col, (datetime, pd.Timestamp)):
                new_columns.append(col.isoformat())
            else:
                new_columns.append(str(col).strip())
        
        df.columns = new_columns
        
        # USE UNIFIED UTILITY FOR DATA SERIALIZATION
        for col in df.columns:
            df[col] = df[col].apply(dataframe_utils.make_value_serializable)
        
        return df