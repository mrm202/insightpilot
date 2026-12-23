from sqlalchemy import Column, Float, String, Text, JSON, DateTime, Boolean, ForeignKey, Integer
from sqlalchemy.orm import relationship
from database.base import Base
from datetime import datetime

class SecurityEvent(Base):
    __tablename__ = "security_events"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    event_type = Column(String(100), nullable=False)
    severity = Column(String(50), default="medium")
    description = Column(Text)
    ip_address = Column(String(45))
    user_agent = Column(Text)
    event_data = Column(JSON)
    resolved = Column(Boolean, default=False)
    resolution_details = Column(Text)
    created_by = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)
    
    user = relationship("User", back_populates="security_events")

class AccessLog(Base):
    __tablename__ = "access_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    resource_type = Column(String(100), nullable=False)
    resource_id = Column(String(255))
    action = Column(String(50), nullable=False)
    ip_address = Column(String(45))
    user_agent = Column(Text)
    access_time = Column(DateTime(timezone=True), default=datetime.utcnow)
    success = Column(Boolean, default=True)
    details = Column(JSON)
    created_by = Column(String(255), nullable=False)
    
    user = relationship("User", back_populates="access_logs")

class ThreatIntelligence(Base):
    __tablename__ = "threat_intelligence"
    
    id = Column(Integer, primary_key=True, index=True)
    threat_type = Column(String(100), nullable=False)
    source = Column(String(255))
    indicator = Column(Text)
    severity = Column(String(50))
    confidence_score = Column(Float)
    first_seen = Column(DateTime(timezone=True), default=datetime.utcnow)
    last_seen = Column(DateTime(timezone=True), default=datetime.utcnow)
    is_active = Column(Boolean, default=True)
    threat_metadata = Column(JSON)
    created_by = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

class SecurityIncident(Base):
    __tablename__ = "security_incidents"
    
    id = Column(Integer, primary_key=True, index=True)
    incident_type = Column(String(100), nullable=False)
    severity = Column(String(50), nullable=False)
    status = Column(String(50), default="open")
    title = Column(String(255), nullable=False)
    description = Column(Text)
    affected_systems = Column(JSON)
    impact_assessment = Column(JSON)
    detection_method = Column(String(100))
    detection_time = Column(DateTime(timezone=True), default=datetime.utcnow)
    containment_time = Column(DateTime(timezone=True))
    resolution_time = Column(DateTime(timezone=True))
    root_cause_analysis = Column(Text)
    remediation_actions = Column(JSON)
    lessons_learned = Column(Text)
    created_by = Column(String(255))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

class ComplianceControl(Base):
    __tablename__ = "compliance_controls"
    
    id = Column(Integer, primary_key=True, index=True)
    framework = Column(String(100), nullable=False)
    control_id = Column(String(100), nullable=False)
    control_name = Column(String(255), nullable=False)
    control_description = Column(Text)
    implementation_status = Column(String(50), default="not_implemented")
    evidence_required = Column(Boolean, default=True)
    last_audit_date = Column(DateTime(timezone=True))
    next_audit_date = Column(DateTime(timezone=True))
    compliance_score = Column(Integer)
    automated_check = Column(Boolean, default=False)
    check_script = Column(Text)
    created_by = Column(String(255))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

class AuditLog(Base):
    __tablename__ = "audit_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    audit_type = Column(String(100), nullable=False)
    event_timestamp = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    user_id = Column(String(255))
    user_role = Column(String(100))
    action = Column(String(255), nullable=False)
    resource_type = Column(String(100))
    resource_id = Column(String(255))
    ip_address = Column(String(45))
    user_agent = Column(Text)
    outcome = Column(String(50))
    details = Column(JSON)
    session_id = Column(String(255))
    correlation_id = Column(String(255))
    risk_level = Column(String(50), default="low")

class PenetrationTest(Base):
    __tablename__ = "penetration_tests"
    
    id = Column(Integer, primary_key=True, index=True)
    test_name = Column(String(255), nullable=False)
    test_type = Column(String(100), nullable=False)
    status = Column(String(50), default="scheduled")
    target_systems = Column(JSON)
    scope = Column(Text)
    start_time = Column(DateTime(timezone=True), default=datetime.utcnow)
    end_time = Column(DateTime(timezone=True))
    vulnerabilities_found = Column(Integer, default=0)
    critical_count = Column(Integer, default=0)
    high_count = Column(Integer, default=0)
    medium_count = Column(Integer, default=0)
    low_count = Column(Integer, default=0)
    test_report_url = Column(String(500))
    tester = Column(String(255))
    recommendations = Column(JSON)
    retest_required = Column(Boolean, default=False)
    created_by = Column(String(255))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)

class Vulnerability(Base):
    __tablename__ = "vulnerabilities"
    
    id = Column(Integer, primary_key=True, index=True)
    cve_id = Column(String(50))
    title = Column(String(255), nullable=False)
    description = Column(Text)
    severity = Column(String(50), nullable=False)
    cvss_score = Column(String(10))
    affected_components = Column(JSON)
    detection_date = Column(DateTime(timezone=True), default=datetime.utcnow)
    remediation_deadline = Column(DateTime(timezone=True))
    status = Column(String(50), default="open")
    remediation_plan = Column(Text)
    risk_accepted_reason = Column(Text)
    patch_available = Column(Boolean, default=False)
    patch_deployed = Column(Boolean, default=False)
    created_by = Column(String(255))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

