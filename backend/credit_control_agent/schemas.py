# credit_control_agent/schemas.py
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from typing import List, Optional, Dict, Any, Union, Self
from datetime import datetime, date
from .models import (
    RiskTier, PaymentPattern, PaymentTerm, CommunicationChannel, 
    ActionStatus, CreditApprovalStatus, EscalationLevel
)

# --- Credit Limit Calculation Schemas ---
class CreditLimitCalculationRequest(BaseModel):
    customer_id: str
    financial_data: Optional[Dict[str, Any]] = None
    payment_history: Optional[Dict[str, Any]] = None
    requested_amount: Optional[float] = None

class CreditLimitFactor(BaseModel):
    factor_name: str
    factor_value: float
    factor_weight: float = Field(default=1.0)
    explanation: str
    normalized_score: float = Field(default=0.0, ge=0.0, le=1.0)
    adjustment_type: str = Field(default="positive")

class CreditLimitCalculationResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    base_limit: float
    adjusted_limit: float
    final_recommended_limit: float
    confidence_score: float = Field(ge=0.0, le=1.0)
    risk_tier: str
    
    # Detailed Breakdown
    calculation_factors: List[CreditLimitFactor] = Field(default_factory=list)
    
    # Workflow fields
    approval_required: bool = Field(default=False)
    approval_level: Optional[int] = Field(None, ge=1, le=3)
    conditions: List[str] = Field(default_factory=list)
    review_frequency_days: int = Field(default=90)
    calculation_notes: Optional[str] = None
    policy_compliance_status: str = Field(default="compliant")
    
    # Metadata
    currency: str = "USD"
    calculation_date: datetime = Field(default_factory=datetime.utcnow)

class CreditLimitResponse(BaseModel):
    customer_id: str
    customer_name: str
    current_limit: Optional[float]
    recommended_limit: float
    limit_change_percentage: Optional[float]
    calculation_result: CreditLimitCalculationResult
    requires_approval: bool
    approval_matrix: Optional[Dict[str, Any]] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)

class AccountingPolicyInput(BaseModel):
    credit_limit_formula: str
    risk_tier_multipliers: Dict[str, float]
    approval_matrix: Dict[str, Any]
    minimum_documentation: List[str]
    reserve_requirements: Dict[str, float]
    global_max_limit: Optional[float] = 1000000.0

class PolicyBasedCreditLimitRequest(BaseModel):
    customer_id: str
    accounting_policy: AccountingPolicyInput
    financial_data: Dict[str, Any]
    payment_history: Dict[str, Any]
    external_ratings: Optional[Dict[str, Any]] = None
    business_context: Optional[Dict[str, Any]] = None

class PolicyBasedCreditLimitResponse(BaseModel):
    customer_id: str
    customer_name: str
    accounting_policy_applied: Dict[str, Any]
    calculation_methodology: str
    base_limit_calculation: Dict[str, Any]
    adjustment_factors: List[Dict[str, Any]]
    final_recommended_limit: float
    policy_compliance_check: Dict[str, bool]
    required_approvals: List[Dict[str, Any]]
    implementation_steps: List[str]
    created_at: datetime = Field(default_factory=datetime.utcnow)

# --- Credit Policy Development Schemas ---
class IndustryMultiplier(BaseModel):
    industry: str
    multiplier: float = Field(ge=0.5, le=2.0)
    rationale: Optional[str] = None
    examples: Optional[List[str]] = None

class RiskTierLimitRule(BaseModel):
    tier: RiskTier
    max_limit_multiplier: float = Field(ge=0.1, le=5.0)
    min_limit_multiplier: float = Field(ge=0.1, le=5.0)
    approval_level: int = Field(default=1, ge=1, le=3)
    payment_terms: PaymentTerm
    review_frequency_days: int = Field(default=90)
    conditions: List[str] = Field(default_factory=list)
    documentation_requirements: List[str] = Field(default_factory=list)

class AdjustmentFactor(BaseModel):
    factor_name: str
    factor_type: str  # positive, negative, neutral
    adjustment_range: Dict[str, float]  # {min: 0.5, max: 1.5}
    calculation_formula: Optional[str] = None
    applicable_criteria: List[str] = Field(default_factory=list)

class CompanyRequirements(BaseModel):
    industry: str
    company_size: str  # small/medium/large
    annual_revenue: float
    avg_dso: float
    risk_appetite: str  # conservative/moderate/aggressive
    target_dso: float
    bad_debt_target: float
    cei_target: float
    growth_target: float

class HistoricalDataForPolicy(BaseModel):
    customer_segments: Dict[str, Any]
    payment_patterns: Dict[str, Any]
    dso_history: List[float]
    bad_debt_history: List[float]
    collection_efficiency: Dict[str, Any]
    industry_benchmarks: Dict[str, Any]

