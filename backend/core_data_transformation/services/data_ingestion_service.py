# core_data_transformation/services/data_ingestion_service.py
import io
import json
import pandas as pd
from sqlalchemy.orm import Session
from typing import List, Dict, Any, Tuple, Optional, Callable
from datetime import datetime, timezone

from ..schemas import DataUploadRequest, IngestionResult, SchemaMapping
from ..models import DataIngestionLog
from .base_service import BaseService
from ..core_data_utils.file_processor import FileProcessor
from utils.dataframe_utils import dataframe_utils
from utils.logger import logger
from utils.watsonx import ai_service
from utils.json_utils import json_extractor
from .ai_mapping_service import AIMappingService
from .data_transformation_service import DataTransformationService
from .entity_insertion_service import EntityInsertionService
from .quality_service import QualityService

# Prompts
from ..prompts import (
    QUALITY_PRECHECK_PROMPT,
    VALIDATE_MAPPINGS_PROMPT,
    OPTIMIZE_TRANSFORMATIONS_PROMPT,
    COMPREHENSIVE_VALIDATION_PROMPT,
    COMPREHENSIVE_INSIGHTS_PROMPT,
    ERROR_ANALYSIS_PROMPT
)

class DataIngestionService(BaseService):
    """AI enhanced data ingestion pipeline with robust error handling"""
    
    def __init__(self, db: Session):
        super().__init__(db)
        
        self.file_processor = FileProcessor()
        self.ai_mapper = AIMappingService(db)
        self.transformer = DataTransformationService(db)
        self.entity_inserter = EntityInsertionService(db)
        self.quality_checker = QualityService(db)
    
    def ingest_data(
        self, 
        request: DataUploadRequest,
        progress_callback: Optional[Callable[[str, float, int], None]] = None
    ) -> IngestionResult:
        """
        Main ingestion method with progress tracking
        
        Args:
            request: Data upload request
            progress_callback: Optional callback function(step, percentage, rows_processed)
        
        Returns:
            IngestionResult with processing details
        """
        def update_progress(step: str, percentage: float, rows: int = 0):
            """Safe progress updater"""
            if progress_callback:
                try:
                    progress_callback(step, percentage, rows)
                except Exception as e:
                    logger.warning(f"Progress callback failed: {e}")
                    
        log = DataIngestionLog(
            file_name=request.file_name,
            source_type=str(request.source_type),
            source_system=request.source_system,
            business_unit=request.business_unit,
            status="processing",
            started_at=datetime.now(timezone.utc),
            user_id=request.user_id
        )
        self.db.add(log)
        self.safe_commit()
        self.set_in_cache("current_log_id", log.id)

        # Initialize variable for column analysis to ensure scope visibility
        column_analysis_result = {}

        try:
            self.clear_cache()
            
            # Step 1: File Processing (10-15%)
            update_progress("Processing file", 10)
            logger.info("Step 1: Robust AI powered file processing")
            df, header_row = self._process_file_with_robust_detection(request)
            if df is None or df.empty:
                raise ValueError("Empty or invalid file after preprocessing")
            original_shape = df.shape
            update_progress("File processed", 15, len(df))

            # Step 2: Quality Precheck (15-20%)
            update_progress("Quality pre-check", 18)
            logger.info("Step 2: AI data quality pre assessment")
            # self._perform_ai_quality_precheck(df, request.file_name)

            # Step 3: Analysis (20-30%)
            update_progress("Analyzing data structure", 22)
            logger.info("Step 3: AI data structure analysis & Primary Entity ID")
            analysis = self.ai_mapper.analyze_data_structure(df, request.file_name)
            primary_entity = str(analysis.primary_entity_recommendation or "Unified")
            logger.info(f"Recommended Primary: {primary_entity}")
            update_progress("Structure analyzed", 30)

            # Step 3.5: Column Analysis (30-35%)
            # This step provides semantic understanding of columns without blocking execution
            update_progress("Analyzing columns semantics", 32)
            logger.info("Step 3.5: AI Column Semantic Analysis")
            
            try:
                # Robust call with fallback inside ai_mapper
                column_analysis_result = self.ai_mapper.analyze_columns(df, request.file_name)
                
                # Check for validity before accessing keys to prevent KeyError
                if column_analysis_result and isinstance(column_analysis_result, dict):
                    # Use .get() for safe access
                    cols_analyzed = column_analysis_result.get('column_analysis', {})
                    analyzed_count = len(cols_analyzed) if cols_analyzed else 0
                    logger.info(f"Analyzed {analyzed_count} columns")
                else:
                    logger.warning("Column analysis returned empty or invalid structure")
                    column_analysis_result = {}
            
            except Exception as col_err:
                # Log but continue - strictly non-blocking
                logger.warning(f"Column analysis step encountered non-fatal error: {col_err}")
                column_analysis_result = {}
            
            update_progress("Columns analyzed", 35)

            # Step 4: Mapping (35-45%)
            update_progress("Generating schema mappings", 38)
            logger.info("Step 4: AI schema mapping")
            sample_data = dataframe_utils.prepare_dataframe_for_ai(df, 10)
            
            # Use column analysis results in schema mapping
            initial_mappings = self.ai_mapper.generate_schema_mappings(
                analysis, sample_data, request.file_name, column_analysis=column_analysis_result
            )
            
            if not initial_mappings:
                fallback_analysis = {
                    "entity_identification": analysis.top_3_entity_suggestions,
                    "primary_entity": primary_entity
                }
                initial_mappings = self._generate_robust_fallback_mappings(df, fallback_analysis)
            
            update_progress("Validating mappings", 42)
            validated_mappings = self._validate_mappings_with_ai(
                initial_mappings, df, request.file_name
            )
            update_progress("Mappings validated", 45)

            # Step 5: Transformation Strategy (45-50%)
            update_progress("Planning transformations", 46)
            logger.info("Step 5: AI transformation planning")
            strategy = self.ai_mapper.generate_transformation_strategy(df, validated_mappings)
            optimized_strategy = self._optimize_transformations_with_ai(strategy, df.shape)
            update_progress("Transformation strategy ready", 50)

            # Step 6: Transformation (50-65%)
            update_progress("Applying transformations", 52)
            logger.info("Step 6: Applying AI guided transformations")
            transformed_df, enhanced_mappings = self.transformer.apply_transformations_with_ai_mapping(
                df, validated_mappings, analysis
            )
            update_progress("Transformations complete", 65, len(transformed_df))

            # Step 7: Validation (65-70%)
            update_progress("Validating transformed data", 67)
            logger.info("Step 7: AI data validation")
            self._perform_comprehensive_ai_validation(
                transformed_df, enhanced_mappings, request.file_name
            )
            update_progress("Validation complete", 70)

            # Step 8: Insertion (70-85%)
            update_progress("Inserting data into database", 72)
            logger.info("Step 8: Smart Entity Insertion with Dependency Resolution")
            insertion_results = self.entity_inserter.smart_insert_data(
                transformed_df, enhanced_mappings, log.id, primary_entity_hint=primary_entity
            )
            insertion_results = self._ensure_insertion_results_structure(
                insertion_results, transformed_df
            )
            update_progress("Data inserted", 85, insertion_results.get('total_inserted', 0))

            # Step 9: Quality & Insights (85-95%)
            # update_progress("Generating quality report", 88)
            # logger.info("Step 9: AI enhanced quality reporting & insights")
            # quality_report = self.quality_checker.generate_comprehensive_quality_report(
            #     transformed_df, insertion_results, enhanced_mappings
            # )
            
            # update_progress("Generating insights", 92)
            # ai_insights = self._generate_comprehensive_ai_insights(
            #     transformed_df, insertion_results, quality_report, 
            #     request.file_name, original_shape
            # )
            quality_report = {}
            ai_insights = {}
            
            # Include Column Analysis in final insights if available
            if column_analysis_result:
                if not isinstance(ai_insights, dict): 
                    ai_insights = {}
                ai_insights['column_analysis'] = column_analysis_result
            
            self._update_ingestion_log_with_ai(
                log, len(df), insertion_results, quality_report, enhanced_mappings, ai_insights
            )
            update_progress("Processing complete", 95)

            # Build Result
            rows_inserted = insertion_results.get('total_inserted', 0)
            quality_report_payload = (
                quality_report.dict() if hasattr(quality_report, "dict") 
                else (quality_report if isinstance(quality_report, dict) else {})
            )
            
            raw_anomalies = getattr(
                quality_report, "anomalies", quality_report_payload.get("anomalies", [])
            )
            anomalies = [
                json.dumps(a) if isinstance(a, dict) else str(a) 
                for a in raw_anomalies
            ] if isinstance(raw_anomalies, list) else []

            result = IngestionResult(
                log_id=log.id,
                rows_processed=len(df),
                rows_inserted=rows_inserted,
                quality_report=quality_report_payload,
                anomalies=anomalies,
                schema_mappings=[
                    m.dict() for m in enhanced_mappings if hasattr(m, "dict")
                ] if enhanced_mappings else [],
                ai_insights=ai_insights if isinstance(ai_insights, dict) else {},
                created_tables=list(insertion_results.get('entities_created', {}).keys()),
                warnings=insertion_results.get('warnings', [])
            )
            
            update_progress("Ingestion completed", 100, rows_inserted)
            return result

        except Exception as e:
            self._handle_ingestion_error_with_ai(log, str(e), request.file_name)
            logger.error(f"Data ingestion failed: {e}", exc_info=True)
            raise
        
    def _ensure_insertion_results_structure(
        self, insertion_results: Any, df: pd.DataFrame
    ) -> Dict[str, Any]:
        """Ensure insertion results have required structure"""
        if not isinstance(insertion_results, dict):
            return self._create_fallback_insertion_results(df)
        
        required_keys = [
            'total_inserted', 'entities_created', 'relationships_established',
            'schema_evolutions', 'errors', 'warnings'
        ]
        
        for key in required_keys:
            if key not in insertion_results:
                if key in ['total_inserted', 'relationships_established']:
                    insertion_results[key] = 0
                elif key in ['entities_created', 'schema_evolutions']:
                    insertion_results[key] = {}
                else:
                    insertion_results[key] = []
        
        return insertion_results

    def _process_file_with_robust_detection(
        self, request: DataUploadRequest
    ) -> Tuple[pd.DataFrame, int]:
        """Process file with fallback mechanisms"""
        try:
            source_type_val = (
                request.source_type.value if hasattr(request.source_type, "value")
                else str(request.source_type)
            )
            df, header_row = self.file_processor.read_and_preprocess_file(
                request.file_content, source_type_val, request.file_name
            )
            return df, header_row
        except Exception as e:
            logger.warning(f"Primary file processing failed: {e}, trying fallback")
            try:
                if str(request.source_type).lower() in ['excel', 'xlsx', 'xls']:
                    df = pd.read_excel(io.BytesIO(request.file_content))
                else:
                    df = pd.read_csv(io.BytesIO(request.file_content))
                return df, 0
            except Exception as fallback_error:
                logger.error(f"Fallback file processing also failed: {fallback_error}")
                return pd.DataFrame(), 0
    
    def _perform_ai_quality_precheck(
        self, df: pd.DataFrame, file_name: str
    ) -> Dict[str, Any]:
        """AI-powered quality pre-check"""
        try:
            serializable_sample_data = dataframe_utils.prepare_dataframe_for_ai(df, 5)
            prompt = QUALITY_PRECHECK_PROMPT.format(
                file_name=file_name,
                data_shape=df.shape,
                sample_data=json.dumps(serializable_sample_data, indent=2, default=str)
            )
            response = ai_service.generate_response(prompt, "quality_precheck")
            result = json_extractor.extract_json_from_response(response, "quality_precheck")
            return result if isinstance(result, dict) else {"data_quality_risk": "medium"}
        except Exception as e:
            logger.warning(f"AI quality precheck failed: {e}")
            return {"data_quality_risk": "medium"}

    def _validate_mappings_with_ai(
        self, mappings: List[SchemaMapping], df: pd.DataFrame, file_name: str
    ) -> List[SchemaMapping]:
        """AI-powered mapping validation"""
        if not mappings:
            return []

        mappings_data = []
        for i, mapping in enumerate(mappings):
            try:
                mapping_dict = mapping.dict() if hasattr(mapping, "dict") else {
                    'entity': str(mapping.entity),
                    'confidence': getattr(mapping, 'confidence', 0.0),
                    'field_mappings': getattr(mapping, 'field_mappings', {}),
                    'transformation_rules': getattr(mapping, 'transformation_rules', {})
                }
                mapping_dict['original_index'] = i
                mappings_data.append(mapping_dict)
            except Exception as e:
                logger.warning(f"Failed to serialize mapping {i}: {e}")
                continue

        serializable_sample_data = dataframe_utils.prepare_dataframe_for_ai(df, 3)
        prompt = VALIDATE_MAPPINGS_PROMPT.format(
            file_name=file_name,
            mappings=json.dumps(mappings_data, indent=2, default=str),
            sample_data=json.dumps(serializable_sample_data, indent=2, default=str)
        )

        try:
            response = ai_service.generate_response(prompt, "mapping_validation")
            logger.info(f"[AI] Mapping validation response received")

            validation_result = json_extractor.extract_json_from_response(
                response, "mapping_validation"
            )
            
            if isinstance(validation_result, dict):
                validated_mappings = []
                validated_items = validation_result.get("validated_mappings", [])
                
                if validated_items:
                    for item in validated_items:
                        idx = item.get("original_index")
                        if idx is not None and 0 <= idx < len(mappings):
                            validated_mappings.append(mappings[idx])
                    
                    return validated_mappings if validated_mappings else mappings
            
            return mappings
        except Exception as e:
            logger.warning(f"AI mapping validation failed: {e}, using original mappings")
            return mappings
 
    def _optimize_transformations_with_ai(
        self, strategy: Dict[str, Any], data_shape: Tuple[int, int]
    ) -> Dict[str, Any]:
        """AI-powered transformation optimization"""
        prompt = OPTIMIZE_TRANSFORMATIONS_PROMPT.format(
            strategy=json.dumps(strategy, indent=2, default=str),
            data_shape=data_shape
        )
        try:
            response = ai_service.generate_response(prompt, "transformation_optimization")
            logger.info(f"[AI] Transformation optimization response received")
            return json_extractor.extract_json_from_response(response)
        except Exception as e:
            logger.warning(f"AI transformation optimization failed: {e}")
            return strategy
    
    def _perform_comprehensive_ai_validation(
        self, df: pd.DataFrame, mappings: List[SchemaMapping], file_name: str
    ) -> Dict[str, Any]:
        """Comprehensive AI validation before insertion"""
        sample_data = dataframe_utils.prepare_dataframe_for_ai(df, 5)
        mappings_data = [m.dict() for m in mappings if hasattr(m, "dict")]
        
        prompt = COMPREHENSIVE_VALIDATION_PROMPT.format(
            file_name=file_name,
            data_shape=df.shape,
            mappings=json.dumps(mappings_data, indent=2, default=str),
            sample_data=json.dumps(sample_data, indent=2, default=str)
        )
        
        try:
            response = ai_service.generate_response(prompt, "pre_insertion_validation")
            logger.info(f"[AI] Pre-insertion validation response received")
            result = json_extractor.extract_json_from_response(response)
            return result if isinstance(result, dict) else {
                "proceed_with_insertion": True,
                "validation_confidence": 0.7
            }
        except Exception as e:
            logger.warning(f"AI pre-insertion validation failed: {e}")
            return {"proceed_with_insertion": True, "validation_confidence": 0.7}
    
    def _generate_comprehensive_ai_insights(
        self, df: pd.DataFrame, insertion_results: Dict,
        quality_report: Any, file_name: str, original_shape: Tuple[int, int]
    ) -> Dict[str, Any]:
        """Generate comprehensive AI-powered business insights"""
        try:
            insertion_results = (
                insertion_results if isinstance(insertion_results, dict)
                else self._create_fallback_insertion_results(df)
            )
            
            total_inserted = insertion_results.get('total_inserted', 0)
            entities_created = insertion_results.get('entities_created', {})
            entities_created_list = (
                list(entities_created.keys()) if isinstance(entities_created, dict) else []
            )

            quality_report_dict = (
                quality_report.dict() if hasattr(quality_report, "dict")
                else (quality_report if isinstance(quality_report, dict) else {})
            )
            quality_score = quality_report_dict.get('overall_score', 0.0)

            prompt_data = {
                "file_name": file_name,
                "original_shape": original_shape,
                "final_shape": df.shape,
                "total_inserted": total_inserted,
                "entities_created_list": str(entities_created_list),
                "quality_score": quality_score
            }

            prompt = COMPREHENSIVE_INSIGHTS_PROMPT.format(**prompt_data)
            response = ai_service.generate_response(prompt, "business_insights")
            result = json_extractor.extract_json_from_response(response)
            
            return result if isinstance(result, dict) else self._get_fallback_ai_insights()

        except Exception as e:
            logger.warning(f"AI business insights generation failed: {e}")
            return self._get_fallback_ai_insights()
    
    def _get_fallback_ai_insights(self) -> Dict[str, Any]:
        """Fallback insights when AI generation fails"""
        return {
            "business_value_assessment": {
                "immediate_value": "unknown",
                "strategic_value": "unknown",
                "roi_potential": "unknown"
            },
            "key_insights": ["AI insights unavailable due to processing error"],
            "optimization_recommendations": ["Review data quality and processing logs"],
            "risk_assessment": {
                "compliance_risk": "unknown",
                "data_quality_risk": "unknown",
                "operational_risk": "unknown"
            },
            "processing_notes": ["Fallback insights provided due to AI service issue"]
        }
    
    def _update_ingestion_log_with_ai(
        self, log, rows_processed, insertion_results, quality_report, mappings, ai_insights
    ):
        """Update ingestion log with results and AI insights"""
        if not isinstance(insertion_results, dict):
            insertion_results = {"total_inserted": 0}

        log.rows_processed = rows_processed
        log.rows_inserted = insertion_results.get('total_inserted', 0)
        
        log.quality_score = (
            getattr(quality_report, 'overall_score', 0) 
            if hasattr(quality_report, 'overall_score')
            else (quality_report.get('overall_score') if isinstance(quality_report, dict) else None)
        )
        
        log.schema_mapping = [
            m.dict() for m in mappings if hasattr(m, "dict")
        ] if mappings else []
        
        log.anomalies_detected = (
            getattr(quality_report, 'anomaly_count', 0)
            if hasattr(quality_report, 'anomaly_count')
            else (quality_report.get('anomaly_count', 0) if isinstance(quality_report, dict) else 0)
        )
        
        log.ai_insights = ai_insights if isinstance(ai_insights, dict) else {}
        log.status = "completed"
        log.completed_at = datetime.now(timezone.utc)
        
        self.safe_commit()
        logger.info("✅ Ingestion log updated with AI insights")
    
    def _create_fallback_insertion_results(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Create fallback insertion results structure"""
        return {
            'total_inserted': 0,
            'entities_created': {},
            'relationships_established': 0,
            'schema_evolutions': [],
            'errors': ['Insertion failed, using fallback results'],
            'warnings': ['Data processing completed but insertion failed']
        }
    
    def _handle_ingestion_error_with_ai(
        self, log, error_message: str, file_name: str
    ):
        """Handle ingestion error with AI analysis"""
        log.status = "failed"
        log.error_message = error_message
        log.completed_at = datetime.now(timezone.utc)
        
        error_analysis = self._analyze_error_comprehensively_with_ai(
            error_message, file_name
        )
        log.ai_insights = {"error_analysis": error_analysis}
        
        self.safe_commit()
        logger.error(f"❌ Data ingestion failed: {error_message}")
    
    def _analyze_error_comprehensively_with_ai(
        self, error_message: str, file_name: str
    ) -> Dict[str, Any]:
        """Comprehensive AI-powered error analysis"""
        prompt = ERROR_ANALYSIS_PROMPT.format(
            file_name=file_name,
            error_message=error_message
        )
        try:
            response = ai_service.generate_response(prompt, "comprehensive_error_analysis")
            return json_extractor.extract_json_from_response(response)
        except Exception as e:
            logger.warning(f"AI comprehensive error analysis failed: {e}")
            return {
                "root_cause_analysis": "Analysis unavailable",
                "error_severity": "unknown",
                "immediate_actions": ["Review error manually"],
                "prevention_strategies": [],
                "alternative_approaches": [],
                "estimated_resolution_time": "unknown"
            }

    def _generate_robust_fallback_mappings(
        self, df: pd.DataFrame, analysis: Dict[str, Any]
    ) -> List[SchemaMapping]:
        """Generate fallback mappings when AI mapping fails"""
        from ..schemas import SchemaMapping
        
        mappings = []
        entity_identification = analysis.get("entity_identification", [])
        columns_lower = {col: col.lower() for col in df.columns}
        
        # Configuration for Entity Detection keywords
        entity_configs = {
            "invoice": {
                "keywords": ["invoice", "inv_no", "bill_no"],
                "mapping": {
                    "number": ["invoice", "number", "no", "id"],
                    "date": ["date", "dt"],
                    "total_amount": ["total", "amount", "grand", "net"],
                    "currency": ["curr"],
                    "status": ["status"],
                    "customer_id": ["customer", "client"]
                }
            },
            "customer": {
                "keywords": ["customer", "client", "contact"],
                "mapping": {
                    "name": ["name", "customer", "client"],
                    "email": ["email", "mail"],
                    "phone": ["phone", "mobile", "tel"],
                    "address": ["address", "loc", "city", "street"],
                    "id_external": ["id", "code", "no"]
                }
            },
            "unified": {
                "keywords": [],
                "mapping": {
                    "transaction_date": ["date", "time"],
                    "amount": ["amount", "total", "value", "price"],
                    "description": ["desc", "note", "comment", "name"],
                    "currency": ["curr"]
                }
            }
        }

        # Detect likely entities
        detected_entities = []
        for entity_key, config in entity_configs.items():
            ai_suggested = any(
                entity_key in str(e).lower() for e in entity_identification
            )
            keyword_match = any(
                any(k in col_lower for k in config['keywords'])
                for col_lower in columns_lower.values()
            )
            
            if ai_suggested or keyword_match:
                detected_entities.append(entity_key)

        if not detected_entities:
            detected_entities = ["unified"]

        # Generate mappings for detected entities
        for entity_type in detected_entities:
            field_map = {}
            config = entity_configs.get(entity_type, entity_configs['unified'])
            
            for col_original, col_lower in columns_lower.items():
                mapped_target = None
                
                # Try to map column to target fields based on keywords
                for target_field, keywords in config['mapping'].items():
                    if any(k in col_lower for k in keywords):
                        mapped_target = target_field
                        break
                
                # If mapped, add to dict
                if mapped_target:
                    field_map[col_original] = mapped_target

            if field_map:
                mappings.append(SchemaMapping(
                    entity=entity_type,
                    confidence=0.6,
                    field_mappings=field_map,
                    transformation_rules=[]
                ))
        
        logger.info(f"Generated {len(mappings)} robust fallback mappings")
        return mappings