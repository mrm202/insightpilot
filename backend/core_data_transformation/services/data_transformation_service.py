# core_data_transformation/services/data_transformation_service.py
import json
import pandas as pd
import numpy as np
from sqlalchemy.orm import Session
from typing import Dict, Any, List, Tuple

from ..schemas import SchemaMapping, EntityDetectionResult
from ..core_data_utils.transformation_utils import transformation_utils
from .base_service import BaseService
from utils.logger import logger

class DataTransformationService(BaseService):
    """
    Service responsible for executing data transformations on DataFrames.
    strictly low-level operations; does NOT import IngestionService.
    """

    def __init__(self, db: Session):
        super().__init__(db)

    def apply_transformations_with_ai_mapping(
        self, 
        df: pd.DataFrame, 
        mappings: List[SchemaMapping], 
        analysis: EntityDetectionResult
    ) -> Tuple[pd.DataFrame, List[SchemaMapping]]:
        """
        Enhanced to preserve correct column names and avoid creating duplicates.
        """
        transformed_df = df.copy()
        enhanced_mappings = mappings.copy()
        
        try:
            logger.info("Applying AI-guided transformations...")
            
            # 1. Apply Transformation Rules
            for mapping in mappings:
                if not mapping.transformation_rules:
                    continue
                    
                transformed_df = transformation_utils.apply_standard_transformations(
                    transformed_df, 
                    mapping.transformation_rules
                )

            # 2. Standardize Column Names WITHOUT creating duplicates
            primary_mapping = next((m for m in mappings if m.is_primary), mappings[0] if mappings else None)
            
            if primary_mapping and primary_mapping.field_mappings:
                final_rename_map = {}
                
                for source, target in primary_mapping.field_mappings.items():
                    # Skip if source column doesn't exist
                    if source not in transformed_df.columns:
                        # Try case-insensitive match
                        matching_cols = [col for col in transformed_df.columns if col.lower() == source.lower()]
                        if not matching_cols:
                            logger.warning(f"Source column '{source}' not found in dataframe for entity '{primary_mapping.entity}'")
                            continue
                        actual_source = matching_cols[0]
                    else:
                        actual_source = source
                    
                    # CRITICAL FIX: Don't rename if the target already exists with correct data
                    if target in transformed_df.columns and target != actual_source:
                        # Check if this is the same data
                        try:
                            if transformed_df[actual_source].equals(transformed_df[target]):
                                # Same data, don't create duplicate
                                continue
                        except:
                            pass
                    
                    # For foreign keys, ensure we use the correct column name
                    if target.endswith('_id') and target != 'id_external':
                        # This is a foreign key - use exact column name
                        final_rename_map[actual_source] = target
                    else:
                        # For other columns, check if we should preserve existing name
                        existing_cols = [col for col in transformed_df.columns if col.lower() == target.lower()]
                        if existing_cols and existing_cols[0] != actual_source:
                            # Use existing column name
                            final_rename_map[actual_source] = existing_cols[0]
                        else:
                            final_rename_map[actual_source] = target
                
                # Apply rename only if needed
                if final_rename_map:
                    # Filter out renames where source and target are the same
                    final_rename_map = {k: v for k, v in final_rename_map.items() if k != v}
                    
                    if final_rename_map:
                        transformed_df = transformed_df.rename(columns=final_rename_map)
                        
                        # Update the mapping object
                        primary_mapping.field_mappings = {
                            k: final_rename_map.get(k, v) for k, v in primary_mapping.field_mappings.items()
                        }
            
            # 3. Remove duplicate columns created by previous logic
            transformed_df = self._remove_duplicate_columns(transformed_df)
            
            # 4. Ensure proper data types for foreign key columns
            for mapping in mappings:
                for fk in mapping.foreign_key_relations:
                    if hasattr(fk, 'source_column'):
                        source_col = fk.source_column
                        
                        # Find the mapped column
                        mapped_col = mapping.field_mappings.get(source_col)
                        if mapped_col and mapped_col in transformed_df.columns:
                            # Convert to string for FK resolution
                            try:
                                transformed_df[mapped_col] = transformed_df[mapped_col].astype(str)
                            except Exception:
                                pass
            
            logger.info(f"Transformations applied. Shape: {transformed_df.shape}")
            logger.info(f"Columns after transformation: {list(transformed_df.columns)}")
            
            return transformed_df, enhanced_mappings

        except Exception as e:
            logger.error(f"Error applying transformations: {e}", exc_info=True)
            return df, mappings

    def _remove_duplicate_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """Remove duplicate columns from dataframe"""
        # Find columns with similar names
        columns = list(df.columns)
        to_drop = []
        
        for i, col1 in enumerate(columns):
            for j, col2 in enumerate(columns[i+1:], i+1):
                if col1.lower().replace('_', '') == col2.lower().replace('_', ''):
                    # Check which one to keep
                    if 'original_' in col2:
                        to_drop.append(col2)
                    elif col1.endswith('_id') and not col2.endswith('_id'):
                        to_drop.append(col2)
                    elif len(col1) < len(col2):
                        to_drop.append(col2)
        
        if to_drop:
            df = df.drop(columns=to_drop)
            logger.info(f"Removed duplicate columns: {to_drop}")
        
        return df