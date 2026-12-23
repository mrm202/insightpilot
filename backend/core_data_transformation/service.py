# core_data_transformation/service.py
import pandas as pd
import numpy as np
from sqlalchemy.orm import Session
from sqlalchemy import func, inspect, text
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
import json
import io
import tempfile
import os

from .models import (
    DataIngestionLog, UnifiedFinancialRecord
)
from .schemas import DataUploadRequest, IngestionResult, DataSourceType, IngestionStatus
from .services.schema_evolution import SchemaEvolutionService
from .services.data_ingestion_service import DataIngestionService
from .services.ai_mapping_service import AIMappingService
from .services.data_transformation_service import DataTransformationService

from utils.logger import logger
from utils.watsonx import ai_service
from utils.dataframe_utils import dataframe_utils

from utils.json_utils import json_extractor
from .prompts import (
    TIME_ANALYTICS_PATTERN_PROMPT,
    TIME_ANALYTICS_FALLBACK_PROMPT,
    SUMMARY_METRICS_PROMPT
)

class CoreDataTransformationService:
    def __init__(self, db: Session):
        self.db = db
        self.schema_evolution = SchemaEvolutionService(db)
        self.data_ingestion_service = DataIngestionService(db)
        self.ai_mapper = AIMappingService(db)
        self.transformer = DataTransformationService(db)
    
    def get_unified_schema_data(self, filters: Dict[str, Any] = None, user_id: Optional[int] = None) -> pd.DataFrame:
        """
        Get unified data for any entity type (Consolidated Logic)
        [Fix] Added user_id parameter for security filtering
        """
        try:
            # [Fix] Start query by joining DataIngestionLog to filter by user
            query = self.db.query(UnifiedFinancialRecord).join(DataIngestionLog)
            
            # [Fix] Apply mandatory User ID filter
            if user_id is not None:
                query = query.filter(DataIngestionLog.user_id == user_id)
            
            if filters:
                if 'start_date' in filters:
                    query = query.filter(UnifiedFinancialRecord.transaction_date >= filters['start_date'])
                if 'end_date' in filters:
                    query = query.filter(UnifiedFinancialRecord.transaction_date <= filters['end_date'])
                if 'entity_type' in filters:
                    query = query.filter(UnifiedFinancialRecord.entity_type == filters['entity_type'])
                if 'source_system' in filters:
                    query = query.filter(UnifiedFinancialRecord.source_system == filters['source_system'])
             
            # Get records
            records = query.order_by(UnifiedFinancialRecord.transaction_date.desc()).limit(2000).all()
            
            if not records:
                logger.info("No unified financial records found")
                return pd.DataFrame()
            
            data = []
            for record in records:
                try:
                    # Base row construction
                    row = {
                        'id': record.id,
                        'source_system': record.source_system,
                        'transaction_date': record.transaction_date,
                        'amount': float(record.amount) if record.amount is not None else 0.0,
                        'currency': record.currency,
                        'description': record.description,
                        'entity_type': record.entity_type, 
                        'entity_id': record.entity_id
                    }
                    
                    # Merge additional data if present
                    if record.additional_data and isinstance(record.additional_data, dict):
                        row.update({str(k): str(v) for k, v in record.additional_data.items() if k not in row and v is not None})
                    
                    data.append(row)
                    
                except Exception as e:
                    logger.warning(f"Error processing record {record.id}: {e}")
                    continue
            
            df = pd.DataFrame(data) if data else pd.DataFrame()
            logger.info(f"Retrieved {len(df)} unified records")
            
            return df
                
        except Exception as e:
            logger.error(f"Failed to get unified schema data: {e}", exc_info=True)
            return pd.DataFrame()
    
    def get_entity_counts(self, user_id: Optional[int] = None) -> Dict[str, int]:
        """
        Get counts of all dynamic entities in the database
        [Fix] Added user_id parameter to count only user's data
        """
        try:
            # Get all tables
            inspector = inspect(self.db.bind)
            tables = inspector.get_table_names()
            
            counts = {}
            for table in tables:
                if table.startswith(('sqlite_', 'alembic')):
                    continue
                
                try:
                    # [Fix] If user_id is provided, we must check if the table has ingestion_log_id
                    # and join with data_ingestion_logs to filter.
                    # Checking if table has 'ingestion_log_id' column:
                    columns = [col['name'] for col in inspector.get_columns(table)]
                    
                    if user_id is not None and 'ingestion_log_id' in columns:
                        # Secure count query
                        count_query = text(f"""
                            SELECT COUNT(t.id) 
                            FROM {table} t
                            JOIN data_ingestion_logs l ON t.ingestion_log_id = l.id
                            WHERE l.user_id = :user_id
                        """)
                        count = self.db.execute(count_query, {"user_id": user_id}).scalar()
                    else:
                        # Fallback for tables without lineage or if no user_id (admin/system)
                        count_query = text(f"SELECT COUNT(*) FROM {table}")
                        count = self.db.execute(count_query).scalar()
                        
                    counts[table] = count
                except Exception as e:
                    logger.warning(f"Failed to count {table}: {e}")
                    counts[table] = 0
            
            return counts
            
        except Exception as e:
            logger.error(f"Failed to get entity counts: {e}")
            return {}
    
    def get_data_quality_metrics(self, user_id: Optional[int] = None) -> Dict[str, Any]:
        """
        Get comprehensive data quality metrics for dynamic entities
        [Fix] Added user_id parameter
        """
        entity_counts = self.get_entity_counts(user_id=user_id)
        
        # [Fix] Filter average quality score by user
        query = self.db.query(func.avg(DataIngestionLog.quality_score))
        if user_id is not None:
            query = query.filter(DataIngestionLog.user_id == user_id)
            
        avg_quality = query.scalar() or 0.0
        
        return {
            "overall_score": round(avg_quality * 100, 2),
            "completeness_score": round(avg_quality * 100, 2),
            "consistency_score": 85.0,
            "accuracy_score": 90.0,
            "total_records": sum(entity_counts.values()),
            "entity_counts": entity_counts,
            "total_tables": len(entity_counts),
            "last_updated": datetime.utcnow().isoformat()
        }
    
    def generate_schema_evolution_report(self) -> Dict[str, Any]:
        """Generate schema evolution report for dynamic tables"""
        return {
            "tables_analyzed": list(self.schema_evolution._extended_tables),
            "evolution_events": len(self.schema_evolution._extended_tables),
            "report_generated_at": datetime.utcnow().isoformat(),
            "dynamic_tables_created": self._get_dynamic_tables_count()
        }
    
    def _get_dynamic_tables_count(self) -> int:
        """Count dynamic tables (not prefixed with sqlite_ or alembic)"""
        inspector = inspect(self.db.bind)
        tables = inspector.get_table_names()
        dynamic_tables = [t for t in tables if not t.startswith(('sqlite_', 'alembic'))]
        return len(dynamic_tables)
    
    # core_data_transformation/service.py

    def get_all_tables_data(self, limit_per_table: int = 100, user_id: Optional[int] = None) -> Dict[str, Any]:
        """
        Get data from all dynamic tables.
        """
        return self.schema_evolution.get_all_tables_data(limit_per_table, user_id=user_id)
    
    def get_ingestion_status(self, log_id: int):
        """Get ingestion status by log ID"""
        log = self.db.query(DataIngestionLog).filter(DataIngestionLog.id == log_id).first()
        if not log:
            raise ValueError(f"Ingestion log {log_id} not found")
        return log
    
    def get_unified_data_paginated(self, page: int = 1, page_size: int = 100, filters: Dict[str, Any] = None, user_id: Optional[int] = None):
        """Get unified data with pagination for any entity type, securely filtered by user"""
        # Start query joining DataIngestionLog to enable user filtering
        query = self.db.query(UnifiedFinancialRecord).join(DataIngestionLog)
        
        # Apply mandatory User ID filter
        if user_id is not None:
            query = query.filter(DataIngestionLog.user_id == user_id)
        
        if filters:
            if 'start_date' in filters:
                query = query.filter(UnifiedFinancialRecord.transaction_date >= filters['start_date'])
            if 'end_date' in filters:
                query = query.filter(UnifiedFinancialRecord.transaction_date <= filters['end_date'])
            if 'entity_type' in filters:
                query = query.filter(UnifiedFinancialRecord.entity_type == filters['entity_type'])
            if 'source_system' in filters:
                query = query.filter(UnifiedFinancialRecord.source_system == filters['source_system'])
        
        total = query.count()
        offset = (page - 1) * page_size
        records = query.order_by(UnifiedFinancialRecord.transaction_date.desc()).offset(offset).limit(page_size).all()
        
        data = []
        for record in records:
            record_data = {
                'id': record.id,
                'source_system': record.source_system,
                'transaction_date': record.transaction_date.isoformat() if record.transaction_date else None,
                'amount': record.amount,
                'currency': record.currency,
                'description': record.description,
                'entity_type': record.entity_type,  # String
                'entity_id': record.entity_id,
                'created_at': record.created_at.isoformat() if record.created_at else None
            }
            data.append(record_data)
        
        return {
            "data": data,
            "pagination": {
                "page": page,
                "page_size": page_size,
                "total": total,
                "pages": (total + page_size - 1) // page_size if page_size > 0 else 0
            }
        }
    
    def get_ingestion_changes_report(self, log_id: int):
        """Get detailed changes report for an ingestion"""
        log = self.get_ingestion_status(log_id)
        
        # Get unified records count
        unified_count = self.db.query(UnifiedFinancialRecord).filter(UnifiedFinancialRecord.ingestion_log_id == log_id).count()
        
        # Get dynamic tables created/affected
        tables_affected = []
        ai_insights = getattr(log, "ai_insights", None)
        if not isinstance(ai_insights, dict):
            ai_insights = log.schema_mapping if isinstance(log.schema_mapping, dict) else {}
        if ai_insights:
            tables_affected = ai_insights.get('created_tables', [])
        
        return {
            "ingestion_log": {
                "id": log.id,
                "file_name": log.file_name,
                "status": log.status,
                "rows_processed": log.rows_processed,
                "rows_inserted": log.rows_inserted,
                "quality_score": log.quality_score
            },
            "entities_created": {
                "unified_records": unified_count,
                "dynamic_tables": len(tables_affected)
            },
            "tables_affected": tables_affected,
            "summary": {
                "total_entities": unified_count + len(tables_affected),
                "success_rate": (log.rows_inserted / log.rows_processed) * 100 if log.rows_processed > 0 else 0
            }
        }
    
    def get_comprehensive_dashboard_data(self) -> Dict[str, Any]:
        """Get all data needed for comprehensive dashboard generation"""
        try:
            # Get entity counts
            try:
                entity_counts = self.get_entity_counts()
            except Exception as e:
                logger.error(f"Error getting entity counts: {e}")
                entity_counts = {}
            
            # Get data quality metrics
            try:
                quality_metrics = self.get_data_quality_metrics()
            except Exception as e:
                logger.error(f"Error getting quality metrics: {e}")
                quality_metrics = {"overall_score": 0}
            
            # Get unified data
            try:
                unified_data = self.get_unified_schema_data()
            except Exception as e:
                logger.error(f"Error getting unified data: {e}")
                unified_data = pd.DataFrame()
            
            # Generate enhanced analytics
            analytics = self._generate_enhanced_analytics(unified_data)
            
            # Get recent ingestions
            recent_ingestions = self._get_recent_ingestions()
            
            # Get schema evolution report
            try:
                schema_evolution = self.generate_schema_evolution_report()
            except Exception as e:
                logger.error(f"Error getting schema evolution: {e}")
                schema_evolution = {}
            
            return {
                "entity_counts": entity_counts,
                "data_quality": quality_metrics,
                "unified_data_sample": dataframe_utils.safe_convert_to_dict(unified_data.head(20)) if not unified_data.empty else [],
                "analytics": analytics,
                "recent_ingestions": recent_ingestions,
                "schema_evolution": schema_evolution,
                "summary_metrics": self._generate_summary_metrics(entity_counts, quality_metrics, analytics),
                "generated_at": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error getting comprehensive dashboard data: {e}")
            return self._get_fallback_dashboard_data()
    
    def _generate_enhanced_analytics(self, unified_data: pd.DataFrame) -> Dict[str, Any]:
        """Generate enhanced analytics from unified data"""
        if unified_data.empty:
            return {}
        
        analytics = {}
        
        try:
            # Basic statistics
            if 'amount' in unified_data.columns:
                analytics['amount_stats'] = {
                    'total': float(unified_data['amount'].sum()),
                    'average': float(unified_data['amount'].mean()),
                    'min': float(unified_data['amount'].min()),
                    'max': float(unified_data['amount'].max()),
                    'count': int(unified_data['amount'].count())
                }
            
            # Entity type distribution (now strings)
            if 'entity_type' in unified_data.columns:
                entity_dist = unified_data['entity_type'].value_counts().to_dict()
                analytics['entity_distribution'] = entity_dist
            
            # Source system distribution
            if 'source_system' in unified_data.columns:
                source_dist = unified_data['source_system'].value_counts().to_dict()
                analytics['source_distribution'] = source_dist
            
            # Time-based analytics
            if 'transaction_date' in unified_data.columns:
                time_analytics = self._generate_time_analytics(unified_data)
                analytics['time_analysis'] = time_analytics
            
            # Currency analysis
            if 'currency' in unified_data.columns:
                currency_dist = unified_data['currency'].value_counts().to_dict()
                analytics['currency_distribution'] = currency_dist
            
            return analytics
            
        except Exception as e:
            logger.error(f"Error generating enhanced analytics: {e}")
            return {}
    
    def _generate_time_analytics(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Generate time-based analytics for any entity"""
        try:
            if df.empty or 'transaction_date' not in df.columns:
                prompt = TIME_ANALYTICS_PATTERN_PROMPT
                ai_suggestion = ai_service.generate_response(prompt, "time_analytics_pattern")
                return json_extractor.extract_json_from_response(ai_suggestion)
            
            df = df.copy()
            df['transaction_date'] = pd.to_datetime(df['transaction_date'])
            
            # Daily trends
            daily_trends = df.groupby(df['transaction_date'].dt.date).agg({
                'amount': ['sum', 'count']
            }).reset_index()
            
            daily_trends.columns = ['date', 'daily_total', 'daily_count']
            daily_trends['date'] = daily_trends['date'].astype(str)
            
            # Monthly trends
            df['month'] = df['transaction_date'].dt.to_period('M')
            monthly_trends = df.groupby('month').agg({
                'amount': ['sum', 'count', 'mean']
            }).reset_index()
            
            monthly_trends.columns = ['month', 'monthly_total', 'monthly_count', 'monthly_avg']
            monthly_trends['month'] = monthly_trends['month'].astype(str)
            
            return {
                'daily_trends': dataframe_utils.safe_convert_to_dict(daily_trends),
                'monthly_trends': dataframe_utils.safe_convert_to_dict(monthly_trends),
                'time_range': {
                    'start': df['transaction_date'].min().isoformat(),
                    'end': df['transaction_date'].max().isoformat(),
                    'days_span': (df['transaction_date'].max() - df['transaction_date'].min()).days
                }
            }
            
        except Exception as e:
            logger.error(f"Error generating time analytics: {e}")
            prompt = TIME_ANALYTICS_FALLBACK_PROMPT.format(error=str(e))
            ai_fallback = ai_service.generate_response(prompt, "time_analytics_fallback")
            return json_extractor.extract_json_from_response(ai_fallback)
    
    def _generate_summary_metrics(self, entity_counts: Dict, quality_metrics: Dict, analytics: Dict) -> Dict[str, Any]:
        """Generate summary metrics for dashboard"""
        total_records = sum(entity_counts.values()) if entity_counts else 0
        
        prompt = SUMMARY_METRICS_PROMPT.format(
            total_records=total_records,
            quality_score=quality_metrics.get('overall_score', 0),
            entity_diversity=len(entity_counts),
            amount_stats=analytics.get('amount_stats', {})
        )
        
        try:
            ai_assessment = ai_service.generate_response(prompt, "data_health_assessment")
            assessment = json_extractor.extract_json_from_response(ai_assessment)
        except Exception as e:
            logger.warning(f"AI data health assessment failed: {e}")
            assessment = {"compliance_score": 80, "data_health": "good", "recommendations": []}
        
        summary = {
            "total_records": total_records,
            "data_quality_score": quality_metrics.get('overall_score', 0) if quality_metrics else 0,
            "total_entities": len(entity_counts) if entity_counts else 0,
            "active_systems": len(analytics.get('source_distribution', {})) if analytics else 0,
            "total_amount": analytics.get('amount_stats', {}).get('total', 0) if analytics else 0,
            "average_amount": analytics.get('amount_stats', {}).get('average', 0) if analytics else 0,
            "records_today": 0,
            "compliance_score": assessment.get('compliance_score', 80),
            "data_health": assessment.get('data_health', 'good'),
            "ai_recommendations": assessment.get('recommendations', [])
        }
        
        return summary
    
    def _get_recent_ingestions(self, limit: int = 5, user_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Get recent ingestion logs
        [Fix] Added user_id filtering
        """
        query = self.db.query(DataIngestionLog)
        
        # [Fix] Apply user filter
        if user_id is not None:
            query = query.filter(DataIngestionLog.user_id == user_id)
            
        recent_logs = query.order_by(DataIngestionLog.created_at.desc()).limit(limit).all()
        
        ingestions = []
        for log in recent_logs:
            ingestions.append({
                "id": log.id,
                "file_name": log.file_name,
                "status": log.status,
                "rows_processed": log.rows_processed,
                "rows_inserted": log.rows_inserted,
                "quality_score": log.quality_score,
                "created_at": log.created_at.isoformat() if log.created_at else None,
                "primary_entity": log.ai_insights.get('primary_entity', 'Unknown') if isinstance(getattr(log, 'ai_insights', None), dict) else 'Unknown'
            })
        
        return ingestions
    
    def _get_fallback_dashboard_data(self) -> Dict[str, Any]:
        """Get fallback dashboard data"""
        return {
            "entity_counts": {},
            "data_quality": {"overall_score": 0},
            "unified_data_sample": [],
            "analytics": {},
            "recent_ingestions": [],
            "schema_evolution": {},
            "summary_metrics": {
                "total_records": 0,
                "data_quality_score": 0,
                "total_entities": 0,
                "active_systems": 0,
                "total_amount": 0,
                "average_amount": 0,
                "records_today": 0,
                "compliance_score": 0,
                "data_health": "unknown",
                "ai_recommendations": ["System initialization in progress"]
            },
            "generated_at": datetime.utcnow().isoformat()
        }
    
    def get_table_preview(self, table_name: str, limit: int = 5, user_id: Optional[int] = None) -> Dict[str, Any]:
        """Get preview of any table with strict user isolation"""
        try:
            # Check if table exists
            inspector = inspect(self.db.bind)
            if table_name not in inspector.get_table_names():
                raise ValueError(f"Table '{table_name}' does not exist.")

            columns = [col['name'] for col in inspector.get_columns(table_name)]
            total_cols = len(columns)

            # Security check: Ensure table has ingestion_log_id to link to user
            if 'ingestion_log_id' not in columns:
                if user_id is not None:
                    # If user is not admin/system and table has no ownership info, deny access
                    # Assuming basic users shouldn't access system tables directly via this endpoint
                    logger.warning(f"User {user_id} attempted to access system table {table_name}")
                    return {
                        "table_name": table_name,
                        "shape": (0, total_cols),
                        "columns": columns,
                        "data": [],
                        "message": "Access restricted: System table"
                    }

            # Build secure queries
            base_query = f"FROM {table_name} t"
            where_clause = "WHERE 1=1"
            params = {"limit": limit}

            if user_id is not None and 'ingestion_log_id' in columns:
                base_query += " JOIN data_ingestion_logs l ON t.ingestion_log_id = l.id"
                where_clause += " AND l.user_id = :user_id"
                params["user_id"] = user_id

            # Get total count securely
            count_sql = f"SELECT COUNT(t.id) {base_query} {where_clause}"
            total_rows = self.db.execute(text(count_sql), params).scalar()

            # Print shape
            print(f"Table: {table_name}")
            print(f"Shape: ({total_rows}, {total_cols})")

            # Get top N rows securely
            data_sql = f"SELECT t.* {base_query} {where_clause} LIMIT :limit"
            result = self.db.execute(text(data_sql), params)
            
            rows = []
            for row in result:
                row_dict = {}
                for i, col_name in enumerate(result.keys()):
                    val = row[i]
                    if isinstance(val, datetime):
                        val = val.isoformat()
                    row_dict[col_name] = val
                rows.append(row_dict)

            return {
                "table_name": table_name,
                "shape": (total_rows, total_cols),
                "columns": columns,
                "data": rows
            }

        except Exception as e:
            logger.error(f"Error getting table preview for {table_name}: {e}")
            raise