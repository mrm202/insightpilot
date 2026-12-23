from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime, timedelta
from database.session import get_db
from utils.dependencies import get_current_user
from .schemas import (
    SecurityEventCreate, SecurityEventResponse,
    ThreatIntelligenceCreate, ThreatIntelligenceResponse,
    AccessLogQuery, AccessLogResponse, ComplianceReportResponse
)
from .service import SecurityAuditService
from auth.models import User

router = APIRouter(prefix="/security-audit", tags=["Security & Audit"])

@router.post("/security-events", response_model=SecurityEventResponse)
def log_security_event(
    event: SecurityEventCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Log a security event"""
    service = SecurityAuditService(db)
    return service.log_security_event(event, current_user.id)

@router.get("/security-events", response_model=List[SecurityEventResponse])
def get_security_events(
    severity: Optional[str] = None,
    resolved: Optional[bool] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get security events with filtering"""
    service = SecurityAuditService(db)
    events = service.get_security_events(severity, resolved)
    return events[skip:skip + limit]

@router.post("/threat-intelligence", response_model=ThreatIntelligenceResponse)
def add_threat_intelligence(
    threat: ThreatIntelligenceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Add threat intelligence data"""
    service = SecurityAuditService(db)
    # Changed from current_user.username to current_user.email
    return service.add_threat_intelligence(threat, current_user.email)

@router.post("/access-logs", response_model=List[AccessLogResponse])
def get_access_logs(
    query: AccessLogQuery,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get access logs with filtering"""
    service = SecurityAuditService(db)
    logs = service.get_access_logs(query)
    return logs[skip:skip + limit]

@router.get("/compliance-report", response_model=ComplianceReportResponse)
def get_compliance_report(
    start_date: datetime,
    end_date: datetime,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Generate compliance report"""
    service = SecurityAuditService(db)
    return service.generate_compliance_report(start_date, end_date)

@router.post("/access-log")
def log_access_event(
    resource_type: str,
    resource_id: str,
    action: str,
    ip_address: str,
    user_agent: str,
    success: bool = True,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Log an access event"""
    service = SecurityAuditService(db)
    return service.log_access(
        user_id=current_user.id,
        resource_type=resource_type,
        resource_id=resource_id,
        action=action,
        ip_address=ip_address,
        user_agent=user_agent,
        success=success
    )

@router.get("/dashboard-metrics")
def get_security_dashboard_metrics(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get security dashboard metrics"""
    service = SecurityAuditService(db)
    
    # Last 30 days metrics
    end_date = datetime.utcnow()
    start_date = end_date - timedelta(days=30)
    
    report = service.generate_compliance_report(start_date, end_date)
    
    return {
        "period": "last_30_days",
        "critical_events": report["security_metrics"]["critical_events"],
        "failed_access_attempts": report["security_metrics"]["failed_access_attempts"],
        "compliance_score": report["security_metrics"]["soc2_compliance_score"],
        "threat_level": "medium"  # Would be calculated from threat intelligence
    }