class PolicyDevelopmentRequest(BaseModel):
    company_requirements: CompanyRequirements
    historical_data: HistoricalDataForPolicy
    current_policy_status: Optional[Dict[str, Any]] = None
    specific_requirements: Optional[List[str]] = None

class CreditPolicyResponse(BaseModel):
    id: Optional[int] = None
    name: str
    description: Optional[str]
    version: str
    status: str
    industry_multipliers: Optional[List[dict]] # Simplified for flexibility
    risk_tier_limits: Optional[List[dict]]
    base_formula: str
    adjustment_factors: Optional[List[dict]]
    default_payment_terms: Optional[str]
    grace_period_days: Optional[int]
    late_payment_penalty: Optional[float]
    policy_sections: Dict[str, Any] = Field(default_factory=dict)
    
    class Config:
        from_attributes = True

# --- Payment Pattern Analysis Schemas ---
class PaymentMetrics(BaseModel):
    period_days: int
    total_invoices: int
    total_amount: float
    paid_invoices: int
    paid_amount: float
    overdue_invoices: int
    overdue_amount: float
    avg_payment_delay: float
    median_payment_delay: float
    on_time_percentage: float
    consistency_score: float
    seasonality_index: Optional[float] = None
    volatility_score: Optional[float] = None
    trend_direction: Optional[str] = None

class PaymentPatternAnalysisRequest(BaseModel):
    customer_id: str
    analysis_period: str = "last_90_days"
    include_trend_analysis: bool = True
    include_seasonality: bool = False
    include_forecast: bool = False
    forecast_periods: int = Field(default=3, ge=1, le=12)
    risk_based_mapping: bool = Field(default=True)

class PatternAnalysisResult(BaseModel):
    customer_id: str
    customer_name: str
    analysis_period: str
    payment_pattern: str
    pattern_type: str
    metrics: PaymentMetrics
    trend_analysis: Dict[str, Any]
    seasonality_analysis: Optional[Dict[str, Any]] = None
    forecast: Optional[Dict[str, Any]] = None
    risk_assessment: Dict[str, Any]
    credit_terms_recommendation: Dict[str, Any]
    approval_recommendation: str
    recommendations: List[str]
    category_justification: str
    analyzed_at: datetime

# --- Customer Categorization Schemas ---
class CustomerPaymentData(BaseModel):
    customer_id: str
    customer_name: str
    industry: str
    tenure_months: int
    total_purchase_value: float
    payment_metrics: PaymentMetrics
    relationship_value: str = Field(default="medium")
    strategic_importance: str = Field(default="medium")

class CustomerCategorizationRequest(BaseModel):
    customers: List[CustomerPaymentData]
    categorization_criteria: Optional[Dict[str, Any]] = None
    industry_norms: Optional[Dict[str, Any]] = None

class CategorizedCustomer(BaseModel):
    customer_id: str
    customer_name: str
    category: PaymentPattern
    previous_category: Optional[PaymentPattern] = None
    justification: str
    risk_score: float
    recommended_credit_terms: Dict[str, Any]
    review_frequency: str
    specific_actions: List[str]
    monitoring_recommendations: List[str]

class CustomerCategorizationResponse(BaseModel):
    period: str
    total_customers: int
    category_distribution: Dict[str, int]
    categorized_customers: List[CategorizedCustomer]
    recommendations_by_category: Dict[str, List[str]]
    generated_at: datetime = Field(default_factory=datetime.utcnow)

# --- Receivables Health Report Schemas ---
class AgingBucket(BaseModel):
    bucket_0_30: float
    bucket_31_60: float
    bucket_61_90: float
    bucket_91_plus: float
    
    @property
    def total(self) -> float:
        return self.bucket_0_30 + self.bucket_31_60 + self.bucket_61_90 + self.bucket_91_plus

class RiskDistribution(BaseModel):
    tier_1_green: int = Field(default=0)
    tier_2_yellow: int = Field(default=0)
    tier_3_orange: int = Field(default=0)
    tier_4_red: int = Field(default=0)
    tier_5_black: int = Field(default=0)

class InsightItem(BaseModel):
    insight_type: str
    title: str
    description: str
    impact: str
    priority: str
    action_items: List[str] = Field(default_factory=list)

class HealthReportRequest(BaseModel):
    report_type: str = "comprehensive"
    time_period: str = "last_30_days"
    include_comparison: bool = True
    include_forecast: bool = False
    include_detailed_analysis: bool = False
    customer_segment: Optional[str] = None
    format: str = "json"