class EncryptionKey(Base):
    __tablename__ = "encryption_keys"
    
    id = Column(Integer, primary_key=True, index=True)
    key_name = Column(String(255), nullable=False)
    key_type = Column(String(100), nullable=False)
    algorithm = Column(String(100))
    key_size = Column(Integer)
    key_usage = Column(String(100))
    key_state = Column(String(50), default="active")
    creation_date = Column(DateTime(timezone=True), default=datetime.utcnow)
    activation_date = Column(DateTime(timezone=True), default=datetime.utcnow)
    expiration_date = Column(DateTime(timezone=True))
    last_rotation_date = Column(DateTime(timezone=True))
    next_rotation_date = Column(DateTime(timezone=True))
    key_store = Column(String(255))
    key_version = Column(String(50))
    compliance_status = Column(String(50), default="compliant")
    created_by = Column(String(255))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)

class ThirdPartyRisk(Base):
    __tablename__ = "third_party_risks"
    
    id = Column(Integer, primary_key=True, index=True)
    vendor_name = Column(String(255), nullable=False)
    vendor_type = Column(String(100))
    service_provided = Column(Text)
    risk_level = Column(String(50), default="medium")
    last_assessment_date = Column(DateTime(timezone=True), default=datetime.utcnow)
    next_assessment_date = Column(DateTime(timezone=True))
    compliance_status = Column(String(50))
    data_access_level = Column(String(100))
    security_certifications = Column(JSON)
    contract_end_date = Column(DateTime(timezone=True))
    risk_mitigation_plan = Column(Text)
    assessment_report_url = Column(String(500))
    created_by = Column(String(255))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

class SecurityPolicy(Base):
    __tablename__ = "security_policies"
    
    id = Column(Integer, primary_key=True, index=True)
    policy_name = Column(String(255), nullable=False)
    policy_version = Column(String(50), nullable=False)
    policy_type = Column(String(100))
    status = Column(String(50), default="draft")
    content = Column(Text)
    effective_date = Column(DateTime(timezone=True), default=datetime.utcnow)
    review_date = Column(DateTime(timezone=True))
    approval_date = Column(DateTime(timezone=True))
    approved_by = Column(String(255))
    compliance_frameworks = Column(JSON)
    created_by = Column(String(255))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

class BehavioralAnomaly(Base):
    __tablename__ = "behavioral_anomalies"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String(255))
    anomaly_type = Column(String(100), nullable=False)
    severity = Column(String(50), default="medium")
    confidence_score = Column(Float)
    baseline_behavior = Column(JSON)
    detected_behavior = Column(JSON)
    risk_score = Column(Float)
    investigation_status = Column(String(50), default="new")
    investigation_notes = Column(Text)
    automated_response = Column(String(255))
    created_by = Column(String(255))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    resolved_at = Column(DateTime(timezone=True))

class ZeroTrustRule(Base):
    __tablename__ = "zero_trust_rules"
    
    id = Column(Integer, primary_key=True, index=True)
    rule_name = Column(String(255), nullable=False)
    rule_type = Column(String(100))
    condition = Column(JSON)
    action = Column(String(100))
    priority = Column(Integer, default=100)
    enabled = Column(Boolean, default=True)
    last_evaluated = Column(DateTime(timezone=True), default=datetime.utcnow)
    evaluation_count = Column(Integer, default=0)
    created_by = Column(String(255))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

class ThreatIntelligenceFeed(Base):
    __tablename__ = "threat_intelligence_feeds"
    
    id = Column(Integer, primary_key=True, index=True)
    feed_name = Column(String(255), nullable=False)
    feed_type = Column(String(100))
    source = Column(String(255))
    last_update = Column(DateTime(timezone=True), default=datetime.utcnow)
    update_frequency = Column(String(50))
    enabled = Column(Boolean, default=True)
    confidence_rating = Column(String(50))
    indicators_count = Column(Integer, default=0)
    last_indicators_update = Column(DateTime(timezone=True), default=datetime.utcnow)
    created_by = Column(String(255))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)

class SecurityTraining(Base):
    __tablename__ = "security_trainings"
    
    id = Column(Integer, primary_key=True, index=True)
    training_name = Column(String(255), nullable=False)
    training_type = Column(String(100))
    target_audience = Column(JSON)
    completion_deadline = Column(DateTime(timezone=True), default=datetime.utcnow)
    status = Column(String(50), default="scheduled")
    completion_rate = Column(Float)
    average_score = Column(Float)
    training_material_url = Column(String(500))
    created_by = Column(String(255))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

class DataClassificationLog(Base):
    __tablename__ = "data_classification_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    data_identifier = Column(String(255), nullable=False)
    data_type = Column(String(100))
    classification_level = Column(String(50))
    classification_reason = Column(Text)
    automated_classification = Column(Boolean, default=True)
    confidence_score = Column(Float)
    data_location = Column(JSON)
    data_owner = Column(String(255))
    classification_date = Column(DateTime(timezone=True), default=datetime.utcnow)
    review_date = Column(DateTime(timezone=True))
    created_by = Column(String(255))