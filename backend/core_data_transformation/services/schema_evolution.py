# core_data_transformation/services/schema_evolution.py
from sqlalchemy import text, inspect
from sqlalchemy.orm import Session
from typing import Dict, List, Any, Optional
import pandas as pd
import numpy as np
from datetime import datetime
import re

from utils.logger import logger
from ..constants import get_table_name, TYPE_INFERENCE_PATTERNS

class SchemaEvolutionService:
    def __init__(self, db: Session):
        self.db = db
        self.inspector = inspect(db.bind)
        self._extended_tables = set()
        self._created_tables = set()

    def analyze_and_evolve_schema(self, df: pd.DataFrame, table_name: str, entity_type: str, foreign_keys: List[str] = None) -> str:
        """
        Generic schema analysis and evolution.
        Ensures all columns in DF exist in Table.
        """
        if df.empty: return table_name

        try:
            if not table_name: table_name = get_table_name(entity_type)
            
            # Check if table exists
            if table_name not in self.inspector.get_table_names():
                logger.info(f"🆕 Creating new dynamic table: {table_name}")
                self.create_dynamic_table(table_name, entity_type, df, foreign_keys)
                self._created_tables.add(table_name)
                return table_name
            
            # Table exists - check for new columns
            current_columns = self._get_table_columns(table_name)
            incoming_columns = list(df.columns)
            new_columns = self._identify_new_columns(incoming_columns, current_columns)
            
            if new_columns:
                logger.info(f"📝 Extending table {table_name} with {len(new_columns)} new columns: {new_columns}")
                self._extended_tables.add(table_name)
                self._extend_dynamic_table(table_name, new_columns, df, current_columns)
            
            self._ensure_mandatory_columns(table_name, current_columns)
            return table_name
                
        except Exception as e:
            logger.error(f"❌ Schema evolution failed for {table_name}: {e}")
            return table_name
        
    def create_dynamic_table(self, table_name: str, entity_type: str, df: pd.DataFrame, foreign_keys: List[str] = None):
        try:
            dialect = self.db.bind.dialect.name
            id_col_def = "id SERIAL PRIMARY KEY" if dialect == 'postgresql' else "id INTEGER PRIMARY KEY AUTOINCREMENT"

            columns = [
                id_col_def,
                f"ingestion_log_id INTEGER",
                f"created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP",
                f"updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP",
                f"entity_type VARCHAR(100)",
                f"id_external VARCHAR(255)",
                f"_metadata TEXT"
            ]
            
            # Add dynamic columns
            for col_name in df.columns:
                if col_name.lower() in ['id', 'ingestion_log_id', 'created_at', 'updated_at', 'entity_type', '_metadata', 'id_external']:
                    continue
                
                # Get sample value for type inference
                sample_value = None
                for val in df[col_name]:
                    if pd.notna(val):
                        sample_value = val
                        break
                
                is_fk = False
                if foreign_keys and col_name in foreign_keys: is_fk = True
                
                col_type = self.infer_column_type(col_name, sample_value, is_foreign_key=is_fk)
                columns.append(f"{col_name} {col_type}")
            
            create_sql = f"CREATE TABLE {table_name} ({', '.join(columns)})"
            self.db.execute(text(create_sql))
            try:
                self.db.execute(text(f"CREATE INDEX idx_{table_name}_id_external ON {table_name} (id_external)"))
            except: pass
            self.db.commit()
            
        except Exception as e:
            self.db.rollback()
            logger.error(f"Failed to create table {table_name}: {e}")
            raise

    def _get_table_columns(self, table_name: str) -> List[str]:
        try:
            inspector = inspect(self.db.bind) # refresh
            return [col['name'] for col in inspector.get_columns(table_name)]
        except Exception:
            return []

    def _identify_new_columns(self, incoming_columns: List[str], existing_columns: List[str]) -> List[str]:
        existing_lower = {ec.lower() for ec in existing_columns}
        new_cols = []
        for col in incoming_columns:
            if col.lower() not in existing_lower:
                new_cols.append(col)
        return new_cols

    def _extend_dynamic_table(self, table_name: str, new_columns: List[str], df: pd.DataFrame, existing_columns: List[str]):
        try:
            for col in new_columns:
                sample_value = None
                if col in df.columns:
                    for i in range(min(5, len(df))):
                        val = df[col].iloc[i]
                        if pd.notna(val):
                            sample_value = val
                            break
                
                is_fk = col.endswith('_id') or col.lower() == 'customerid'
                col_type = self.infer_column_type(col, sample_value, is_foreign_key=is_fk)
                
                try:
                    self.db.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {col} {col_type}"))
                except Exception as col_error:
                    logger.warning(f"Failed to add column {col} to {table_name}: {col_error}")
            self.db.commit()
        except Exception as e:
            self.db.rollback()
            logger.error(f"Failed to extend table {table_name}: {e}")

    def infer_column_type(self, column_name: str, sample_value: Any, is_foreign_key: bool = False, dtype: Any = None) -> str:
        column_lower = column_name.lower()
        
        # 1. Foreign Keys
        if is_foreign_key or column_lower == 'id' or column_lower.endswith('_id'):
            return "INTEGER"
        
        # 2. Sample Value Analysis (Prioritize Value over Name)
        if sample_value is not None:
            if isinstance(sample_value, bool): return "BOOLEAN"
            if isinstance(sample_value, (int, np.integer)): return "INTEGER"
            if isinstance(sample_value, (float, np.floating)): return "FLOAT"
            if isinstance(sample_value, (datetime, pd.Timestamp)): return "TIMESTAMP"
            
            # String handling
            s_val = str(sample_value).strip()
            
            # Check for currency/numeric string (e.g. "1,000.00")
            if re.match(r'^-?[\d,]+(\.\d+)?$', s_val):
                return "FLOAT" # or DECIMAL
        
        # 3. Name based inference (Fallback)
        if any(x in column_lower for x in ['amount', 'price', 'cost', 'total', 'balance', 'value']):
            return "FLOAT"
        if any(x in column_lower for x in ['date', 'time', 'at']):
            return "TIMESTAMP"
        if any(x in column_lower for x in ['qty', 'quantity', 'count']):
            return "INTEGER"
        
        return "VARCHAR(255)"

    def _ensure_mandatory_columns(self, table_name: str, existing_columns: List[str]):
        mandatory = {
            "created_at": "TIMESTAMP DEFAULT CURRENT_TIMESTAMP",
            "updated_at": "TIMESTAMP DEFAULT CURRENT_TIMESTAMP",
            "ingestion_log_id": "INTEGER",
            "entity_type": "VARCHAR(100)",
            "id_external": "VARCHAR(255)",
            "_metadata": "TEXT" 
        }
        existing_lower = {ec.lower() for ec in existing_columns}
        for col, def_type in mandatory.items():
            if col.lower() not in existing_lower:
                try:
                    self.db.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {col} {def_type}"))
                    if col == 'id_external':
                         try: self.db.execute(text(f"CREATE INDEX idx_{table_name}_id_external ON {table_name} (id_external)"))
                         except: pass
                    self.db.commit()
                except Exception: pass

    def get_table_schema(self, table_name: str) -> Dict[str, Any]:
        """Get complete schema information for a table"""
        try:
            if table_name not in self.inspector.get_table_names():
                return {}
            
            columns = {}
            for col in self.inspector.get_columns(table_name):
                columns[col['name']] = {
                    'type': str(col['type']),
                    'nullable': col['nullable'],
                    'default': col['default']
                }
            
            return columns
        except Exception as e:
            logger.error(f"Error getting schema for {table_name}: {e}")
            return {}

    def get_all_tables_data(self, limit_per_table: int = 100, user_id: Optional[int] = None) -> Dict[str, Any]:
        try:
            inspector = inspect(self.db.bind)
            tables = inspector.get_table_names()
            results = {}

            # Internal/system tables to exclude from listing
            system_tables = {
                'alembic_version', 'users', 'companies',
                'data_ingestion_logs', 'data_sources', 'data_transformations',
                'schema_mappings_db', 'ingestion_tasks',
                'dashboards', 'dashboard_components', 'dashboard_snapshots',
                'dashboard_creation_tasks', 'dashboard_recommendations',
                'user_preferences', 'kpis', 'alert_rules',
                'conversation_sessions', 'chat_messages', 'nlp_query_logs',
                'financial_table_metadata', 'nlp_query_tasks',
            }

            for table in tables:
                if table.startswith(('sqlite_', 'alembic')): continue
                if table in system_tables: continue
                try:
                    cols = [c['name'] for c in inspector.get_columns(table)]
                    if 'ingestion_log_id' in cols:
                        sql = f"SELECT t.* FROM {table} t JOIN data_ingestion_logs l ON t.ingestion_log_id = l.id WHERE 1=1"
                        data_params = {"limit": limit_per_table}
                        count_params = {}
                        if user_id is not None:
                            sql += " AND l.user_id = :uid"
                            data_params["uid"] = user_id
                            count_params["uid"] = user_id
                        sql += " LIMIT :limit"

                        rows = [dict(row) for row in self.db.execute(text(sql), data_params).mappings()]

                        # Fix serialization
                        for r in rows:
                            for k, v in r.items():
                                if isinstance(v, datetime): r[k] = v.isoformat()

                        count_sql = f"SELECT COUNT(*) FROM {table} t JOIN data_ingestion_logs l ON t.ingestion_log_id = l.id WHERE 1=1"
                        if user_id: count_sql += " AND l.user_id = :uid"
                        total = self.db.execute(text(count_sql), count_params).scalar() or 0

                        results[table] = {"table_name": table, "data": rows, "total_rows": total, "schema": {c: "unknown" for c in cols}}
                    else:
                        # Shared/reference tables without ingestion_log_id
                        sql = f"SELECT * FROM {table} LIMIT :limit"
                        rows = [dict(row) for row in self.db.execute(text(sql), {"limit": limit_per_table}).mappings()]
                        for r in rows:
                            for k, v in r.items():
                                if isinstance(v, datetime): r[k] = v.isoformat()

                        count_sql = f"SELECT COUNT(*) FROM {table}"
                        total = self.db.execute(text(count_sql)).scalar() or 0

                        results[table] = {"table_name": table, "data": rows, "total_rows": total, "schema": {c: "unknown" for c in cols}}
                except Exception as e:
                    logger.warning(f"Failed to fetch {table}: {e}")
            return results
        except Exception as e:
            logger.error(f"Failed to get all tables: {e}")
            return {}