from sqlalchemy import func
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import Any, Dict, List
from database.session import get_db
from utils.dependencies import get_current_user
from .schemas import (
    DataConsentCreate, DataConsentResponse,
    DataRetentionCreate, PDPLRequest, DataMaskingRequest
)
from .models import PDPLComplianceLog
from .service import DataClassificationService, DataLocalizationService, PDPLComplianceService

router = APIRouter(prefix="/pdpl-compliance", tags=["PDPL Compliance"])

@router.post("/consents", response_model=DataConsentResponse)
def create_consent(
    consent: DataConsentCreate,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    service = PDPLComplianceService(db)
    return service.create_consent(consent, str(current_user.id))

@router.post("/pdpl-requests")
def process_pdpl_request(
    request: PDPLRequest,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    service = PDPLComplianceService(db)
    return service.process_pdpl_request(request, str(current_user.id))

@router.post("/data-masking")
def mask_data(
    request: DataMaskingRequest,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    service = PDPLComplianceService(db)
    return service.mask_data(request, str(current_user.id))


@router.get("/retention-compliance")
def check_retention_compliance(
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    service = PDPLComplianceService(db)
    return service.check_retention_compliance()

@router.post("/data-classification")
def classify_data_sensitivity(
    data: Dict[str, Any],
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    """Classify data sensitivity for PDPL compliance"""
    service = PDPLComplianceService(db)
    classification_service = DataClassificationService(db)
    
    result = classification_service.classify_sensitive_data(data)
    return result

@router.post("/localization-check")
def check_data_localization(
    data_flow: Dict[str, Any],
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    """Check data flow for UAE localization compliance"""
    service = DataLocalizationService(db)
    result = service.check_data_localization(data_flow)
    return result

@router.post("/enhanced-pdpl-requests")
def process_enhanced_pdpl_request(
    request: PDPLRequest,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    """Process PDPL requests with AI-enhanced classification"""
    service = PDPLComplianceService(db)
    return service.enhanced_process_pdpl_request(request, str(current_user.id))

@router.get("/compliance-dashboard")
def get_compliance_dashboard(
    days: int = 30,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    """Get PDPL compliance dashboard metrics"""
    service = PDPLComplianceService(db)
    
    # Calculate metrics
    total_requests = db.query(PDPLComplianceLog).count()
    completed_requests = db.query(PDPLComplianceLog).filter(
        PDPLComplianceLog.status == "completed"
    ).count()
    avg_compliance_score = db.query(func.avg(PDPLComplianceLog.compliance_score)).scalar() or 0
    
    return {
        "period_days": days,
        "total_requests": total_requests,
        "completed_requests": completed_requests,
        "success_rate": completed_requests / total_requests if total_requests > 0 else 0,
        "average_compliance_score": round(avg_compliance_score, 2),
        "pending_actions": db.query(PDPLComplianceLog).filter(
            PDPLComplianceLog.status == "processing"
        ).count()
    }

@router.get("/consents/active")
def get_active_consents(
    user_id: str,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    """Get active consents for a user"""
    service = PDPLComplianceService(db)
    return service.get_active_consents(user_id)

@router.post("/consents/{consent_id}/revoke")
def revoke_consent(
    consent_id: int,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    """Revoke a specific consent"""
    service = PDPLComplianceService(db)
    return service.revoke_consent(consent_id, str(current_user.id))

@router.post("/retention/execute-policies")
def execute_retention_policies(
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    """Execute automated data retention policies"""
    service = PDPLComplianceService(db)
    return service.execute_retention_policies()

@router.post("/consent-lifecycle/manage")
def manage_consent_lifecycle(
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    """Manage consent lifecycle (expire old consents)"""
    service = PDPLComplianceService(db)
    return service.manage_consent_lifecycle()

@router.get("/data-subject/{data_subject}/data")
def get_data_subject_data(
    data_subject: str,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    """Get all data for a specific data subject"""
    service = PDPLComplianceService(db)
    return service._gather_subject_data(data_subject)