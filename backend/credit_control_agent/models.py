# models.py - Complete Credit Control Models
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Boolean, Text, JSON, Enum, Date, Numeric, Table
from sqlalchemy.orm import relationship
from datetime import datetime
from database.base import Base
import enum

# --- centralized Enums ---
class RiskTier(str, enum.Enum):
    GREEN = "Tier 1 (Green)"
    YELLOW = "Tier 2 (Yellow)"
    ORANGE = "Tier 3 (Orange)"
    RED = "Tier 4 (Red)"
    BLACK = "Tier 5 (Black)"

class PaymentPattern(str, enum.Enum):
    EXCELLENT = "Excellent"
    GOOD = "Good"
    FAIR = "Fair"
    POOR = "Poor"

class ActionStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXECUTED = "executed"
    SKIPPED = "skipped"
    WAITING_FOR_INPUT = "waiting_for_input"

class CreditApprovalStatus(str, enum.Enum):
    APPROVED = "approved"
    DENIED = "denied"
    PENDING_REVIEW = "pending_review"
    CONDITIONAL = "conditional"

class EscalationLevel(int, enum.Enum):
    LEVEL_1 = 1  # Credit Analyst
    LEVEL_2 = 2  # Credit Manager
    LEVEL_3 = 3  # CFO/Finance Director

class PaymentTerm(str, enum.Enum):
    NET_7 = "Net 7"
    NET_14 = "Net 14"
    NET_30 = "Net 30"
    NET_60 = "Net 60"
    NET_90 = "Net 90"
    DUE_ON_RECEIPT = "Due on Receipt"

class CommunicationChannel(str, enum.Enum):
    EMAIL = "email"
    PHONE = "phone"
    SMS = "sms"
    VISIT = "visit"
    LETTER = "letter"

# --- Associations ---
policy_customer_association = Table(
    'policy_customer_association',
    Base.metadata,
    Column('policy_id', Integer, ForeignKey('credit_policies.id')),
    Column('customer_id', Integer, ForeignKey('customers.id')),
    extend_existing=True
)

# --- Models ---

class CreditProfile(Base):
    __tablename__ = "credit_profiles"
    
    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), unique=True, nullable=False)
    
    # Credit Scoring
    credit_limit = Column(Numeric(15, 2), default=0.0)
    current_limit = Column(Numeric(15, 2), default=0.0)
    utilized_limit = Column(Numeric(15, 2), default=0.0)
    utilization_percentage = Column(Float, default=0.0)
    
    risk_score = Column(Float, default=50.0) # 0-100
    risk_tier = Column(String(50), default=RiskTier.GREEN)
    
    # Behavioral Metrics
    payment_terms_days = Column(Integer, default=30)
    avg_delay_days = Column(Float, default=0.0)
    on_time_payment_pct = Column(Float, default=100.0)
    payment_pattern = Column(String(20), default=PaymentPattern.FAIR)
    previous_payment_pattern = Column(String(20), nullable=True)
    
    # Policy & Terms
    credit_policy_id = Column(Integer, ForeignKey("credit_policies.id"), nullable=True)
    approved_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    approval_date = Column(DateTime, nullable=True)
    approval_status = Column(String(30), default=CreditApprovalStatus.PENDING_REVIEW)
    
    # Review Dates
    last_review_date = Column(DateTime, default=datetime.utcnow)
    next_review_date = Column(DateTime)
    review_frequency_days = Column(Integer, default=90)
    
    # External Data
    external_rating_agency = Column(String(100), nullable=True)
    external_rating_value = Column(String(50), nullable=True)
    industry_risk_score = Column(Float, default=50.0)
    
    # Communication & Policy
    communication_policy = Column(String(50), default="standard")
    escalation_level = Column(Integer, default=1)
    
    # Financial Metrics
    avg_monthly_invoice_value = Column(Numeric(15, 2), default=0.0)
    max_invoice_value = Column(Numeric(15, 2), default=0.0)
    dso_current = Column(Float, default=0.0)
    dso_industry_average = Column(Float, default=45.0)
    
    # Additional Business Metrics
    customer_tenure_months = Column(Integer, default=0)
    total_purchase_value = Column(Numeric(15, 2), default=0.0)
    purchase_frequency = Column(Float, default=0.0)
    customer_concentration_risk = Column(Float, default=0.0)
    
    # Economic Indicators
    economic_outlook_score = Column(Float, default=50.0)
    industry_growth_rate = Column(Float, default=0.0)
    
    # KPI Tracking
    dso_30_days = Column(Float, default=0.0)
    dso_60_days = Column(Float, default=0.0)
    dso_90_days = Column(Float, default=0.0)
    cei_score = Column(Float, default=0.0)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    customer = relationship("Customer", backref="credit_profile")
    actions = relationship("CreditActionQueue", back_populates="profile")
    communications = relationship("CommunicationLog", back_populates="profile")
    limit_history = relationship("CreditLimitHistory", back_populates="profile")
    payment_patterns = relationship("PaymentPatternAnalysis", back_populates="profile")
    scoring_factors = relationship("CreditScoringFactor", back_populates="profile")

