from sqlalchemy import Column, String, Text, JSON, DateTime, Float, Boolean, Integer
from database.base import Base

class BiasTest(Base):
    __tablename__ = "bias_tests"
    
    id = Column(Integer, primary_key=True, index=True)
    model_id = Column(String(255), nullable=False)
    test_date = Column(DateTime(timezone=True))
    protected_attributes = Column(JSON)
    fairness_threshold = Column(Float)
    overall_fairness_score = Column(Float)
    attribute_scores = Column(JSON)
    bias_detected = Column(Boolean)
    recommendations = Column(JSON)
    test_data_summary = Column(JSON)
    created_by = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True))

class ModelAudit(Base):
    __tablename__ = "model_audits"
    
    id = Column(Integer, primary_key=True, index=True)
    model_id = Column(String(255), nullable=False)
    audit_date = Column(DateTime(timezone=True))
    audit_scope = Column(JSON)
    regulatory_frameworks = Column(JSON)
    component_scores = Column(JSON)
    overall_compliance_score = Column(Float)
    compliance_status = Column(String(50))
    recommendations = Column(JSON)
    auditor = Column(String(255))
    created_by = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True))

class EthicsCompliance(Base):
    __tablename__ = "ethics_compliance"
    
    id = Column(Integer, primary_key=True, index=True)
    model_id = Column(String(255), nullable=False)
    assessment_date = Column(DateTime(timezone=True))
    fairness_score = Column(Float)
    transparency_score = Column(Float)
    accountability_score = Column(Float)
    privacy_score = Column(Float)
    overall_score = Column(Float)
    compliance_status = Column(String(50))
    last_audit_date = Column(DateTime(timezone=True))
    next_audit_date = Column(DateTime(timezone=True))
    created_by = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True))
    updated_at = Column(DateTime(timezone=True))