from pydantic import BaseModel
from typing import Optional, Dict, Any, List
from datetime import datetime

class SecurityEventCreate(BaseModel):
    event_type: str
    severity: str = "medium"
    description: str
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    event_data: Optional[Dict[str, Any]] = None

class SecurityEventResponse(BaseModel):
    id: int
    event_type: str
    severity: str
    description: str
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    resolved: bool
    created_at: datetime
    user_id: Optional[int] = None
    
    class Config:
        from_attributes = True

class ThreatIntelligenceCreate(BaseModel):
    threat_type: str
    source: str
    indicator: str
    severity: str
    confidence_score: Optional[float] = None

class ThreatIntelligenceResponse(BaseModel):
    id: int
    threat_type: str
    source: str
    indicator: str
    severity: str
    confidence_score: float
    is_active: bool
    created_at: datetime
    
    class Config:
        from_attributes = True

class AccessLogQuery(BaseModel):
    user_id: Optional[int] = None
    resource_type: Optional[str] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None

class AccessLogResponse(BaseModel):
    id: int
    user_id: int
    resource_type: str
    resource_id: Optional[str] = None
    action: str
    ip_address: str
    success: bool
    access_time: datetime
    
    class Config:
        from_attributes = True

class ComplianceReportResponse(BaseModel):
    report_period: Dict[str, str]
    security_metrics: Dict[str, Any]
    recommendations: List[str]