class CreditPolicy(Base):
    __tablename__ = "credit_policies"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    version = Column(String(20), default="1.0")
    status = Column(String(20), default="draft")
    
    industry_multipliers = Column(JSON, default=dict)
    risk_tier_limits = Column(JSON, default=dict)
    payment_term_rules = Column(JSON, default=dict)
    approval_matrix = Column(JSON, default=dict)
    
    base_formula = Column(Text, nullable=False)
    adjustment_factors = Column(JSON, default=dict)
    risk_thresholds = Column(JSON, default=dict)
    escalation_rules = Column(JSON, default=dict)
    economic_indicators = Column(JSON, default=dict)
    industry_benchmarks = Column(JSON, default=dict)
    customer_segments = Column(JSON, default=dict)
    
    default_payment_terms = Column(String(20), default="Net 30")
    grace_period_days = Column(Integer, default=7)
    late_payment_penalty = Column(Float, default=0.0)
    
    created_by = Column(Integer, ForeignKey("users.id"))
    approved_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    effective_from = Column(DateTime, nullable=True)
    expires_at = Column(DateTime, nullable=True)
    
    policy_sections = Column(JSON, default=dict)
    
    profiles = relationship("CreditProfile", backref="policy")
    customers = relationship("Customer", secondary=policy_customer_association, backref="credit_policies")
    policy_updates = relationship("PolicyUpdate", back_populates="policy")

class CreditLimitHistory(Base):
    __tablename__ = "credit_limit_history"
    
    id = Column(Integer, primary_key=True, index=True)
    profile_id = Column(Integer, ForeignKey("credit_profiles.id"))
    
    old_limit = Column(Numeric(15, 2), default=0.0)
    new_limit = Column(Numeric(15, 2))
    change_reason = Column(Text)
    calculation_details = Column(JSON)
    
    recommended_by_ai = Column(Boolean, default=True)
    ai_confidence = Column(Float, default=0.0)
    ai_reasoning = Column(Text)
    
    approved_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    approval_status = Column(String(20))
    approval_notes = Column(Text)
    
    effective_from = Column(DateTime, default=datetime.utcnow)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    profile = relationship("CreditProfile", back_populates="limit_history")

class PaymentPatternAnalysis(Base):
    __tablename__ = "payment_pattern_analysis"
    
    id = Column(Integer, primary_key=True, index=True)
    profile_id = Column(Integer, ForeignKey("credit_profiles.id"))
    
    analysis_period = Column(String(50))
    total_invoices = Column(Integer, default=0)
    paid_invoices = Column(Integer, default=0)
    overdue_invoices = Column(Integer, default=0)
    
    avg_payment_delay = Column(Float, default=0.0)
    on_time_percentage = Column(Float, default=0.0)
    consistency_score = Column(Float, default=0.0)
    
    pattern_type = Column(String(50))
    seasonality_detected = Column(Boolean, default=False)
    anomaly_flags = Column(JSON, default=list)
    
    payment_pattern_category = Column(String(20))
    risk_assessment = Column(Text)
    suggested_actions = Column(JSON, default=list)
    
    analyzed_at = Column(DateTime, default=datetime.utcnow)
    next_analysis_due = Column(DateTime)
    
    profile = relationship("CreditProfile", back_populates="payment_patterns")

class CreditActionQueue(Base):
    __tablename__ = "credit_action_queue"
    
    id = Column(Integer, primary_key=True, index=True)
    profile_id = Column(Integer, ForeignKey("credit_profiles.id"))
    
    action_type = Column(String(50))
    priority = Column(String(20), default="medium")
    
    ai_reasoning = Column(Text)
    expected_impact = Column(Text)
    generated_content = Column(Text)
    context_data = Column(JSON)
    
    status = Column(String(20), default=ActionStatus.PENDING)
    approved_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    approval_date = Column(DateTime, nullable=True)
    rejection_reason = Column(Text, nullable=True)
    
    executed_at = Column(DateTime, nullable=True)
    execution_result = Column(JSON, nullable=True)
    
    profile = relationship("CreditProfile", back_populates="actions")

class ReceivablesHealthReport(Base):
    __tablename__ = "receivables_health_reports"
    
    id = Column(Integer, primary_key=True, index=True)
    report_date = Column(DateTime, default=datetime.utcnow)
    period = Column(String(50))
    
    total_receivables = Column(Numeric(15, 2), default=0.0)
    overdue_amount = Column(Numeric(15, 2), default=0.0)
    dso_current = Column(Float, default=0.0)
    dso_target = Column(Float, default=0.0)
    cei_score = Column(Float, default=0.0)
    
    aging_0_30 = Column(Numeric(15, 2), default=0.0)
    aging_31_60 = Column(Numeric(15, 2), default=0.0)
    aging_61_90 = Column(Numeric(15, 2), default=0.0)
    aging_91_plus = Column(Numeric(15, 2), default=0.0)
    
    risk_distribution = Column(JSON, default=dict)
    key_insights = Column(JSON, default=list)
    priority_actions = Column(JSON, default=list)
    trend_analysis = Column(JSON, default=dict)
    recommendations = Column(JSON, default=list)
    predicted_impact = Column(JSON, default=dict)
    
    generated_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