class HealthReportResponse(BaseModel):
    report_id: str
    report_date: datetime
    period: str
    report_type: str
    executive_summary: Dict[str, Any]
    overall_health_score: float
    health_status: str
    top_priorities: List[str]
    total_receivables: float
    overdue_amount: float
    overdue_percentage: float
    dso_current: float
    cei_score: float
    aging_buckets: AgingBucket
    aging_concentration: Dict[str, float]
    top_aged_accounts: List[Dict[str, Any]]
    risk_distribution: RiskDistribution
    top_risks: List[Dict[str, Any]]
    concentration_risks: List[Dict[str, Any]]
    early_warning_indicators: List[Dict[str, Any]]
    key_insights: List[InsightItem]
    priority_actions: List[Dict[str, Any]]
    trend_analysis: Dict[str, Any]
    strategic_recommendations: List[str]
    operational_recommendations: List[str]
    tactical_actions: List[str]
    implementation_roadmap: Dict[str, Any]
    collection_performance: Dict[str, Any]
    credit_policy_effectiveness: Dict[str, Any]
    generated_at: datetime

# --- Factoring & Financing Analysis Schemas ---
class FactoringAnalysisRequest(BaseModel):
    invoice_ids: List[int]
    provider_name: Optional[str] = None
    provider_rate: float = Field(default=2.5, ge=0.1, le=10.0)
    advance_percentage: float = Field(default=80.0, ge=50.0, le=95.0)
    customer_relationship_context: Optional[Dict[str, Any]] = None

class CostBenefitAnalysis(BaseModel):
    total_invoice_value: float
    advance_amount: float
    factoring_fees: float
    processing_fees: float
    reserve_amount: float
    net_disbursal: float
    total_cost: float
    cost_as_percentage: float
    annualized_cost_rate: float
    effective_interest_rate: float
    roi_analysis: Dict[str, Any]
    break_even_days: float
    immediate_cash_flow: float
    cash_flow_timing_benefit: float
    working_capital_improvement: float

class FactoringRiskAssessment(BaseModel):
    customer_risk: str
    invoice_quality: str
    concentration_risk: str
    legal_risk: str
    provider_risk: str
    overall_risk_score: float
    risk_mitigation_factors: List[str]
    risk_warnings: List[str]

class FactoringRecommendation(BaseModel):
    recommendation: str
    confidence_score: float
    key_factors: List[str]
    alternative_options: List[Dict[str, Any]]
    negotiation_points: List[str]
    optimal_structure: Optional[Dict[str, Any]] = None

class FactoringAnalysisResponse(BaseModel):
    evaluation_id: str
    customer_id: Optional[int]
    customer_name: Optional[str]
    proposal_summary: Dict[str, Any]
    invoice_details: List[Dict[str, Any]]
    cost_benefit_analysis: CostBenefitAnalysis
    risk_assessment: FactoringRiskAssessment
    recommendation: FactoringRecommendation
    provider_comparison: Optional[List[Dict[str, Any]]] = None
    impact_analysis: Optional[Dict[str, Any]] = None
    strategic_considerations: Optional[Dict[str, Any]] = None
    generated_at: datetime

# --- Chat/NLP Integration Schemas ---
class CreditChatContext(BaseModel):
    customer_id: Optional[int] = None
    policy_id: Optional[int] = None
    action_type: Optional[str] = None
    previous_actions: Optional[List[Dict[str, Any]]] = None
    user_role: Optional[str] = None
    conversation_history: Optional[List[Dict[str, Any]]] = None

class CreditChatRequest(BaseModel):
    query: str
    context: Optional[CreditChatContext] = None
    action_type: Optional[str] = None
    customer_id: Optional[int] = None
    include_sources: bool = Field(default=False)
    chat_history: Optional[List[Any]] = None

class ChatAction(BaseModel):
    action_type: str
    action_name: str
    action_details: Dict[str, Any]
    requires_confirmation: bool = Field(default=False)

class CreditChatResponse(BaseModel):
    response: str
    actions_taken: List[ChatAction] = Field(default_factory=list)
    suggested_actions: List[ChatAction] = Field(default_factory=list)
    result_data: Optional[Dict[str, Any]] = None
    follow_up_questions: List[str] = Field(default_factory=list)
    confidence_score: float = Field(ge=0.0, le=1.0)
    sources: Optional[List[Dict[str, Any]]] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)

# --- Dashboard & KPI Schemas ---
class KPIMetric(BaseModel):
    metric_name: str
    current_value: float
    previous_value: Optional[float] = None
    target_value: Optional[float] = None
    variance: Optional[float] = None
    variance_percentage: Optional[float] = None
    trend: str
    unit: Optional[str] = None
    status: str

class CreditDashboard(BaseModel):
    overall_metrics: Dict[str, KPIMetric]
    dso_analysis: Dict[str, Any]
    aging_analysis: Dict[str, Any]
    risk_distribution: Dict[str, Any]
    top_customers_at_risk: List[Dict[str, Any]]
    recent_actions: List[Dict[str, Any]]
    upcoming_reviews: List[Dict[str, Any]]
    policy_compliance_status: Dict[str, Any]
    collection_performance: Dict[str, Any]
    generated_at: datetime