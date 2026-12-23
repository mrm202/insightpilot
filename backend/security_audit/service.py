from sqlalchemy.orm import Session
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from .models import SecurityEvent, AccessLog, ThreatIntelligence
from .schemas import SecurityEventCreate, ThreatIntelligenceCreate, AccessLogQuery, SecurityEventResponse
import hashlib
import jwt
from utils.config import settings

class SecurityAuditService:
    def __init__(self, db: Session):
        self.db = db
    
    def log_security_event(self, event: SecurityEventCreate, user_id: Optional[int] = None) -> SecurityEvent:
        db_event = SecurityEvent(
            **event.dict(),
            user_id=user_id,
            created_by="system" if not user_id else str(user_id)
        )
        self.db.add(db_event)
        self.db.commit()
        self.db.refresh(db_event)
        
        # Real-time anomaly detection
        self._check_anomaly_patterns(db_event)
        
        return db_event
    
    def get_security_events(self, severity: Optional[str] = None, resolved: Optional[bool] = None) -> List[SecurityEvent]:
        """Get security events with filtering"""
        query = self.db.query(SecurityEvent)
        
        if severity:
            query = query.filter(SecurityEvent.severity == severity)
        if resolved is not None:
            query = query.filter(SecurityEvent.resolved == resolved)
            
        return query.order_by(SecurityEvent.created_at.desc()).all()
    
    def _check_anomaly_patterns(self, event: SecurityEvent):
        """Check for behavioral anomalies"""
        if event.user_id:
            recent_events = self.db.query(SecurityEvent).filter(
                SecurityEvent.user_id == event.user_id,
                SecurityEvent.created_at >= datetime.utcnow() - timedelta(hours=1)
            ).count()
            
            if recent_events > 10:  # Threshold for unusual activity
                event.severity = "high"
                self.db.commit()
                self._trigger_incident_response(event)
    
    def _trigger_incident_response(self, event: SecurityEvent):
        """Trigger incident response for high-severity events"""
        # Log the incident response
        incident_event = SecurityEventCreate(
            event_type="incident_response_triggered",
            severity="high",
            description=f"Incident response triggered for security event {event.id}",
            event_data={"original_event_id": event.id, "response_type": "automated"}
        )
        self.log_security_event(incident_event)
    
    def log_access(self, user_id: int, resource_type: str, resource_id: str, 
                  action: str, ip_address: str, user_agent: str, success: bool = True) -> AccessLog:
        db_access = AccessLog(
            user_id=user_id,
            resource_type=resource_type,
            resource_id=resource_id,
            action=action,
            ip_address=ip_address,
            user_agent=user_agent,
            success=success,
            access_time=datetime.utcnow(),
            details={"status": "success" if success else "failed"},
            created_by=str(user_id)
        )
        self.db.add(db_access)
        self.db.commit()
        self.db.refresh(db_access)
        return db_access
    
    def get_access_logs(self, query: AccessLogQuery) -> List[AccessLog]:
        db_query = self.db.query(AccessLog)
        
        if query.user_id:
            db_query = db_query.filter(AccessLog.user_id == query.user_id)
        if query.resource_type:
            db_query = db_query.filter(AccessLog.resource_type == query.resource_type)
        if query.start_date:
            db_query = db_query.filter(AccessLog.access_time >= query.start_date)
        if query.end_date:
            db_query = db_query.filter(AccessLog.access_time <= query.end_date)
        
        return db_query.order_by(AccessLog.access_time.desc()).all()
    
    def add_threat_intelligence(self, threat: ThreatIntelligenceCreate, user_id: str) -> ThreatIntelligence:
        # Validate threat intelligence
        confidence_score = self._validate_threat_indicators(threat.indicator, threat.threat_type)
        
        db_threat = ThreatIntelligence(
            **threat.dict(exclude={"confidence_score"}),
            confidence_score=confidence_score,
            first_seen=datetime.utcnow(),
            last_seen=datetime.utcnow(),
            is_active=True,
            created_by=user_id
        )
        self.db.add(db_threat)
        self.db.commit()
        self.db.refresh(db_threat)
        return db_threat
    
    def _validate_threat_indicators(self, indicator: str, threat_type: str) -> float:
        """Validate threat indicators"""
        validation_rules = {
            "malware_ip": self._validate_ip_threat,
            "phishing_domain": self._validate_domain_threat,
            "malicious_hash": self._validate_hash_threat
        }
        
        validator = validation_rules.get(threat_type, lambda x: 0.5)
        return validator(indicator)
    
    def _validate_ip_threat(self, ip: str) -> float:
        """Validate IP threat"""
        # Simple validation - in production, integrate with threat intelligence APIs
        suspicious_patterns = ['192.168.', '10.0.', '172.16.']
        if any(ip.startswith(pattern) for pattern in suspicious_patterns):
            return 0.3  # Lower confidence for private IPs
        return 0.8
    
    def _validate_domain_threat(self, domain: str) -> float:
        """Validate domain threat"""
        suspicious_tlds = ['.tk', '.ml', '.ga', '.cf']
        if any(domain.endswith(tld) for tld in suspicious_tlds):
            return 0.9
        return 0.5
    
    def _validate_hash_threat(self, file_hash: str) -> float:
        """Validate file hash threat"""
        # Simple length-based validation
        if len(file_hash) in [32, 40, 64]:  # MD5, SHA-1, SHA-256
            return 0.7
        return 0.3

    def generate_compliance_report(self, start_date: datetime, end_date: datetime) -> Dict[str, Any]:
        """Generate compliance report"""
        total_events = self.db.query(SecurityEvent).filter(
            SecurityEvent.created_at.between(start_date, end_date)
        ).count()
        
        critical_events = self.db.query(SecurityEvent).filter(
            SecurityEvent.severity == "critical",
            SecurityEvent.created_at.between(start_date, end_date)
        ).count()
        
        access_logs_count = self.db.query(AccessLog).filter(
            AccessLog.access_time.between(start_date, end_date)
        ).count()
        
        failed_access_count = self.db.query(AccessLog).filter(
            AccessLog.success == False,
            AccessLog.access_time.between(start_date, end_date)
        ).count()
        
        # Calculate compliance scores
        soc2_score = self._calculate_soc2_compliance(start_date, end_date)
        iso27001_score = self._calculate_iso27001_compliance(start_date, end_date)
        
        return {
            "report_period": {"start": start_date.isoformat(), "end": end_date.isoformat()},
            "security_metrics": {
                "total_security_events": total_events,
                "critical_events": critical_events,
                "access_logs_analyzed": access_logs_count,
                "failed_access_attempts": failed_access_count,
                "soc2_compliance_score": soc2_score,
                "iso27001_compliance_score": iso27001_score
            },
            "recommendations": self._generate_security_recommendations(
                total_events, critical_events, failed_access_count
            )
        }
    
    def _calculate_soc2_compliance(self, start_date: datetime, end_date: datetime) -> float:
        """Calculate SOC2 compliance score"""
        # Simplified calculation - in production, use actual SOC2 criteria
        total_checks = 5
        passed_checks = 4  # Placeholder
        return passed_checks / total_checks
    
    def _calculate_iso27001_compliance(self, start_date: datetime, end_date: datetime) -> float:
        """Calculate ISO27001 compliance score"""
        # Simplified calculation
        total_controls = 10
        implemented_controls = 8  # Placeholder
        return implemented_controls / total_controls
    
    def _generate_security_recommendations(self, total_events: int, critical_events: int, failed_access: int) -> List[str]:
        """Generate security recommendations"""
        recommendations = []
        
        if critical_events > 5:
            recommendations.append("Implement additional monitoring for critical security events")
        
        if failed_access > 50:
            recommendations.append("Review and strengthen authentication mechanisms")
        
        if total_events > 1000:
            recommendations.append("Consider implementing SIEM system for better event correlation")
        
        # Always include baseline recommendations
        recommendations.extend([
            "Regular security awareness training for all employees",
            "Quarterly penetration testing and vulnerability assessments",
            "Maintain incident response plan with regular drills"
        ])
        
        return recommendations