class FinancingProposal(Base):
    __tablename__ = "financing_proposals"
    
    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"))
    
    proposal_type = Column(String(50))
    invoice_ids = Column(JSON)
    total_invoice_amount = Column(Numeric(15, 2))
    
    discount_rate = Column(Float)
    processing_fee = Column(Float)
    advance_percentage = Column(Float)
    net_disbursal = Column(Numeric(15, 2))
    
    factoring_cost = Column(Numeric(15, 2))
    interest_cost = Column(Numeric(15, 2))
    total_cost = Column(Numeric(15, 2))
    
    risk_assessment = Column(JSON)
    customer_impact = Column(Text)
    cash_flow_improvement = Column(Float)
    
    provider_name = Column(String(100))
    provider_rating = Column(String(20))
    provider_terms = Column(Text)
    
    status = Column(String(50), default="draft")
    approval_status = Column(String(50), default="pending")
    approved_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class CommunicationLog(Base):
    __tablename__ = "credit_communication_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    profile_id = Column(Integer, ForeignKey("credit_profiles.id"))
    
    channel = Column(String(50))
    direction = Column(String(20))
    template_used = Column(String(100))
    subject = Column(String(255))
    content = Column(Text)
    content_summary = Column(Text)
    
    response_received = Column(Boolean, default=False)
    response_time_hours = Column(Float, nullable=True)
    response_summary = Column(Text, nullable=True)
    
    sentiment_score = Column(Float, nullable=True)
    effectiveness_score = Column(Float, nullable=True)
    payment_result = Column(JSON, nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow)
    
    profile = relationship("CreditProfile", back_populates="communications")

class CreditScoringFactor(Base):
    __tablename__ = "credit_scoring_factors"
    
    id = Column(Integer, primary_key=True, index=True)
    profile_id = Column(Integer, ForeignKey("credit_profiles.id"))
    
    factor_name = Column(String(100))
    factor_category = Column(String(50))
    factor_value = Column(Float)
    factor_weight = Column(Float, default=1.0)
    normalized_score = Column(Float, default=0.0)
    explanation = Column(Text)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    profile = relationship("CreditProfile", back_populates="scoring_factors")

class PolicyUpdate(Base):
    __tablename__ = "policy_updates"
    
    id = Column(Integer, primary_key=True, index=True)
    policy_id = Column(Integer, ForeignKey("credit_policies.id"))
    
    update_type = Column(String(20))
    changes_made = Column(JSON)
    reason = Column(Text)
    impact_assessment = Column(JSON)
    
    created_by = Column(Integer, ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.utcnow)
    
    policy = relationship("CreditPolicy", back_populates="policy_updates")

class ExternalCreditRating(Base):
    __tablename__ = "external_credit_ratings"
    
    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"))
    
    agency_name = Column(String(100))
    rating_value = Column(String(20))
    rating_date = Column(Date)
    outlook = Column(String(20))
    credit_limit_suggested = Column(Numeric(15, 2), nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class AccountingPolicy(Base):
    __tablename__ = "accounting_policies"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    document_type = Column(String(50))
    
    credit_limit_formula = Column(Text)
    risk_assessment_criteria = Column(JSON)
    approval_matrix = Column(JSON)
    payment_terms_policy = Column(JSON)
    reserve_requirements = Column(JSON)
    
    collections_escalation_matrix = Column(JSON)
    communication_protocols = Column(JSON)
    legal_action_thresholds = Column(JSON)
    
    accounting_standards = Column(String(100))
    revenue_recognition_policy = Column(Text)
    bad_debt_provision_policy = Column(Text)
    
    document_version = Column(String(20))
    effective_date = Column(Date)
    approved_by = Column(String(100))
    status = Column(String(20), default="active")
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class CreditKPI(Base):
    __tablename__ = "credit_kpis"
    
    id = Column(Integer, primary_key=True, index=True)
    period = Column(String(50))
    period_date = Column(Date)
    
    total_receivables = Column(Numeric(15, 2))
    dso_current = Column(Float)
    dso_target = Column(Float)
    dso_variance = Column(Float)
    cei_score = Column(Float)
    overdue_percentage = Column(Float)
    collection_cost_ratio = Column(Float)
    
    avg_collection_period = Column(Float)
    collection_effectiveness = Column(Float)
    dispute_resolution_time = Column(Float)
    automation_rate = Column(Float)
    
    bad_debt_percentage = Column(Float)
    concentration_risk_score = Column(Float)
    high_risk_exposure = Column(Float)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    class Config:
        from_attributes = True