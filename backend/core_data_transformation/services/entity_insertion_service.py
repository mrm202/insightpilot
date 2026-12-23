## services\entity_insertion_service.py
# core_data_transformation/services/entity_insertion_service.py
import json
import pandas as pd
import numpy as np
from typing import List, Dict, Any, Optional, Tuple, Set
from sqlalchemy import Boolean, Date, DateTime, Float, Integer, Numeric, text, inspect
from sqlalchemy.orm import Session
from sqlalchemy.exc import OperationalError, SQLAlchemyError, IntegrityError
from datetime import datetime, timedelta
import re
import time

from utils.logger import logger

from ..schemas import SchemaMapping
from .base_service import BaseService
from ..core_data_utils.transformation_utils import TransformationUtils
from .schema_evolution import SchemaEvolutionService
from ..constants import get_table_name
from utils.dataframe_utils import dataframe_utils

class EntityInsertionService(BaseService):
    def __init__(self, db: Session):
        super().__init__(db)
        self.schema_evolution = SchemaEvolutionService(db)
        self.transformer = TransformationUtils()

    def smart_insert_data(self, df: pd.DataFrame, mappings: List[SchemaMapping], log_id: int, primary_entity_hint: str = None) -> Dict[str, Any]:
        """
        Generic data insertion with intelligent FK dependency resolution and upsert support.
        Enhanced with LLM-based column mapping validation.
        """
        results = {
            'total_inserted': 0,
            'entities_created': {},
            'tables_created': [],
            'relationships_established': 0,
            'schema_evolutions': [],
            'errors': [],
            'warnings': []
        }

        if df.empty or not mappings:
            results['errors'].append("No data or mappings provided")
            return results

        try:
            # Get all tables in database
            inspector = inspect(self.db.bind)
            existing_tables = set(inspector.get_table_names())

            # Validate column mappings with LLM before processing
            from ..services.ai_mapping_service import AIMappingService
            ai_mapper = AIMappingService(self.db)
            
            validated_mappings = []
            for mapping in mappings:
                target_table = get_table_name(mapping.entity)
                sample_data = df.head(3).to_dict('records')
                
                # Call LLM-based validation to ensure correct column mappings
                corrected_mapping = ai_mapper.validate_and_correct_column_mappings(
                    [mapping], target_table, sample_data
                )
                
                if corrected_mapping and len(corrected_mapping) > 0:
                    # Update the mapping with LLM corrections
                    validated_mapping = corrected_mapping[0]
                    logger.info(f"LLM validated mapping for {mapping.entity}: {validated_mapping.field_mappings}")
                    validated_mappings.append(validated_mapping)
                else:
                    validated_mappings.append(mapping)
            
            mappings = validated_mappings

            # Sort mappings to process parent entities first
            sorted_mappings = self._sort_mappings_by_dependencies(mappings, existing_tables)
            processed_entities = {}
            
            for mapping in sorted_mappings:
                try:
                    entity_name = mapping.entity
                    logger.info(f"Processing entity: {entity_name}")
                    
                    # Extract data for this entity
                    # Using target_table to fetch all matching columns from DF
                    target_table = self._determine_table_name(entity_name, existing_tables)
                    entity_df = self._extract_entity_data_fixed(df, mapping, target_table)
                    
                    if entity_df.empty:
                        logger.warning(f"No data extracted for entity: {entity_name}")
                        continue
                    
                    # Clean the dataframe
                    entity_df = dataframe_utils.clean_dataframe(entity_df)

                    # [CRITICAL STEP] Resolve Foreign Keys
                    # FILTER: Do NOT resolve FKs that point to the entity itself (Primary Key / Self Ref)
                    filtered_fks = []
                    for fk in mapping.foreign_key_relations:
                         source_col = fk.source_column if hasattr(fk, 'source_column') else fk.get('source_column')
                         target_mapped = mapping.field_mappings.get(source_col)
                         
                         # If column is mapped to id_external, it is the PK, not a FK relation to be resolved
                         if target_mapped == 'id_external':
                             continue
                         filtered_fks.append(fk)
                    
                    entity_df, dependency_stats = self._resolve_foreign_key_dependencies(
                        entity_df, 
                        filtered_fks, 
                        log_id,
                        processed_entities,
                        mapping.field_mappings
                    )
                    
                    if dependency_stats.get('created_parents', 0) > 0:
                        logger.info(f"Created {dependency_stats['created_parents']} parent records for {entity_name}")

                    # Identify Foreign Key columns for specific type handling in evolution
                    fk_columns_for_evolution = set()
                    for col in entity_df.columns:
                        if col.endswith('_id') and col not in ['id_external', 'ingestion_log_id']:
                            fk_columns_for_evolution.add(col)
                    if mapping.foreign_key_relations:
                        for fk in mapping.foreign_key_relations:
                            src = fk.source_column if hasattr(fk, 'source_column') else fk.get('source_column')
                            fk_columns_for_evolution.add(src)

                    # Analyze and Evolve Schema
                    final_table_name = self.schema_evolution.analyze_and_evolve_schema(
                        entity_df, target_table, entity_name, list(fk_columns_for_evolution)
                    )
                    
                    if final_table_name != target_table:
                        existing_tables.add(final_table_name)
                        results['schema_evolutions'].append({
                            'entity': entity_name,
                            'original_table': target_table,
                            'final_table': final_table_name
                        })
                    
                    # Prepare data for insertion
                    prepared_data = self._prepare_entity_data_for_insertion_fixed(
                        entity_df, mapping, log_id, entity_name, final_table_name
                    )
                    
                    if not prepared_data:
                        logger.warning(f"No data prepared for {entity_name}")
                        continue
                    
                    try:
                        preview_data = prepared_data[:1]
                        logger.info(f"Inserting into {final_table_name} (First Record): {json.dumps(preview_data, indent=2, default=str)}")
                    except Exception as log_err:
                        logger.warning(f"Could not log insertion preview: {log_err}")

                    # Determine conflict column for upsert (usually id_external)
                    conflict_column = self._determine_conflict_column(mapping, entity_df)
                    
                    # Insert / Upsert with Retry Logic
                    inserted_count = self._insert_with_upsert_logic(
                        final_table_name, 
                        prepared_data, 
                        entity_name,
                        conflict_column=conflict_column
                    )
                    
                    processed_entities[entity_name] = {
                        'table_name': final_table_name,
                        'external_id_field': conflict_column if conflict_column != 'id' else 'id_external',
                        'lookup_field': 'id_external'
                    }
                
                    results['entities_created'][entity_name] = inserted_count
                    results['total_inserted'] += inserted_count
                    
                    if final_table_name not in existing_tables:
                        results['tables_created'].append(final_table_name)
                
                    existing_tables.add(final_table_name)
                    
                    self.db.commit()
                    logger.info(f"✓ Successfully processed {entity_name}: {inserted_count} records")

                except Exception as e:
                    self.db.rollback()
                    error_msg = f"Failed to process entity {mapping.entity}: {str(e)}"
                    logger.error(error_msg, exc_info=True)
                    results['errors'].append(error_msg)
                    continue
            
            return results

        except Exception as e:
            self.db.rollback()
            logger.error(f"Smart insertion failed: {e}", exc_info=True)
            results['errors'].append(f"Critical failure: {str(e)}")
            return results

    def _extract_entity_data_fixed(self, df: pd.DataFrame, mapping: SchemaMapping, table_name: str) -> pd.DataFrame:
        """
        Extract data using mapping AND by looking up database schema to find matching columns.
        This prevents data loss for columns that weren't explicitly mapped by AI but exist in DB.
        """
        entity_df = pd.DataFrame()
        field_mappings = mapping.field_mappings
        
        logger.info(f"Extracting data for entity '{mapping.entity}' into table '{table_name}'")
        
        # 1. Map explicitly mapped columns
        for source_col, target_col in field_mappings.items():
            if target_col in df.columns:
                entity_df[target_col] = df[target_col]
            elif source_col in df.columns:
                entity_df[target_col] = df[source_col]
            else:
                 # Try case-insensitive lookup
                 matching = [c for c in df.columns if c.lower() == target_col.lower() or c.lower() == source_col.lower()]
                 if matching:
                     entity_df[target_col] = df[matching[0]]

        # 2. Fetch DB Columns for the target table to find other matching data
        try:
            inspector = inspect(self.db.bind)
            if table_name in inspector.get_table_names():
                db_columns = [c['name'] for c in inspector.get_columns(table_name)]
                
                # Normalize DB columns for matching
                db_cols_norm = {c.lower().replace('_', ''): c for c in db_columns}
                
                # Iterate through all DataFrame columns to see if they match a DB column
                for df_col in df.columns:
                     # Skip if already extracted
                     if df_col in entity_df.columns:
                         continue
                     
                     # Normalize DF column
                     df_col_norm = df_col.lower().replace('_', '')
                      
                     # Check for match
                     if df_col_norm in db_cols_norm:
                         target_db_col = db_cols_norm[df_col_norm]
                         if target_db_col not in entity_df.columns:
                             entity_df[target_db_col] = df[df_col]
                             logger.debug(f"Auto-matched DB column: {df_col} -> {target_db_col}")
        except Exception as e:
             logger.warning(f"Error checking DB columns for auto-matching: {e}")

        return entity_df

    def _prepare_entity_data_for_insertion_fixed(self, df: pd.DataFrame, mapping: SchemaMapping, log_id: int, entity_name: str, table_name: str) -> List[Dict[str, Any]]:
        """
        Prepare data ensures `id_external` is populated and aligns columns with DB schema.
        [Fix] Added strict type coercion based on DB schema to prevent insertion failures (e.g., "Active" -> True).
        """
        try:
            prep_df = df.copy()
            
            # Fetch DB columns and types
            inspector = inspect(self.db.bind)
            db_columns_info = inspector.get_columns(table_name)
            
            # Map column names to their SQL types
            db_col_types = {col['name']: col['type'] for col in db_columns_info}
            db_columns = set(db_col_types.keys())
            
            # Create a normalized mapping: lowercase without underscores
            db_col_map = {}
            for col_name in db_columns:
                normalized = col_name.lower().replace('_', '')
                db_col_map[normalized] = col_name
            
            # Rename columns to match DB
            rename_map = {}
            for df_col in list(prep_df.columns):
                 if df_col in db_columns: continue
                
                 df_col_normalized = df_col.lower().replace('_', '')
                 if df_col_normalized in db_col_map:
                     target_col = db_col_map[df_col_normalized]
                     if target_col != df_col:
                         rename_map[df_col] = target_col
            
            if rename_map:
                prep_df = prep_df.rename(columns=rename_map)
            
            # Ensure id_external is populated safely
            if 'id_external' not in prep_df.columns or prep_df['id_external'].isnull().all():
                 # Look for primary key candidate first
                 if mapping.primary_key_candidate and mapping.primary_key_candidate in prep_df.columns:
                     logger.info(f"Populating id_external from primary_key_candidate {mapping.primary_key_candidate}")
                     prep_df['id_external'] = prep_df[mapping.primary_key_candidate].astype(str)
                 else:
                     # Strict safe list that avoids consuming foreign keys as self identities
                     possible_id_cols = [f"{entity_name.lower()}_id", "id", "code", "number"]
                     
                     for candidate in prep_df.columns:
                         if candidate.lower() in possible_id_cols:
                             logger.info(f"Populating id_external from exact candidate match: {candidate}")
                             prep_df['id_external'] = prep_df[candidate].astype(str)
                             break
                         
                         # Broad sweep, deliberately avoiding fields that look like Foreign Keys (e.g. `customer_id`)
                         if ('id' in candidate.lower() or 'no' in candidate.lower() or 'num' in candidate.lower()) and not candidate.endswith('_id'):
                             logger.info(f"Populating id_external from heuristic matching candidate: {candidate}")
                             prep_df['id_external'] = prep_df[candidate].astype(str)
                             break
            
            # Add System Columns
            current_time = datetime.utcnow()
            prep_df['ingestion_log_id'] = log_id
            prep_df['created_at'] = current_time
            prep_df['updated_at'] = current_time
            prep_df['entity_type'] = entity_name
            
            # Metadata
            metadata = {
                'confidence': mapping.confidence,
                'mapping': mapping.field_mappings,
                'original_columns': list(df.columns),
                'mapped_columns': list(prep_df.columns),
                'debug_info': {
                    'table_name': table_name,
                    'entity_name': entity_name,
                    'preparation_time': current_time.isoformat()
                }
            }
            prep_df['_metadata'] = json.dumps(metadata)
            
            # Ensure DB columns exist (Fill None)
            for db_col in db_columns:
                 if db_col not in prep_df.columns and db_col != 'id':
                    prep_df[db_col] = None
            
            # Keep only valid DB columns
            columns_to_keep = [c for c in prep_df.columns if c in db_columns or c == '_metadata']
            prep_df = prep_df[columns_to_keep]
            
            # --- [Fix] Strict Type Coercion ---
            for col in prep_df.columns:
                if col not in db_col_types: continue
                
                sql_type = db_col_types[col]
                
                # Handle Boolean (e.g., "Active" -> True)
                if isinstance(sql_type, Boolean):
                    prep_df[col] = prep_df[col].apply(self.transformer.safe_convert_boolean)

                # Handle Numeric (Integer)
                elif isinstance(sql_type, Integer):
                    prep_df[col] = prep_df[col].apply(self.transformer.safe_convert_numeric)
                    # Convert float integers (100.0) to int (100) to allow clean DB insertion
                    prep_df[col] = prep_df[col].apply(lambda x: int(x) if pd.notna(x) else None)
                
                # Handle Numeric (Float)
                elif isinstance(sql_type, (Float, Numeric)):
                     prep_df[col] = prep_df[col].apply(self.transformer.safe_convert_numeric)

                # Handle Dates
                elif isinstance(sql_type, (Date, DateTime)):
                    prep_df[col] = prep_df[col].apply(lambda x: x.isoformat() if isinstance(x, (datetime, pd.Timestamp)) else self.transformer.safe_convert_date(x))
                    
                # Handle standard objects
                elif pd.api.types.is_object_dtype(prep_df[col]):
                    prep_df[col] = prep_df[col].apply(lambda x: x.isoformat() if hasattr(x, 'isoformat') else x)
            
            # Final cleanup of NaNs/NaTs to None for SQL compatibility
            prep_df = prep_df.replace({np.nan: None, pd.NaT: None})
            
            # Force replace string "nan" or "None" if they crept in
            prep_df = prep_df.map(lambda x: None if str(x).lower() in ['nan', 'nat', 'none', '<na>'] else x)

            logger.info(f"Prepared {len(prep_df)} records for {table_name}")
            return prep_df.to_dict('records')
            
        except Exception as e:
             logger.error(f"Error preparing data for {table_name}: {e}", exc_info=True)
             return []

    def _sort_mappings_by_dependencies(self, mappings: List[SchemaMapping], existing_tables: Set[str]) -> List[SchemaMapping]:
        """Sort mappings to process parent entities before child entities"""
        dependency_graph = {}
        entity_to_mapping = {}
        
        for mapping in mappings:
            entity_name = mapping.entity
            entity_to_mapping[entity_name] = mapping
            dependency_graph[entity_name] = []
            
            for fk in mapping.foreign_key_relations:
                if hasattr(fk, 'target_entity'): 
                    target = fk.target_entity
                elif isinstance(fk, dict): 
                    target = fk.get('target_entity')
                else: 
                    continue
                if target in entity_to_mapping:
                    dependency_graph[entity_name].append(target)
        
        sorted_entities = []
        visited = set()
        temp_visited = set()
        
        def visit(entity):
            if entity in temp_visited: return 
            if entity in visited: return
            temp_visited.add(entity)
            for dependency in dependency_graph.get(entity, []):
                visit(dependency)
            temp_visited.remove(entity)
            visited.add(entity)
            sorted_entities.append(entity)
        
        for entity in list(entity_to_mapping.keys()):
            if entity not in visited:
                visit(entity)
        
        return [entity_to_mapping[entity] for entity in sorted_entities if entity in entity_to_mapping]

    def _resolve_foreign_key_dependencies(self, df: pd.DataFrame, fk_relations: List[Any], log_id: int, 
                                          processed_entities: Dict[str, Any], field_mappings: Dict[str, str] = None) -> Tuple[pd.DataFrame, Dict[str, int]]:
        """Resolve foreign key dependencies by linking to existing or creating parent records"""
        stats = {'resolved_count': 0, 'created_parents': 0}
        resolved_df = df.copy()
        
        source_to_target_map = {}
        if field_mappings:
            for source, target in field_mappings.items():
                source_to_target_map[source] = target
                source_to_target_map[source.lower()] = target
        
        for fk in fk_relations:
            try:
                if hasattr(fk, 'source_column'):
                    source_col = fk.source_column
                    target_entity = fk.target_entity
                    target_table = fk.target_table
                    lookup_field = fk.lookup_field or 'id_external'
                elif isinstance(fk, dict):
                    source_col = fk.get('source_column')
                    target_entity = fk.get('target_entity')
                    target_table = fk.get('target_table')
                    lookup_field = fk.get('lookup_field', 'id_external')
                else: 
                    continue
                
                # Locate column in DF
                df_col_name = None
                if source_col in resolved_df.columns:
                    df_col_name = source_col
                else:
                    mapped_target = source_to_target_map.get(source_col)
                    if mapped_target and mapped_target in resolved_df.columns:
                        df_col_name = mapped_target
                    elif source_col in source_to_target_map:
                        mapped_target = source_to_target_map[source_col]
                        if mapped_target in resolved_df.columns:
                            df_col_name = mapped_target
                
                if not df_col_name:
                    logger.warning(f"FK column '{source_col}' not found in DataFrame for {target_entity}")
                    continue

                # Get external IDs
                external_ids = resolved_df[df_col_name].dropna().astype(str).unique().tolist()
                external_ids = [eid.strip() for eid in external_ids if eid.strip()]
                if not external_ids: 
                    continue
                
                # Check/Create Parents
                id_map = self._fetch_existing_id_mappings(target_table, lookup_field, external_ids)
                missing_ids = [eid for eid in external_ids if eid not in id_map]
                
                if missing_ids:
                    created_map = self._create_missing_parent_records(target_table, target_entity, lookup_field, missing_ids, log_id)
                    id_map.update(created_map)
                    stats['created_parents'] += len(created_map)
                
                # Determine Internal ID Column Name
                if df_col_name == 'id_external' and target_table.lower() in [f"{target_entity.lower()}s", target_entity.lower()]:
                     singular = target_table[:-1] if target_table.endswith('s') else target_table
                     target_int_col = f"{singular}_id"
                elif df_col_name.endswith('_id'):
                    target_int_col = df_col_name
                else:
                    singular = target_table[:-1] if target_table.endswith('s') else target_table
                    target_int_col = f"{singular}_id"
                
                # Map values
                def map_id(val):
                    if pd.isna(val): return None
                    return id_map.get(str(val).strip())
                
                resolved_df[target_int_col] = resolved_df[df_col_name].apply(map_id)
                stats['resolved_count'] += len(external_ids)
                
            except Exception as e:
                self.db.rollback()  # CRITICAL ROLLBACK to prevent transaction invalidation from aborting the pipeline
                logger.error(f"FK resolution failed for {target_entity}: {e}")
                continue
                
        return resolved_df, stats

    def _fetch_existing_id_mappings(self, table_name: str, lookup_field: str, external_ids: List[str]) -> Dict[str, int]:
        """Fetch existing ID mappings from database"""
        try:
            inspector = inspect(self.db.bind)
            if table_name not in inspector.get_table_names(): 
                return {}
            
            id_map = {}
            chunk_size = 500
            for i in range(0, len(external_ids), chunk_size):
                chunk = external_ids[i:i+chunk_size]
                placeholders = ','.join([f":id_{j}" for j in range(len(chunk))])
                params = {f"id_{j}": val for j, val in enumerate(chunk)}
                sql = text(f"SELECT {lookup_field}, id FROM {table_name} WHERE {lookup_field} IN ({placeholders})")
                result = self.db.execute(sql, params)
                for row in result: 
                    id_map[str(row[0])] = row[1]
            return id_map
        except Exception as e:
            self.db.rollback()  # CRITICAL ROLLBACK
            logger.error(f"Error fetching existing mappings from {table_name}: {e}")
            return {}

    def _create_missing_parent_records(self, table_name: str, entity_name: str, lookup_field: str, 
                                      missing_ids: List[str], log_id: int) -> Dict[str, int]:
        """Create missing parent records for foreign key resolution securely"""
        created_map = {}
        if not missing_ids:
            return created_map
            
        try:
            inspector = inspect(self.db.bind)
            if table_name not in inspector.get_table_names():
                 self.schema_evolution.create_dynamic_table(table_name, entity_name, pd.DataFrame({lookup_field: missing_ids}))
                 inspector = inspect(self.db.bind)
            
            valid_cols = {c['name'] for c in inspector.get_columns(table_name)}
            records = []
            now = datetime.utcnow()
            
            for eid in missing_ids:
                rec = {
                    'id_external': str(eid),
                    'ingestion_log_id': log_id,
                    'created_at': now,
                    'updated_at': now,
                    'entity_type': entity_name,
                    '_metadata': json.dumps({'auto_created': True})
                }
                if 'customer' in entity_name.lower(): 
                    rec['name'] = f"Customer {eid}"
                elif 'supplier' in entity_name.lower(): 
                    rec['name'] = f"Supplier {eid}"
                elif 'invoice' in entity_name.lower(): 
                    rec['invoice_date'] = now.date()
                
                if lookup_field != 'id_external':
                    rec[lookup_field] = eid
                
                clean_rec = {k: v for k, v in rec.items() if k in valid_cols}
                records.append(clean_rec)
            
            if records:
                cols = list(records[0].keys())
                placeholders = ', '.join([f":{c}" for c in cols])
                sql = text(f"INSERT INTO {table_name} ({', '.join(cols)}) VALUES ({placeholders})")
                
                try:
                    self.db.execute(sql, records)
                    self.db.commit()
                except Exception as batch_e:
                    self.db.rollback()
                    logger.warning(f"Batch insert for parents failed in {table_name}: {batch_e}. Trying row-by-row fallback.")
                    # Robust row-by-row fallback in case unique constraints fail for some records
                    for rec in records:
                        try:
                            self.db.execute(sql, rec)
                            self.db.commit()
                        except Exception as row_e:
                            self.db.rollback()
                            logger.debug(f"Row insert skipped (likely a duplicate or constraint constraint): {row_e}")
                
                # Refetch IDs from the DB post-insertion
                ids_placeholders = ','.join([f":id_{j}" for j in range(len(missing_ids))])
                ids_params = {f"id_{j}": val for j, val in enumerate(missing_ids)}
                sel_sql = text(f"SELECT {lookup_field}, id FROM {table_name} WHERE {lookup_field} IN ({ids_placeholders})")
                
                try:
                    res = self.db.execute(sel_sql, ids_params)
                    for row in res: 
                        created_map[str(row[0])] = row[1]
                except Exception as fetch_e:
                    self.db.rollback()
                    logger.error(f"Failed to fetch newly created parent IDs from {table_name}: {fetch_e}")

            return created_map
        except Exception as e:
            self.db.rollback()
            logger.error(f"Failed to create parents in {table_name}: {e}")
            return {}
    
    def _determine_table_name(self, entity_name: str, existing_tables: Set[str]) -> str:
        """Determine the table name for an entity"""
        if entity_name in existing_tables: 
            return entity_name
        possible = [get_table_name(entity_name), f"{entity_name}s", entity_name.lower()]
        for p in possible:
            if p in existing_tables: 
                return p
        return get_table_name(entity_name)

    def _determine_conflict_column(self, mapping: SchemaMapping, df: pd.DataFrame) -> str:
        """Determine which column to use for conflict resolution (upsert)"""
        candidates = []
        if mapping.primary_key_candidate and mapping.primary_key_candidate in df.columns:
            candidates.append(mapping.primary_key_candidate)
        if 'id_external' in df.columns: 
            candidates.append('id_external')
        
        for col in df.columns:
            if any(x in col.lower() for x in ['_id', 'number', 'code']) and col not in candidates:
                candidates.append(col)
        
        for col in candidates:
            if df[col].notna().any() and df[col].nunique() > 0:
                return col
        return 'id_external'

    def _insert_with_upsert_logic(self, table_name: str, data: List[Dict], entity_name: str, 
                                 conflict_column: str = 'id_external') -> int:
        """
        Insert or update records with intelligent conflict resolution.
        Includes retry mechanism for OperationalErrors (connection drops).
        """
        if not data:
            return 0
        
        # 1. Clean Data Preparation (Outside the loop to avoid repeating)
        try:
            inspector = inspect(self.db.bind)
            valid_columns = {col['name'] for col in inspector.get_columns(table_name)}
            
            clean_data = []
            for record in data:
                clean_record = {k: v for k, v in record.items() if k in valid_columns}
                if clean_record:
                    clean_data.append(clean_record)
            
            if not clean_data:
                return 0
            
            actual_conflict_column = None
            if conflict_column in valid_columns:
                actual_conflict_column = conflict_column
            else:
                for col in ['id_external', 'invoices_id', 'invoice_number', 'customer_id', 'code']:
                    if col in valid_columns:
                        actual_conflict_column = col
                        break
        except Exception as e:
            logger.error(f"Preparation for insert failed: {e}")
            return 0

        # 2. Execution Loop with Retry
        max_retries = 3
        retry_delay = 1 # seconds

        for attempt in range(max_retries):
            try:
                # If no conflict column, simple insert
                if not actual_conflict_column:
                    return self._simple_batch_insert(table_name, clean_data)
                
                # Fetch Existing IDs to split into Insert/Update
                conflict_values = []
                for record in clean_data:
                    if actual_conflict_column in record and record[actual_conflict_column] is not None:
                        conflict_values.append(str(record[actual_conflict_column]))
                
                if not conflict_values:
                    return self._simple_batch_insert(table_name, clean_data)
                
                existing_map = {}
                chunk_size = 500
                for i in range(0, len(conflict_values), chunk_size):
                    chunk = conflict_values[i:i + chunk_size]
                    placeholders = ','.join([f":val{j}" for j in range(len(chunk))])
                    params = {f"val{j}": val for j, val in enumerate(chunk)}
                    sql = text(f"SELECT {actual_conflict_column}, id FROM {table_name} WHERE {actual_conflict_column} IN ({placeholders})")
                    result = self.db.execute(sql, params)
                    for row in result:
                        existing_map[str(row[0])] = row[1]
                
                new_records = []
                update_records = []
                
                for record in clean_data:
                    conflict_val = str(record.get(actual_conflict_column)) if record.get(actual_conflict_column) else None
                    if conflict_val and conflict_val in existing_map:
                        record['id'] = existing_map[conflict_val]
                        update_records.append(record)
                    else:
                        new_records.append(record)

                total_inserted = 0
                if new_records:
                    total_inserted += self._batch_insert_new_records(table_name, new_records)
                if update_records:
                    total_inserted += self._batch_update_existing_records(table_name, update_records, actual_conflict_column)
                
                return total_inserted
            
            except OperationalError as oe:
                logger.warning(f"⚠️ Database operational error on attempt {attempt + 1}/{max_retries}: {oe}")
                self.db.rollback() # Critical: Reset session before retry
                if attempt < max_retries - 1:
                    time.sleep(retry_delay)
                else:
                    logger.error("Max retries reached for upsert operation.")
                    break # Go to fallback
            
            except Exception as e:
                logger.error(f"Upsert logic failed for {table_name}: {e}", exc_info=True)
                self.db.rollback() # Critical: Reset session
                break # Go to fallback

        # 3. Fallback
        logger.info(f"Using fallback simple insert for {table_name}")
        try:
            # Ensure session is clean
            self.db.rollback() 
            return self._simple_batch_insert(table_name, clean_data)
        except Exception as fallback_error:
            logger.error(f"Fallback simple insert also failed for {table_name}: {fallback_error}")
            return 0

    def _simple_batch_insert(self, table_name: str, data: List[Dict]) -> int:
        """Simple batch insert without conflict checking"""
        if not data: return 0
        try:
            # Ensure we are working with clean data corresponding to table columns
            inspector = inspect(self.db.bind)
            valid_columns = {col['name'] for col in inspector.get_columns(table_name)}
            clean_data = []
            for record in data:
                clean_record = {k: v for k, v in record.items() if k in valid_columns}
                if clean_record: clean_data.append(clean_record)
            
            if not clean_data: return 0
            
            columns = list(clean_data[0].keys())
            placeholders = ', '.join([f":{col}" for col in columns])
            sql = text(f"INSERT INTO {table_name} ({', '.join(columns)}) VALUES ({placeholders})")
            result = self.db.execute(sql, clean_data)
            self.db.commit()
            return len(clean_data)
        except Exception as e:
            self.db.rollback()
            logger.error(f"Simple batch insert failed: {e}")
            return 0

    def _batch_insert_new_records(self, table_name: str, records: List[Dict]) -> int:
        """Batch insert new records"""
        if not records: return 0
        try:
            columns = list(records[0].keys())
            placeholders = ', '.join([f":{col}" for col in columns])
            sql = text(f"INSERT INTO {table_name} ({', '.join(columns)}) VALUES ({placeholders})")
            result = self.db.execute(sql, records)
            self.db.commit()
            return len(records)
        except Exception:
            self.db.rollback()
            # Fallback
            inserted = 0
            for record in records:
                try:
                    cols = list(record.keys())
                    ph = ', '.join([f":{c}" for c in cols])
                    stmt = text(f"INSERT INTO {table_name} ({', '.join(cols)}) VALUES ({ph})")
                    self.db.execute(stmt, record)
                    inserted += 1
                except Exception: continue
            self.db.commit()
            return inserted

    def _batch_update_existing_records(self, table_name: str, records: List[Dict], conflict_column: str) -> int:
        """Batch update existing records"""
        if not records: return 0
        updated_count = 0
        for record in records:
            try:
                record_id = record.get('id')
                if not record_id: continue
                update_data = {k: v for k, v in record.items() if k not in ['id', 'created_at', 'updated_at', 'ingestion_log_id', conflict_column]}
                if not update_data: continue
                set_clause = ', '.join([f"{k} = :{k}" for k in update_data.keys()])
                sql = text(f"UPDATE {table_name} SET {set_clause}, updated_at = CURRENT_TIMESTAMP WHERE id = :id")
                params = {**update_data, 'id': record_id}
                self.db.execute(sql, params)
                updated_count += 1
            except Exception: continue
        self.db.commit()
        return updated_count