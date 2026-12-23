from pydantic import BaseModel
from typing import Optional, Dict, Any, List
from datetime import datetime

class DataConsentCreate(BaseModel):
    user_id: str
    consent_type: str
    consent_given: bool
    purpose: str
    data_categories: List[str]
    expiration_date: Optional[datetime] = None

class DataConsentResponse(BaseModel):
    id: int
    user_id: str
    consent_type: str
    consent_given: bool
    consent_date: datetime
    expiration_date: Optional[datetime] = None
    
    class Config:
        from_attributes = True

class DataRetentionCreate(BaseModel):
    consent_id: int
    data_type: str
    retention_period_days: int
    anonymization_required: bool = False

class PDPLRequest(BaseModel):
    action_type: str  # access, rectification, deletion
    user_id: str
    data_subject: str
    request_details: Dict[str, Any]

class DataMaskingRequest(BaseModel):
    data: Dict[str, Any]
    masking_type: str  # anonymize, pseudonymize, tokenize
    fields_to_mask: List[str]

class DataClassificationResponse(BaseModel):
    sensitivity_level: str
    data_categories: List[str]
    pdpl_requirements: List[str]
    classification_confidence: float
    masking_recommendation: str

class DataLocalizationCheck(BaseModel):
    data_type: str
    data_categories: List[str]
    destination_country: str
    purpose: str
    storage_duration: int

class DataLocalizationResponse(BaseModel):
    compliance_status: str
    localization_requirements: List[str]
    restrictions: List[str]
    recommendations: List[str]
    risk_level: str

class ComplianceDashboard(BaseModel):
    period_days: int
    total_requests: int
    completed_requests: int
    success_rate: float
    average_compliance_score: float
    pending_actions: int