# core_data_transformation/services/ai_mapping_service.py
import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional, Union
from sqlalchemy.orm import Session
from sqlalchemy import inspect
import json
from datetime import datetime
import re

from utils.watsonx import ai_service
from utils.logger import logger
from utils.json_utils import json_extractor
from utils.dataframe_utils import dataframe_utils
from difflib import get_close_matches

from ..schemas import SchemaMapping, EntityDetectionResult, DynamicEntitySchema, ForeignKeyRelation
from ..constants import TYPE_INFERENCE_PATTERNS, get_table_name

from ..prompts import (
    DATA_STRUCTURE_ANALYSIS_PROMPT,
    TRANSFORMATION_STRATEGY_PROMPT,
    FAST_ENTITY_CLASSIFICATION_PROMPT,
    ENHANCED_SCHEMA_MAPPING_PROMPT,
    COLUMN_MAPPING_VALIDATION_PROMPT,
    COLUMN_SEMANTIC_ANALYSIS_PROMPT
)

class AIMappingService:
    def __init__(self, db: Session):
        self.db = db
        self.inspector = inspect(db.bind)
    
    def analyze_data_structure(self, df: pd.DataFrame, file_name: str = None) -> EntityDetectionResult:
        """Generic entity analysis that works for ANY data type"""
        
        # Prepare sample data
        serializable_sample_data = dataframe_utils.prepare_dataframe_for_ai(df, 10)
        
        # Get ALL existing tables
        existing_tables = self.get_existing_tables()
        
        prompt = DATA_STRUCTURE_ANALYSIS_PROMPT.format(
            file_name=file_name or 'Unknown',
            data_shape=f"{df.shape[0]} rows, {df.shape[1]} columns",
            columns=list(df.columns),
            existing_tables=json.dumps(existing_tables), 
            sample_data=json.dumps(serializable_sample_data, indent=2)
        )

        try:
            response = ai_service.generate_response(prompt, "generic_entity_analysis")
            
            # Log the AI Response
            logger.info(f"[I] watsonx: OpenAI Response for generic_entity_analysis: {response}")

            result = json_extractor.extract_json_from_response(response, "entity_analysis")
            
            if not result.get("top_3_entity_suggestions") and not result.get("top_5_entity_suggestions"):
                result["top_5_entity_suggestions"] = self._infer_entities_from_data(df)
            
            suggestions = result.get("top_5_entity_suggestions") or result.get("top_3_entity_suggestions") or []
            
            if not result.get("primary_entity_recommendation") and suggestions:
                result["primary_entity_recommendation"] = suggestions[0]
            
            detection_result = EntityDetectionResult(
                top_3_entity_suggestions=suggestions[:5],
                primary_entity_recommendation=result.get("primary_entity_recommendation", "GenericEntity"),
                confidence_score=result.get("confidence_score", 0.5),
                reasoning=result.get("reasoning", "AI analysis completed"),
                entity_identification=result.get("entity_identification", ["generic"]),
                entity_properties=result.get("entity_properties", {}),
                schema_hints=result.get("schema_hints", {})
            )
            
            return detection_result
            
        except Exception as e:
            logger.error(f"AI entity analysis failed: {e}", exc_info=True)
            return self._get_generic_fallback_analysis(df)
    
    def analyze_columns(self, df: pd.DataFrame, file_name: str) -> Dict[str, Any]:
        """
        Perform detailed column analysis using AI.
        Identifies semantic meaning, data types, and potential PII.
        Guarantees a dictionary return to prevent downstream failures.
        """
        try:
            # Prepare sample
            sample_data = dataframe_utils.prepare_dataframe_for_ai(df, 5)
            columns = list(df.columns)
            
            # Construct prompt using the standardized template
            prompt = COLUMN_SEMANTIC_ANALYSIS_PROMPT.format(
                file_name=file_name or 'unknown',
                columns=columns,
                sample_data=json.dumps(sample_data, indent=2, default=str)
            )
            
            response = ai_service.generate_response(prompt, "column_analysis")
            result = json_extractor.extract_json_from_response(response)
            
            # Robust Fallback Check
            if not result or not isinstance(result, dict) or "column_analysis" not in result:
                logger.warning("AI returned empty column analysis, using constructed fallback.")
                fallback = {
                    "column_analysis": {
                        c: {
                            "description": "Unknown", 
                            "sql_type": "VARCHAR", 
                            "is_pii": False,
                            "quality_note": None
                        } for c in columns
                    },
                    "summary": "AI analysis returned incomplete data."
                }
                return fallback
                
            return result
        except Exception as e:
            logger.error(f"Column analysis failed: {e}")
            # Return valid empty structure on error to prevent pipeline crash
            return {
                "column_analysis": {
                    c: {
                        "description": "Analysis Failed",
                        "sql_type": "VARCHAR",
                        "is_pii": False,
                        "quality_note": str(e)
                    } for c in df.columns
                },
                "summary": "Analysis failed due to internal error."
            }

    def _infer_entities_from_data(self, df: pd.DataFrame) -> List[str]:
        """Infer entity types from column patterns"""
        columns = list(df.columns)
        prompt = FAST_ENTITY_CLASSIFICATION_PROMPT.format(columns=str(columns))
        
        try:
            response = ai_service.generate_response(prompt, "fast_entity_classification")
            result = json_extractor.extract_json_from_response(response)
            
            suggestions = result.get("top_3_suggestions", [])
            if suggestions:
                return suggestions
            
        except Exception as e:
            entities = []
            col_names = [c.lower() for c in df.columns]
            
            if any('customer' in c or 'client' in c for c in col_names): entities.append("Customer")
            if any('invoice' in c or 'bill' in c for c in col_names): entities.append("Invoice")
            if any('product' in c or 'item' in c for c in col_names): entities.append("Product")
            if any('order' in c for c in col_names): entities.append("Order")
            if any('employee' in c for c in col_names): entities.append("Employee")
            if any('supplier' in c for c in col_names): entities.append("Supplier")
            
            if not entities:
                entities = ["GenericEntity", "BusinessRecord", "DataPoint"]
            
            return entities[:3]
        
    def generate_schema_mappings(self, analysis: EntityDetectionResult, sample_data: List[Dict], file_name: str = None, column_analysis: Dict[str, Any] = None) -> List[SchemaMapping]:
        """
        Generate schema mappings using FULL database context to avoid hardcoding.
        Dynamically fetches table definitions, columns, and foreign keys.
        """
        if not isinstance(analysis, EntityDetectionResult):
            analysis = self._get_generic_fallback_analysis(pd.DataFrame(sample_data) if sample_data else pd.DataFrame())
        
        serializable_sample_data = dataframe_utils.prepare_dataframe_for_ai(pd.DataFrame(sample_data), len(sample_data))
        
        candidates = analysis.top_3_entity_suggestions
        # Use the hint provided by the earlier analysis step
        primary_hint = analysis.primary_entity_recommendation or "GenericEntity"
        
        if not candidates:
            candidates = [primary_hint]
        
        # --- Build Comprehensive Schema Context (Dynamic) ---
        existing_schema_context = {}
        try:
            table_names = self.inspector.get_table_names()
            for tn in table_names:
                if tn.startswith(('sqlite_', 'alembic')):
                    continue

                columns_info = []
                # Fetch Foreign Keys to understand relationships dynamically
                try:
                    fks = self.inspector.get_foreign_keys(tn)
                    fk_map = {fk['constrained_columns'][0]: fk['referred_table'] for fk in fks}
                except Exception:
                    fk_map = {}

                for col in self.inspector.get_columns(tn):
                    col_name = col['name']
                    col_info = {
                        'name': col_name,
                        'type': str(col['type']),
                        'is_primary_key': col.get('primary_key', False)
                    }
                    
                    # Annotate FKs so AI knows relationships
                    if col_name in fk_map:
                        col_info['is_foreign_key'] = True
                        col_info['target_table'] = fk_map[col_name]
                        col_info['lookup_field'] = 'id_external'
                    
                    columns_info.append(col_info)
                
                existing_schema_context[tn] = columns_info
                
        except Exception as e:
            logger.warning(f"Could not fetch detailed schema: {e}")
        
        # Prepare column analysis text for prompt
        column_analysis_text = "Not available"
        if column_analysis and 'column_analysis' in column_analysis:
            column_analysis_text = json.dumps(column_analysis['column_analysis'], indent=2)

        # Pass the primary_hint and schema context to the prompt
        prompt = ENHANCED_SCHEMA_MAPPING_PROMPT.format(
            primary_entity_hint=primary_hint,
            existing_schema_context=json.dumps(existing_schema_context, indent=2),
            serializable_sample_data=json.dumps(serializable_sample_data, indent=2),
            candidates=json.dumps(candidates, indent=2),
            suggested_table_schemas="[Auto-detected based on analysis]",
            column_analysis=column_analysis_text
        )
        
        try:
            response = ai_service.generate_response(prompt, "enhanced_schema_mapping_with_context")
            logger.info(f"[I] watsonx: Enhanced OpenAI Response for schema mapping: {response}")

            mapping_result = json_extractor.extract_json_from_response(response)
            
            if mapping_result and 'mappings' in mapping_result:
                mappings = self._parse_generic_mappings(mapping_result['mappings'])
            else:
                logger.warning(f"AI returned empty mappings for {file_name}. Using fallback.")
                mappings = self._generate_fallback_mappings(sample_data, candidates[0])
                
        except Exception as e:
            logger.error(f"AI schema mapping failed: {e}")
            mappings = self._generate_fallback_mappings(sample_data, candidates[0])
        
        # --- Force Single Primary Entity Rule ---
        if len(mappings) > 1:
            logger.info(f"AI returned {len(mappings)} entities. Enforcing SINGLE PRIMARY ENTITY rule.")
            
            # Prioritize the mapping that matches the Primary Hint
            hint_matches = [m for m in mappings if m.entity.lower() == primary_hint.lower()]
            
            if hint_matches:
                 selected_mapping = hint_matches[0]
                 logger.info(f"Selected '{selected_mapping.entity}' based on Primary Hint match.")
            else:
                # Fallback to 'is_primary' flag or the one with most fields
                primary_mappings = [m for m in mappings if m.is_primary]
                if len(primary_mappings) == 1:
                    selected_mapping = primary_mappings[0]
                else:
                    selected_mapping = max(mappings, key=lambda m: len(m.field_mappings))
            
            mappings = [selected_mapping]

        source_columns = set()
        if sample_data and len(sample_data) > 0:
            source_columns = set(sample_data[0].keys())
        
        # Post-processing using the dynamic schema context
        mappings = self._post_process_mappings_with_existing_schema(mappings, existing_schema_context)
        mappings = self._ensure_complete_mapping(mappings, source_columns)
        mappings = self._enhance_with_automatic_fk_detection(mappings, sample_data)
        mappings = self._enforce_generic_safety_checks(mappings)
        
        if mappings:
            mappings[0].is_primary = True
        
        return mappings

    def _post_process_mappings_with_existing_schema(self, mappings: List[SchemaMapping], existing_schema: Dict[str, List[Dict]]) -> List[SchemaMapping]:
        """Post-process mappings to ensure they use correct existing column names"""
        for mapping in mappings:
            table_name = get_table_name(mapping.entity)
            
            if table_name in existing_schema:
                existing_columns = {col['name']: col for col in existing_schema[table_name]}
                
                # Create a mapping of normalized column names to actual column names
                normalized_to_actual = {}
                for col_name, col_info in existing_columns.items():
                    normalized = col_name.lower().replace('_', '')
                    normalized_to_actual[normalized] = col_name
                
                # Fix field mappings
                updated_field_mappings = {}
                for source_col, target_field in mapping.field_mappings.items():
                    # Check if target_field exists as-is
                    if target_field in existing_columns:
                        updated_field_mappings[source_col] = target_field
                    else:
                        # Try to find a close match
                        normalized_target = target_field.lower().replace('_', '')
                        
                        if normalized_target in normalized_to_actual:
                            # Use the existing column name
                            updated_field_mappings[source_col] = normalized_to_actual[normalized_target]
                        else:
                            # Check for common mappings
                            if target_field == 'id_external' and source_col.lower() in ['invoicenumber', 'customernumber']:
                                # If mapping primary entity ID, keep it id_external
                                updated_field_mappings[source_col] = 'id_external'
                            else:
                                updated_field_mappings[source_col] = target_field
                
                mapping.field_mappings = updated_field_mappings
                
                # Fix foreign key relations
                updated_fk_relations = []
                for fk in mapping.foreign_key_relations:
                    if hasattr(fk, 'source_column'):
                        source_col = fk.source_column
                        # Check if we have a better mapping for this source column
                        if source_col in mapping.field_mappings:
                            mapped_column = mapping.field_mappings[source_col]
                            # Check if this is already a foreign key column
                            if mapped_column.endswith('_id') and mapped_column != 'id_external':
                                # Update the foreign key relation
                                new_fk = ForeignKeyRelation(
                                    source_column=source_col,
                                    target_entity=fk.target_entity,
                                    target_table=fk.target_table,
                                    lookup_field=fk.lookup_field
                                )
                                updated_fk_relations.append(new_fk)
                            else:
                                updated_fk_relations.append(fk)
                        else:
                            updated_fk_relations.append(fk)
                
                mapping.foreign_key_relations = updated_fk_relations
        
        return mappings
    
    def _enhance_with_automatic_fk_detection(self, mappings: List[SchemaMapping], sample_data: List[Dict]) -> List[SchemaMapping]:
        """
        Automatically detect foreign keys with improved logic to use existing column names.
        FIX: Prevents mapping primary entity identifiers as Foreign Keys to themselves.
        """
        if not sample_data:
            return mappings
        
        df_sample = pd.DataFrame(sample_data)
        columns_lower = {c.lower(): c for c in df_sample.columns}
        
        for mapping in mappings:
            entity_table_name = get_table_name(mapping.entity)
            existing_fk_sources = {fk.source_column if hasattr(fk, 'source_column') else fk.get('source_column') 
                           for fk in mapping.foreign_key_relations}

            detected_fks = []
            
            # Check all original columns in field_mappings
            for source_col, target_field in mapping.field_mappings.items():
                if source_col in existing_fk_sources:
                    continue
                
                col_lower = source_col.lower()
                entity_lower = mapping.entity.lower()
                
                # Improved detection logic
                is_foreign_key = False
                target_entity = None
                target_table = None
                
                # Invoice number detection
                if ('invoice' in col_lower and ('no' in col_lower or 'num' in col_lower or 'id' in col_lower)):
                    # CRITICAL FIX: If we are mapping "Invoice", InvoiceNumber is ID_EXTERNAL, not a FK.
                    if 'invoice' in entity_lower:
                        mapping.field_mappings[source_col] = 'id_external'
                        continue # Skip FK detection

                    is_foreign_key = True
                    target_entity = 'Invoice'
                    target_table = get_table_name('Invoice')
                
                # Customer ID detection
                elif ('customer' in col_lower and ('id' in col_lower or 'code' in col_lower)):
                    if 'customer' in entity_lower:
                        mapping.field_mappings[source_col] = 'id_external'
                        continue
                        
                    is_foreign_key = True
                    target_entity = 'Customer'
                    target_table = get_table_name('Customer')
                
                # Generic ID patterns
                elif col_lower.endswith(('_id', 'id', '_no', '_number', '_code')) and not col_lower.startswith('id_'):
                    # Try to infer target entity
                    base_name = re.sub(r'(_id|id|_no|_number|_code|_ref|_key)$', '', col_lower)
                    
                    if base_name and base_name not in entity_lower:
                        is_foreign_key = True
                        target_entity = base_name.capitalize()
                        target_table = get_table_name(target_entity)
                
                if is_foreign_key and target_entity and target_table:
                    # CRITICAL CHECK: Don't link to self as FK for primary identifier
                    if target_table == entity_table_name:
                         mapping.field_mappings[source_col] = 'id_external'
                         continue

                    # For foreign keys, use the standard naming convention
                    if 'invoice' in target_entity.lower():
                        fk_column_name = 'invoice_id'
                    elif 'customer' in target_entity.lower():
                        fk_column_name = 'customer_id'
                    else:
                        fk_column_name = f"{target_table[:-1]}_id" if target_table.endswith('s') else f"{target_table}_id"
                    
                    # Check if this column already exists in field mappings
                    if fk_column_name not in mapping.field_mappings.values():
                        # Update the field mapping to use the correct foreign key column name
                        mapping.field_mappings[source_col] = fk_column_name
                    
                    # Add foreign key relation
                    detected_fks.append(ForeignKeyRelation(
                        source_column=source_col,
                        target_entity=target_entity,
                        target_table=target_table,
                        lookup_field='id_external'
                    ))

            if detected_fks:
                mapping.foreign_key_relations.extend(detected_fks)
                logger.info(f"Auto-detected {len(detected_fks)} foreign keys for {mapping.entity}")
        
        return mappings
    
    def _infer_target_entity_from_column(self, column_name: str, source_entity: str) -> Optional[str]:
        """Infer target entity name from column name."""
        col_lower = column_name.lower()
        base_name = re.sub(r'(_id|id|_no|_number|_code|_ref|_key)$', '', col_lower)
        
        if base_name.endswith('_'): base_name = base_name[:-1]
        
        entity_map = {
            'cust': 'Customer', 'customer': 'Customer', 'client': 'Customer',
            'vendor': 'Vendor', 'supplier': 'Supplier', 'product': 'Product',
            'item': 'Product', 'invoice': 'Invoice', 'order': 'Order',
            'employee': 'Employee', 'user': 'User',
            'parent': source_entity, 'related': source_entity
        }
        
        for key, entity in entity_map.items():
            if key in base_name: return entity
        
        if base_name:
            if base_name.endswith('s'): base_name = base_name[:-1]
            return base_name.capitalize()
        
        return None
    
    def _generate_dynamic_entity_schema(self, entity_name: str, sample_data: List[Dict]) -> Dict[str, Any]:
        """Generate dynamic schema for any entity"""
        if not sample_data:
            return {"fields": ["id", "name", "date", "value"]}
        
        df_sample = pd.DataFrame(sample_data)
        inferred_fields = []
        
        for col in df_sample.columns:
            sample_value = df_sample[col].iloc[0] if len(df_sample) > 0 else None
            field_type = self._infer_field_type(col, sample_value)
            
            inferred_fields.append({
                "name": self._sanitize_field_name(col),
                "type": field_type,
                "required": False,
                "description": f"{col} field for {entity_name}"
            })
        
        common_fields = ["id", "created_at", "updated_at", "source_system", "_metadata"]
        for field in common_fields:
            if field not in [f["name"] for f in inferred_fields]:
                inferred_fields.append({
                    "name": field,
                    "type": "string" if field == "id" else ("json" if field == "_metadata" else "datetime"),
                    "required": field in ["id", "created_at"],
                    "description": f"{field} field"
                })
        
        return {
            "entity_name": entity_name,
            "table_name": get_table_name(entity_name),
            "fields": inferred_fields,
            "primary_key": "id",
            "indexes": ["created_at", "source_system"]
        }
    
    def _infer_field_type(self, field_name: str, sample_value: Any) -> str:
        """Infer field type using constants and sample values."""
        field_lower = field_name.lower()
        
        for sql_type, keywords in TYPE_INFERENCE_PATTERNS.items():
            if any(k in field_lower for k in keywords):
                if sql_type == "TIMESTAMP" and ('rate' in field_lower or 'percent' in field_lower):
                    continue
                return sql_type.lower()
        
        if sample_value is not None:
            if isinstance(sample_value, (int, np.integer)): return "integer"
            elif isinstance(sample_value, (float, np.floating)): return "float"
            elif isinstance(sample_value, (datetime, pd.Timestamp)): return "datetime"
            elif isinstance(sample_value, bool): return "boolean"
            elif isinstance(sample_value, (dict, list)): return "json"
        
        return "string"
    
    def _parse_generic_mappings(self, raw_mappings: Any) -> List[SchemaMapping]:
        """Parse generic mappings from AI response - more robust version"""
        mappings = []
        
        # Handle case where raw_mappings might be a string
        if isinstance(raw_mappings, str):
            try:
                raw_mappings = json.loads(raw_mappings)
            except:
                logger.error(f"Could not parse raw_mappings as JSON: {raw_mappings}")
                return mappings
        
        # Ensure it's a list
        if not isinstance(raw_mappings, list):
            if isinstance(raw_mappings, dict) and 'mappings' in raw_mappings:
                raw_mappings = raw_mappings['mappings']
            else:
                logger.error(f"Unexpected mapping format: {type(raw_mappings)}")
                return mappings
        
        for raw in raw_mappings:
            try:
                # Handle different possible formats
                if isinstance(raw, str):
                    # Try to parse string as dict
                    try:
                        raw = json.loads(raw)
                    except:
                        continue
                
                if not isinstance(raw, dict):
                    continue
                    
                entity_str = raw.get('entity', 'GenericEntity')
                confidence = raw.get('confidence', 0.5)
                is_primary = raw.get('is_primary', False)
                field_mappings = raw.get('field_mappings', {})
                
                # Parse foreign key relations
                fk_relations = []
                raw_fks = raw.get('foreign_key_relations', [])
                
                if raw_fks:
                    for fk in raw_fks:
                        if isinstance(fk, dict):
                            fk_relations.append(ForeignKeyRelation(
                                source_column=fk.get('source_column'),
                                target_entity=fk.get('target_entity'),
                                target_table=fk.get('target_table'),
                                lookup_field=fk.get('lookup_field', 'id_external')
                            ))
                
                mapping = SchemaMapping(
                    entity=entity_str,
                    confidence=confidence,
                    is_primary=is_primary,
                    field_mappings=field_mappings,
                    transformation_rules=raw.get('transformation_rules', []),
                    validation_rules=raw.get('validation_rules', []),
                    entity_properties=raw.get('entity_properties', {}),
                    primary_key_candidate=raw.get('primary_key_candidate'),
                    foreign_key_relations=fk_relations
                )
                mappings.append(mapping)
                
            except Exception as e:
                logger.warning(f"Failed to parse mapping item: {e}. Raw item: {raw}")
                continue
        
        logger.info(f"Successfully parsed {len(mappings)} mappings")
        return mappings
    
    def _generate_fallback_mappings(self, sample_data: List[Dict], entity_name: str) -> List[SchemaMapping]:
        """Generate fallback mappings for any entity"""
        if not sample_data: return []
        
        df_sample = pd.DataFrame(sample_data)
        field_mappings = {}
        for col in df_sample.columns:
            target_field = self._sanitize_field_name(col)
            field_mappings[col] = target_field
        
        mapping = SchemaMapping(
            entity=entity_name,
            confidence=0.5,
            is_primary=True,
            field_mappings=field_mappings,
            transformation_rules=[]
        )
        return [mapping]
    
    def _ensure_complete_mapping(self, mappings: List[SchemaMapping], source_columns: set) -> List[SchemaMapping]:
        """
        Ensure every source column is mapped, but prevent pollution using Dynamic Relationship Detection.
        If a column belongs to a Parent Table (detected via FK), do not map it to the Child Table.
        """
        if not mappings or not source_columns: return mappings
        
        # Identify what's already mapped
        mapped_sources = set()
        for m in mappings:
            mapped_keys = {k.lower() for k in m.field_mappings.keys()}
            mapped_sources.update(mapped_keys)
        
        unmapped = [col for col in source_columns if col.lower() not in mapped_sources]
        
        # Initialize primary_mapping and target_table_name here to ensure they exist for the foreign_key_relations check loop
        primary_mapping = next((m for m in mappings if m.is_primary), mappings[0])
        target_table_name = get_table_name(primary_mapping.entity)

        if unmapped:
            # Fetch Schema for Target Table
            inspector = inspect(self.db.bind)
            try:
                if target_table_name not in inspector.get_table_names():
                    target_cols = []
                    parent_table_columns = set()
                else:
                    target_cols = [c['name'] for c in inspector.get_columns(target_table_name)]
                    
                    # --- DYNAMIC PARENT ATTRIBUTE DETECTION ---
                    # 1. Get all foreign keys of the target table
                    fks = inspector.get_foreign_keys(target_table_name)
                    parent_tables = [fk['referred_table'] for fk in fks]
                    
                    # 2. Collect all columns from these parent tables
                    parent_table_columns = set()
                    for pt in parent_tables:
                         if pt in inspector.get_table_names():
                             pt_cols = {c['name'].lower() for c in inspector.get_columns(pt)}
                             parent_table_columns.update(pt_cols)

            except Exception as e:
                logger.warning(f"Error inspecting schema for completion: {e}")
                target_cols = []
                parent_table_columns = set()

            existing_cols_map = {c.lower().replace('_', ''): c for c in target_cols}

            for col in unmapped:
                col_lower = col.lower()
                col_norm = col_lower.replace('_', '')

                # 1. Check if it matches a column in the CURRENT table
                if col_norm in existing_cols_map:
                    primary_mapping.field_mappings[col] = existing_cols_map[col_norm]
                    continue
                
                # 2. Fuzzy match against CURRENT table
                matches = get_close_matches(col_norm, existing_cols_map.keys(), n=1, cutoff=0.85)
                if matches:
                    primary_mapping.field_mappings[col] = existing_cols_map[matches[0]]
                    continue

                # 3. ANTI-POLLUTION CHECK: Does it match a column in a PARENT table?
                # E.g., If 'SupplierRegion' is in 'Suppliers' (Parent) but not 'PurchaseOrder' (Child/Target), ignore it.
                if col_lower in parent_table_columns or col_norm in parent_table_columns:
                    logger.info(f"Skipping auto-mapping of '{col}': likely belongs to a parent entity.")
                    continue
                
                # 4. If Primary Entity ID pattern, map to id_external
                if 'id' in col_lower or 'number' in col_lower or 'code' in col_lower:
                     # Simple heuristic: if unmapped ID, assume id_external
                     primary_mapping.field_mappings[col] = 'id_external'

        # Ensure FK columns are mapped correctly (e.g., to supplier_id, not id_external)
        for m in mappings:
            for fk in m.foreign_key_relations:
                src = fk.source_column if hasattr(fk, 'source_column') else fk.get('source_column')
                if src in m.field_mappings:
                    current_target = m.field_mappings[src]
                
                    # Only remap if it's pointing to id_external AND it's NOT the primary key candidate
                    if current_target == 'id_external' and m.primary_key_candidate != src:
                        target_entity_clean = fk.target_entity.lower().replace(' ', '_') if hasattr(fk, 'target_entity') else 'parent'
                        
                        # Don't remap if it's a self-reference to id_external
                        if get_table_name(target_entity_clean) == target_table_name:
                            continue
                        
                        # Use convention: entity_id
                        m.field_mappings[src] = f"{target_entity_clean}_id"

        return mappings
    
    def _enforce_generic_safety_checks(self, mappings: List[SchemaMapping]) -> List[SchemaMapping]:
        """Apply safety checks to prevent common issues"""
        for m in mappings:
            to_remove = []
            to_add = {}
            for src, target in m.field_mappings.items():
                safe_target = self._sanitize_field_name(target)
                if safe_target in ['id', 'created_at', 'updated_at', 'ingestion_log_id']:
                    if safe_target == 'id': safe_target = 'entity_id'
                    elif safe_target == 'created_at': safe_target = 'date_created'
                
                if safe_target != target:
                    to_remove.append(src)
                    to_add[src] = safe_target
            
            for k in to_remove:
                if k in m.field_mappings: del m.field_mappings[k]
            m.field_mappings.update(to_add)
        return mappings

    def _sanitize_field_name(self, field_name: str) -> str:
        """Sanitize field name for database compatibility"""
        s = str(field_name).strip()
        s = re.sub(r'[^\w]', '_', s)
        s = re.sub(r'_+', '_', s)
        s = s.strip('_').lower()
        if s and s[0].isdigit(): s = 'field_' + s
        return s
    
    def get_existing_tables(self) -> List[str]:
        """Get all existing tables from database"""
        try:
            return self.inspector.get_table_names()
        except Exception as e:
            logger.warning(f"Could not fetch existing tables: {e}")
            return []
    
    def _get_generic_fallback_analysis(self, df: pd.DataFrame) -> EntityDetectionResult:
        """Get generic fallback analysis"""
        inferred_entities = self._infer_entities_from_data(df)
        return EntityDetectionResult(
            top_3_entity_suggestions=inferred_entities[:3],
            primary_entity_recommendation=inferred_entities[0] if inferred_entities else "GenericEntity",
            confidence_score=0.5,
            reasoning="Fallback analysis based on column patterns",
            entity_identification=["generic"],
            entity_properties={"is_fallback": True}
        )
    
    def generate_transformation_strategy(self, df: pd.DataFrame, mappings: List[SchemaMapping]) -> Dict[str, Any]:
        """Generate transformation strategy for any entity"""
        column_info = {col: str(df[col].dtype) for col in df.columns}
        mappings_data = []
        for mapping in mappings:
            mapping_dict = {
                "entity": mapping.entity,
                "confidence": mapping.confidence,
                "field_mappings": mapping.field_mappings,
                "transformation_rules": mapping.transformation_rules
            }
            mappings_data.append(mapping_dict)
        
        prompt = TRANSFORMATION_STRATEGY_PROMPT.format(
            column_types=json.dumps(column_info, indent=2),
            mappings=json.dumps(mappings_data, indent=2)
        )
        try:
            response = ai_service.generate_response(prompt, "generic_transformation_strategy")
            logger.info(f"[I] watsonx: OpenAI Response for generic_transformation_strategy: {response}")
            
            return json_extractor.extract_json_from_response(response)
        except Exception as e:
            logger.error(f"AI transformation strategy failed: {e}")
            return self._get_generic_fallback_strategy(df)
    
    def _get_generic_fallback_strategy(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Get generic fallback transformation strategy"""
        return {
            "data_type_conversions": {col: "to_string" for col in df.columns if df[col].dtype == 'object'},
            "cleaning_priorities": ["handle_nulls", "trim_whitespace"],
            "transformation_priority": ["apply_basic_cleaning", "validate_required_fields"],
            "quality_checks": ["check_for_duplicates", "validate_data_types"]
        }
    
    def validate_and_correct_column_mappings(self, mappings: List[SchemaMapping], target_table: str, sample_data: List[Dict]) -> List[SchemaMapping]:
        """
        Use LLM to validate and correct column mappings against target table schema.
        """
        try:
            # Get target table schema
            inspector = inspect(self.db.bind)
            table_columns = [col['name'] for col in inspector.get_columns(target_table)]
            
            prompt = COLUMN_MAPPING_VALIDATION_PROMPT.format(
                target_table=target_table,
                existing_columns=json.dumps(table_columns, indent=2),
                current_mappings=json.dumps([m.dict() for m in mappings], indent=2),
                sample_data=json.dumps(sample_data[:3], indent=2)
            )
            
            response = ai_service.generate_response(prompt, "column_mapping_validation")

            # Parse response
            corrected_mappings = json_extractor.extract_json_from_response(response)
            
            if corrected_mappings and 'corrected_mappings' in corrected_mappings:
                # Apply corrections
                for i, corrected in enumerate(corrected_mappings['corrected_mappings']):
                    if i < len(mappings):
                        mapping = mappings[i]
                        # Update field mappings
                        if 'field_mappings' in corrected:
                            mapping.field_mappings.update(corrected['field_mappings'])
                        
                        # Update foreign key relations
                        if 'foreign_key_relations' in corrected:
                            mapping.foreign_key_relations = [
                                ForeignKeyRelation(**fk) for fk in corrected['foreign_key_relations']
                            ]
            
            return mappings
            
        except Exception as e:
            logger.warning(f"LLM column mapping validation failed: {e}")
            return mappings