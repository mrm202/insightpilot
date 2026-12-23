from sqlalchemy import Column, Float, String, Text, JSON, DateTime, Boolean, ForeignKey, Integer
from sqlalchemy.orm import relationship
from database.base import Base

class DataConsent(Base):
    __tablename__ = "data_consents"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String(255), nullable=False)
    consent_type = Column(String(100), nullable=False)
    consent_given = Column(Boolean, default=False)
    consent_date = Column(DateTime(timezone=True))
    expiration_date = Column(DateTime(timezone=True))
    purpose = Column(Text)
    data_categories = Column(JSON)
    version = Column(String(50))
    created_by = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True))
    updated_at = Column(DateTime(timezone=True))
    
    retention_rules = relationship("DataRetention", back_populates="consent")

class DataRetention(Base):
    __tablename__ = "data_retention"
    
    id = Column(Integer, primary_key=True, index=True)
    consent_id = Column(Integer, ForeignKey("data_consents.id"))
    data_type = Column(String(100), nullable=False)
    retention_period_days = Column(Integer)
    anonymization_required = Column(Boolean, default=False)
    deletion_date = Column(DateTime(timezone=True))
    status = Column(String(50), default="active")
    created_by = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True))
    updated_at = Column(DateTime(timezone=True))
    
    consent = relationship("DataConsent", back_populates="retention_rules")

class PDPLComplianceLog(Base):
    __tablename__ = "pdpl_compliance_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    action_type = Column(String(100), nullable=False)
    user_id = Column(String(255), nullable=False)
    data_subject = Column(String(255))
    request_details = Column(JSON)
    response_details = Column(JSON)
    status = Column(String(50), default="pending")
    completion_date = Column(DateTime(timezone=True))
    compliance_score = Column(Float)
    created_by = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True))
    updated_at = Column(DateTime(timezone=True))

class DataMaskingLog(Base):
    __tablename__ = "data_masking_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    original_data_ref = Column(String(255))
    masked_data_ref = Column(String(255))
    masking_type = Column(String(50))
    masking_algorithm = Column(String(100))
    compliance_level = Column(String(50))
    created_by = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True))