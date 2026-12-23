import hashlib
import json
from sqlalchemy.orm import Session
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from .models import DataMaskingLog, DataConsent, DataRetention, PDPLComplianceLog
from .schemas import DataConsentCreate, DataRetentionCreate, PDPLRequest, DataMaskingRequest
from utils.watsonx import ai_service
from utils.logger import logger


class PDPLComplianceService:
    def __init__(self, db: Session):
        self.db = db
        self.classification_service = DataClassificationService(db)
        self.localization_service = DataLocalizationService(db)

    def create_consent(self, consent: DataConsentCreate, user_id: str) -> DataConsent:
        """Create data consent record with validation"""
        db_consent = DataConsent(
            **consent.dict(),
            consent_date=datetime.utcnow(),
            created_by=user_id,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        self.db.add(db_consent)
        self.db.commit()
        self.db.refresh(db_consent)
        return db_consent

    def process_pdpl_request(self, request: PDPLRequest, user_id: str) -> PDPLComplianceLog:
        """Process PDPL data subject requests"""
        return self.enhanced_process_pdpl_request(request, user_id)

    def enhanced_process_pdpl_request(self, request: PDPLRequest, user_id: str) -> PDPLComplianceLog:
        """Enhanced PDPL request processing with AI classification"""
        log_entry = PDPLComplianceLog(
            action_type=request.action_type,
            user_id=request.user_id,
            data_subject=request.data_subject,
            request_details=request.request_details,
            created_by=user_id,
            status="processing",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        self.db.add(log_entry)
        self.db.commit()
        
        try:
            # Classify the data sensitivity
            classification = self.classification_service.classify_sensitive_data(
                request.request_details.get('data', {})
            )
            
            # Process based on classification and action type
            if request.action_type == "access":
                result = self._enhanced_access_request(request, classification)
            elif request.action_type == "rectification":
                result = self._enhanced_rectification_request(request, classification)
            elif request.action_type == "deletion":
                result = self._enhanced_deletion_request(request, classification)
            elif request.action_type == "portability":
                result = self._process_data_portability(request, classification)
            else:
                result = {"error": "Unknown action type"}
            
            # Calculate compliance score
            compliance_score = self._calculate_compliance_score(result, classification)
            
            log_entry.response_details = result
            log_entry.compliance_score = compliance_score
            log_entry.status = "completed" if "error" not in result else "failed"
            log_entry.completion_date = datetime.utcnow()
            log_entry.updated_at = datetime.utcnow()
            
            self.db.commit()
            return log_entry
            
        except Exception as e:
            log_entry.status = "failed"
            log_entry.response_details = {"error": str(e)}
            log_entry.updated_at = datetime.utcnow()
            self.db.commit()
            logger.error(f"PDPL request processing failed: {e}")
            raise

    def _enhanced_access_request(self, request: PDPLRequest, classification: Dict) -> Dict[str, Any]:
        """Enhanced data access with proper masking based on sensitivity"""
        data_subject = request.data_subject
        data = self._gather_subject_data(data_subject)
        
        if not data:
            return {"error": "No data found for the specified data subject"}
        
        # Apply masking based on classification
        masked_data = data.copy()
        for field_name, field_value in data.items():
            if field_value is not None:
                field_classification = self._get_field_classification(field_name, classification)
                sensitivity = field_classification.get('sensitivity', 'low')
                
                if sensitivity == 'high':
                    masked_data[field_name] = self._anonymize_value(field_value)
                elif sensitivity == 'medium':
                    masked_data[field_name] = self._pseudonymize_value(field_value)
        
        return {
            "message": "Data access provided with PDPL compliance masking",
            "data_subject": data_subject,
            "provided_data": masked_data,
            "sensitivity_level": classification.get('sensitivity_level'),
            "masking_applied": True,
            "timestamp": datetime.utcnow().isoformat()
        }

    def _enhanced_rectification_request(self, request: PDPLRequest, classification: Dict) -> Dict[str, Any]:
        """Enhanced data rectification with validation"""
        data_subject = request.data_subject
        corrections = request.request_details.get('corrections', {})
        
        # Validate corrections don't introduce sensitive data
        validation_result = self._validate_corrections(corrections, classification)
        if not validation_result.get('valid', True):
            return {"error": "Corrections validation failed", "details": validation_result}
        
        # Apply corrections
        update_results = self._apply_data_corrections(data_subject, corrections)
        
        return {
            "message": "Data rectification completed",
            "data_subject": data_subject,
            "corrections_applied": corrections,
            "update_results": update_results,
            "timestamp": datetime.utcnow().isoformat()
        }

    def _enhanced_deletion_request(self, request: PDPLRequest, classification: Dict) -> Dict[str, Any]:
        """Enhanced deletion with verification and logging"""
        data_subject = request.data_subject
        
        # Implement actual deletion across multiple tables
        deletion_results = self._execute_data_deletion(data_subject)
        
        # Log the deletion for compliance
        self._log_data_deletion(data_subject, request.user_id, deletion_results)
        
        return {
            "message": f"Data deletion completed for {data_subject}",
            "deletion_timestamp": datetime.utcnow().isoformat(),
            "records_deleted": deletion_results.get('total_deleted', 0),
            "tables_affected": deletion_results.get('tables_affected', []),
            "verification_hash": hashlib.sha256(
                f"{data_subject}{datetime.utcnow().isoformat()}".encode()
            ).hexdigest()
        }

    def _process_data_portability(self, request: PDPLRequest, classification: Dict) -> Dict[str, Any]:
        """Process data portability requests (PDPL Article 20)"""
        data_subject = request.data_subject
        
        # Gather all data for the subject
        portable_data = self._gather_portable_data(data_subject)
        
        if not portable_data:
            return {"error": "No data found for data subject"}
        
        # Format according to common standards (JSON, XML)
        export_format = request.request_details.get('format', 'json')
        formatted_data = self._format_portable_data(portable_data, export_format)
        
        # Generate secure download (in real implementation)
        download_info = self._generate_secure_download_url(formatted_data, data_subject)
        
        return {
            "message": "Data portability request completed",
            "data_subject": data_subject,
            "format": export_format,
            "data_categories": list(portable_data.keys()),
            "data_size_bytes": len(str(formatted_data)),
            "download_info": download_info
        }

    def _execute_data_deletion(self, data_subject: str) -> Dict[str, Any]:
        """Execute actual data deletion across database tables"""
        deletion_results = {
            'total_deleted': 0,
            'tables_affected': [],
            'errors': []
        }
        
        try:
            # Import models for deletion
            from core_data_transformation.models import Customer, Invoice, Supplier
            
            # Delete from customers table
            customer_deleted = self.db.query(Customer).filter(
                (Customer.id_external == data_subject) | 
                (Customer.email == data_subject)
            ).delete(synchronize_session=False)
            
            if customer_deleted > 0:
                deletion_results['tables_affected'].append('customers')
                deletion_results['total_deleted'] += customer_deleted
            
            # Delete from suppliers table
            supplier_deleted = self.db.query(Supplier).filter(
                (Supplier.id_external == data_subject) |
                (Supplier.name.ilike(f"%{data_subject}%"))
            ).delete(synchronize_session=False)
            
            if supplier_deleted > 0:
                deletion_results['tables_affected'].append('suppliers')
                deletion_results['total_deleted'] += supplier_deleted
            
            # Commit the deletions
            self.db.commit()
            
        except Exception as e:
            self.db.rollback()
            deletion_results['errors'].append(str(e))
            logger.error(f"Data deletion error for {data_subject}: {e}")
        
        return deletion_results

    def _gather_subject_data(self, data_subject: str) -> Dict[str, Any]:
        """Gather all data for a data subject"""
        from core_data_transformation.models import Customer, Invoice, Supplier
        
        subject_data = {}
        
        # Find customer data
        customer = self.db.query(Customer).filter(
            (Customer.id_external == data_subject) | 
            (Customer.email == data_subject)
        ).first()
        
        if customer:
            subject_data['customer'] = {
                'name': customer.name,
                'id_external': customer.id_external,
                'email': customer.email,
                'phone': customer.phone,
                'region': customer.region
            }
        
        # Find supplier data
        supplier = self.db.query(Supplier).filter(
            (Supplier.id_external == data_subject) |
            (Supplier.name.ilike(f"%{data_subject}%"))
        ).first()
        
        if supplier:
            subject_data['supplier'] = {
                'name': supplier.name,
                'id_external': supplier.id_external,
                'business_type': supplier.business_type,
                'region': supplier.region
            }
        
        return subject_data

    def _gather_portable_data(self, data_subject: str) -> Dict[str, Any]:
        """Gather comprehensive data for portability"""
        return self._gather_subject_data(data_subject)

    def _format_portable_data(self, data: Dict, format_type: str) -> str:
        """Format data for portability"""
        if format_type == 'json':
            return json.dumps(data, indent=2, default=str)
        elif format_type == 'xml':
            # Basic XML formatting
            xml_parts = ['<portable_data>']
            for key, value in data.items():
                if isinstance(value, dict):
                    xml_parts.append(f'<{key}>')
                    for sub_key, sub_value in value.items():
                        xml_parts.append(f'<{sub_key}>{sub_value}</{sub_key}>')
                    xml_parts.append(f'</{key}>')
                else:
                    xml_parts.append(f'<{key}>{value}</{key}>')
            xml_parts.append('</portable_data>')
            return '\n'.join(xml_parts)
        else:
            return str(data)

    def _generate_secure_download_url(self, data: str, data_subject: str) -> Dict[str, Any]:
        """Generate secure download information"""
        # In production, this would generate actual signed URLs
        import uuid
        download_id = str(uuid.uuid4())
        
        return {
            "download_id": download_id,
            "expires_at": (datetime.utcnow() + timedelta(hours=24)).isoformat(),
            "access_method": "GET /api/pdpl-compliance/downloads/" + download_id
        }

    def _log_data_deletion(self, data_subject: str, user_id: str, results: Dict):
        """Log data deletion for compliance"""
        deletion_log = PDPLComplianceLog(
            action_type="deletion",
            user_id=user_id,
            data_subject=data_subject,
            request_details={"deletion_request": "full_deletion"},
            response_details=results,
            status="completed",
            completion_date=datetime.utcnow(),
            compliance_score=0.95,  # High score for successful deletion
            created_by=user_id,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        self.db.add(deletion_log)
        self.db.commit()

    def _get_field_classification(self, field_name: str, classification: Dict) -> Dict[str, Any]:
        """Get classification for a specific field"""
        field_sensitivity = "low"
        
        high_sensitivity_fields = ['passport', 'emirates_id', 'credit_card', 'bank_account']
        medium_sensitivity_fields = ['email', 'phone', 'address', 'salary']
        
        field_lower = field_name.lower()
        
        if any(hs in field_lower for hs in high_sensitivity_fields):
            field_sensitivity = "high"
        elif any(ms in field_lower for ms in medium_sensitivity_fields):
            field_sensitivity = "medium"
        
        return {
            "sensitivity": field_sensitivity,
            "field_name": field_name
        }

    def _validate_corrections(self, corrections: Dict, classification: Dict) -> Dict[str, Any]:
        """Validate data corrections for compliance"""
        validation_results = {
            "valid": True,
            "warnings": [],
            "errors": []
        }
        
        for field, new_value in corrections.items():
            field_class = self._get_field_classification(field, classification)
            
            if field_class['sensitivity'] == 'high':
                validation_results['warnings'].append(
                    f"High sensitivity field '{field}' modification requires additional verification"
                )
            
            # Basic validation rules
            if field == 'email' and '@' not in str(new_value):
                validation_results['errors'].append(f"Invalid email format for {field}")
            elif field == 'phone' and not str(new_value).replace('+', '').replace(' ', '').isdigit():
                validation_results['warnings'].append(f"Potential invalid phone format for {field}")
        
        validation_results['valid'] = len(validation_results['errors']) == 0
        return validation_results

    def _apply_data_corrections(self, data_subject: str, corrections: Dict) -> Dict[str, Any]:
        """Apply data corrections to the database"""
        results = {
            "applied_corrections": 0,
            "failed_corrections": 0,
            "details": []
        }
        
        try:
            from core_data_transformation.models import Customer, Supplier
            
            # Apply to customer records
            customer_updates = self.db.query(Customer).filter(
                (Customer.id_external == data_subject) | 
                (Customer.email == data_subject)
            ).update(corrections, synchronize_session=False)
            
            if customer_updates > 0:
                results["applied_corrections"] += customer_updates
                results["details"].append(f"Updated {customer_updates} customer records")
            
            # Apply to supplier records  
            supplier_updates = self.db.query(Supplier).filter(
                (Supplier.id_external == data_subject) |
                (Supplier.name.ilike(f"%{data_subject}%"))
            ).update(corrections, synchronize_session=False)
            
            if supplier_updates > 0:
                results["applied_corrections"] += supplier_updates
                results["details"].append(f"Updated {supplier_updates} supplier records")
            
            self.db.commit()
            
        except Exception as e:
            self.db.rollback()
            results["failed_corrections"] += 1
            results["details"].append(f"Error applying corrections: {str(e)}")
            logger.error(f"Data correction error: {e}")
        
        return results

    def _calculate_compliance_score(self, result: Dict, classification: Dict) -> float:
        """Calculate PDPL compliance score for the request"""
        base_score = 0.8
        
        # Positive factors
        if classification.get('sensitivity_level') == 'high':
            base_score += 0.1
        if 'error' not in result:
            base_score += 0.1
        if result.get('masking_applied'):
            base_score += 0.05
        
        return min(round(base_score, 2), 1.0)

    def mask_data(self, request: DataMaskingRequest, user_id: str) -> Dict[str, Any]:
        """Mask sensitive data with enhanced algorithms"""
        masked_data = request.data.copy()
        masking_details = []
        
        for field in request.fields_to_mask:
            if field in masked_data and masked_data[field] is not None:
                original_value = masked_data[field]
                
                if request.masking_type == "anonymize":
                    masked_data[field] = self._anonymize_value(original_value)
                elif request.masking_type == "pseudonymize":
                    masked_data[field] = self._pseudonymize_value(original_value)
                elif request.masking_type == "tokenize":
                    masked_data[field] = self._tokenize_value(original_value)
                else:
                    masked_data[field] = self._default_mask_value(original_value)
                
                masking_details.append({
                    "field": field,
                    "original_value": str(original_value)[:50] + "..." if len(str(original_value)) > 50 else str(original_value),
                    "masked_value": masked_data[field],
                    "algorithm": request.masking_type
                })
        
        # Log masking operation - FIX: Use user_id (string) instead of User object
        masking_log = DataMaskingLog(
            original_data_ref=str(request.data)[:200],
            masked_data_ref=str(masked_data)[:200],
            masking_type=request.masking_type,
            masking_algorithm="enhanced_hash_based",
            compliance_level="high",
            created_by=user_id,  # This should be a string, not User object
            created_at=datetime.utcnow()
        )
        self.db.add(masking_log)
        self.db.commit()
        
        return {
            "original_data": request.data,
            "masked_data": masked_data,
            "masking_details": masking_details,
            "masking_log_id": masking_log.id
        }

    def _anonymize_value(self, value: Any) -> str:
        """Strong anonymization (irreversible)"""
        value_str = str(value).encode('utf-8')
        return f"anon_{hashlib.sha256(value_str).hexdigest()[:16]}"

    def _pseudonymize_value(self, value: Any) -> str:
        """Pseudonymization (potentially reversible with key)"""
        value_str = str(value).encode('utf-8')
        return f"pseudo_{hashlib.sha3_256(value_str).hexdigest()[:20]}"

    def _tokenize_value(self, value: Any) -> str:
        """Tokenization for secure storage"""
        value_str = str(value).encode('utf-8')
        return f"tok_{hashlib.blake2b(value_str).hexdigest()[:24]}"

    def _default_mask_value(self, value: Any) -> str:
        """Default masking for unknown types"""
        value_str = str(value)
        if len(value_str) <= 3:
            return "***"
        return value_str[0] + "***" + value_str[-1]

    def check_retention_compliance(self) -> List[Dict[str, Any]]:
        """Check data retention compliance across all data"""
        compliance_issues = []
        
        # Check customer data retention
        from core_data_transformation.models import Customer
        old_customers = self.db.query(Customer).filter(
            Customer.created_at < datetime.utcnow() - timedelta(days=365 * 7)  # 7 years
        ).all()
        
        for customer in old_customers:
            compliance_issues.append({
                "entity": "Customer",
                "id": customer.id,
                "name": customer.name,
                "created_at": customer.created_at,
                "issue": "Data exceeds recommended retention period",
                "severity": "medium",
                "action_required": "Review for deletion"
            })
        
        return compliance_issues

    def manage_consent_lifecycle(self) -> Dict[str, Any]:
        """Manage consent lifecycle - expire old consents"""
        expired_consents = self.db.query(DataConsent).filter(
            DataConsent.expiration_date < datetime.utcnow(),
            DataConsent.consent_given == True
        ).all()
        
        results = {
            "expired_consents": len(expired_consents),
            "updated_consents": 0,
            "details": []
        }
        
        for consent in expired_consents:
            consent.consent_given = False
            consent.updated_at = datetime.utcnow()
            results["updated_consents"] += 1
            results["details"].append(f"Expired consent for user {consent.user_id}")
        
        self.db.commit()
        return results
    
    def get_active_consents(self, user_id: str) -> List[DataConsent]:
        """Get all active consents for a user"""
        return self.db.query(DataConsent).filter(
            DataConsent.user_id == user_id,
            DataConsent.consent_given == True,
            DataConsent.expiration_date > datetime.utcnow()
        ).all()

    def revoke_consent(self, consent_id: int, user_id: str) -> DataConsent:
        """Revoke a specific consent"""
        consent = self.db.query(DataConsent).filter(
            DataConsent.id == consent_id,
            DataConsent.user_id == user_id
        ).first()
        
        if not consent:
            raise ValueError("Consent not found")
        
        consent.consent_given = False
        consent.updated_at = datetime.utcnow()
        self.db.commit()
        
        return consent
    
    def execute_retention_policies(self) -> Dict[str, Any]:
        """Execute automated data retention policies"""
        results = {
            "records_deleted": 0,
            "tables_affected": [],
            "errors": []
        }
        
        # Delete data older than retention period
        retention_cutoff = datetime.utcnow() - timedelta(days=365 * 7)  # 7 years
        
        try:
            from core_data_transformation.models import Customer, Invoice
            
            # Delete old invoices
            invoice_deleted = self.db.query(Invoice).filter(
                Invoice.created_at < retention_cutoff
            ).delete(synchronize_session=False)
            
            if invoice_deleted > 0:
                results["records_deleted"] += invoice_deleted
                results["tables_affected"].append("invoices")
            
            self.db.commit()
            
        except Exception as e:
            self.db.rollback()
            results["errors"].append(str(e))
        
        return results
    
class DataClassificationService:
    def __init__(self, db: Session):
        self.db = db
    
    def classify_sensitive_data(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """AI-powered data classification for PDPL compliance"""
        prompt = f"""
        CLASSIFY THIS DATA FOR PDPL COMPLIANCE AND RETURN JSON:

        DATA: {json.dumps(data, indent=2)}

        UAE PDPL SENSITIVE DATA CATEGORIES:
        - Personal Identification: name, ID numbers, passport, etc.
        - Contact Information: email, phone, address
        - Financial Data: bank accounts, credit cards, transactions
        - Health Information: medical records, conditions
        - Biometric Data: fingerprints, facial recognition
        - Location Data: GPS coordinates, tracking
        - Special Categories: religious, political, union membership

        Return JSON format:
        {{
            "sensitivity_level": "high|medium|low",
            "data_categories": ["category1", "category2"],
            "pdpl_requirements": ["consent_required", "encryption_required", "retention_limits"],
            "classification_confidence": 0.95,
            "masking_recommendation": "anonymize|pseudonymize|tokenize|none"
        }}
        """
        
        try:
            response = ai_service.generate_response(prompt=prompt, task_type="data_classification")
            classification = ai_service.extract_json_from_output(response)
            return classification if isinstance(classification, dict) else self._fallback_classification(data)
        except Exception as e:
            logger.error(f"AI classification failed: {e}")
            return self._fallback_classification(data)
    
    def _fallback_classification(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Fallback classification using rule-based approach"""
        sensitive_keywords = {
            'high': ['passport', 'emirates_id', 'credit_card', 'bank_account', 'medical', 'biometric'],
            'medium': ['email', 'phone', 'address', 'salary', 'nationality'],
            'low': ['name', 'company', 'department']
        }
        
        sensitivity_level = "low"
        categories = []
        
        for key, value in data.items():
            key_lower = str(key).lower()
            for level, keywords in sensitive_keywords.items():
                if any(keyword in key_lower for keyword in keywords):
                    if level == "high" or (level == "medium" and sensitivity_level != "high"):
                        sensitivity_level = level
                    categories.append(f"{key}:{level}")
        
        return {
            "sensitivity_level": sensitivity_level,
            "data_categories": list(set(categories)),
            "pdpl_requirements": ["basic_encryption"] if sensitivity_level != "low" else [],
            "classification_confidence": 0.7,
            "masking_recommendation": "anonymize" if sensitivity_level == "high" else "pseudonymize"
        }
    
class DataLocalizationService:
    def __init__(self, db: Session):
        self.db = db
    
    def check_data_localization(self, data_flow: Dict[str, Any]) -> Dict[str, Any]:
        """Check if data flow complies with UAE data localization laws"""
        prompt = f"""
        ANALYZE DATA FLOW FOR UAE DATA LOCALIZATION COMPLIANCE:

        DATA FLOW: {json.dumps(data_flow, indent=2)}

        UAE DATA LOCALIZATION REQUIREMENTS:
        - Critical data must remain within UAE borders
        - Government data requires special handling
        - Financial data has specific export restrictions
        - Health data requires MoHAP approval for transfer
        - Cross-border transfers require adequacy decisions

        Return JSON analysis:
        {{
            "compliance_status": "compliant|non_compliant|conditional",
            "localization_requirements": ["requirement1", "requirement2"],
            "restrictions": ["cannot_export", "requires_approval"],
            "recommendations": ["store_locally", "encrypt_before_transfer"],
            "risk_level": "high|medium|low"
        }}
        """
        
        try:
            response = ai_service.generate_response(prompt=prompt, task_type="compliance_check")
            analysis = ai_service.extract_json_from_output(response)
            return analysis if isinstance(analysis, dict) else self._fallback_localization_check(data_flow)
        except Exception as e:
            logger.error(f"AI localization check failed: {e}")
            return self._fallback_localization_check(data_flow)
    
    def _fallback_localization_check(self, data_flow: Dict) -> Dict[str, Any]:
        """Fallback rule-based localization check"""
        restricted_categories = ['government', 'financial', 'health', 'critical_infrastructure']
        
        data_type = data_flow.get('data_type', '').lower()
        destination = data_flow.get('destination', '').lower()
        
        is_restricted = any(category in data_type for category in restricted_categories)
        is_uae_destination = 'uae' in destination or 'dubai' in destination or 'abu dhabi' in destination
        
        if is_restricted and not is_uae_destination:
            return {
                "compliance_status": "non_compliant",
                "localization_requirements": ["data_must_remain_in_uae"],
                "restrictions": ["cannot_export"],
                "recommendations": ["store_in_uae_cloud", "seek_regulatory_approval"],
                "risk_level": "high"
            }
        
        return {
            "compliance_status": "compliant",
            "localization_requirements": [],
            "restrictions": [],
            "recommendations": ["monitor_data_transfers"],
            "risk_level": "low"
        }