from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from database.session import get_db
from utils.dependencies import get_current_user
from .schemas import BiasTestRequest, ModelAuditRequest
from .service import EthicalAIService

router = APIRouter(prefix="/ethical-ai", tags=["Ethical AI Governance"])

@router.post("/bias-test")
def test_bias(
    request: BiasTestRequest,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    service = EthicalAIService(db)
    return service.test_bias(request, current_user)

@router.post("/model-audit")
def audit_model(
    request: ModelAuditRequest,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    service = EthicalAIService(db)
    return service.audit_model(request, current_user)

@router.post("/governance-report")
def generate_governance_report(
    model_ids: List[str],
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    service = EthicalAIService(db)
    return service.generate_governance_report(model_ids, current_user)

@router.get("/compliance-frameworks")
def get_compliance_frameworks():
    return {
        "frameworks": [
            "EU AI Act",
            "UAE AI Regulations", 
            "OECD AI Principles",
            "IEEE Ethically Aligned Design",
            "Singapore Model AI Governance Framework"
        ]
    }