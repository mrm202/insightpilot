from pydantic import BaseModel
from typing import Optional, Dict, Any, List
from datetime import datetime

class BiasTestRequest(BaseModel):
    model_id: str
    test_data: Dict[str, Any]
    protected_attributes: List[str]
    fairness_threshold: float = 0.8

class BiasReport(BaseModel):
    model_id: str
    test_date: datetime
    overall_fairness_score: float
    attribute_scores: Dict[str, float]
    bias_detected: bool
    recommendations: List[str]

class ModelAuditRequest(BaseModel):
    model_id: str
    audit_scope: List[str]
    regulatory_frameworks: List[str]

class EthicsComplianceScore(BaseModel):
    model_id: str
    overall_score: float
    component_scores: Dict[str, float]
    compliance_status: str
    last_audit_date: datetime