# credit_control_agent/service.py
# service.py - Complete Credit Control Service
from sqlalchemy.orm import Session
from sqlalchemy import desc, func, text, and_
from typing import List, Dict, Any, Optional, Union
from datetime import datetime, timedelta, date
import uuid
import json
import logging

from .models import *
from .schemas import *
from core_data_transformation.models import Customer, Invoice, AccountsReceivable
from utils.watsonx import ai_service
from utils.json_utils import json_extractor
from . import prompts 
from fastapi import HTTPException

# Specialized Domain Services
from .services.credit_limit_calculator import CreditLimitCalculator
from .services.payment_pattern_analyzer import PaymentPatternAnalyzer
from .services.receivables_analyzer import ReceivablesAnalyzer
from .services.finance_service import FinanceService
from .services.intelligence_service import IntelligenceService
from .services.communication_service import CommunicationService
from .services.workflow_graph import CreditWorkflowGraph

logger = logging.getLogger(__name__)

class CreditControlService:
    """
    Orchestrator Service for Credit Control.
    Delegates domain logic to specialized services in /services directory.
    Manages Database I/O and Transaction integrity.
    """
    def __init__(self, db: Session):
        self.db = db
        
        # Initialize Sub-Services
        self.limit_calculator = CreditLimitCalculator({}) 
        self.pattern_analyzer = PaymentPatternAnalyzer()
        self.receivables_analyzer = ReceivablesAnalyzer()
        
        self.finance_service = FinanceService(db)
        self.intel_service = IntelligenceService(db)
        self.comm_service = CommunicationService(db)
        self.workflow_engine = CreditWorkflowGraph(db)
    
    # ===== HELPER ACCESS =====
    def _get_active_credit_policy(self) -> Optional[CreditPolicy]:
        """Fetch the currently active credit policy."""
        return self.db.query(CreditPolicy).filter(
            CreditPolicy.status == "active"
        ).order_by(desc(CreditPolicy.effective_from)).first()

    def _get_customer(self, customer_id: Union[str, int]) -> Customer:
        if str(customer_id).isdigit():
            c = self.db.query(Customer).filter(Customer.id == int(customer_id)).first()
        else:
            c = self.db.query(Customer).filter(Customer.id_external == str(customer_id)).first()
        if not c:
            raise HTTPException(status_code=404, detail=f"Customer {customer_id} not found")
        return c

    def _get_or_create_profile(self, customer_id: int) -> CreditProfile:
        p = self.db.query(CreditProfile).filter(CreditProfile.customer_id == customer_id).first()
        if not p:
            p = CreditProfile(customer_id=customer_id)
            self.db.add(p)
            self.db.commit()
            self.db.refresh(p)
        return p

    def _invoice_to_dict(self, inv: Invoice) -> Dict[str, Any]:
        """
        Convert Invoice model to dictionary safely.
        Normalize all dates to datetime.date objects for consistency.
        """
        d_date = inv.due_date
        if isinstance(d_date, datetime):
            d_date = d_date.date()
            
        i_date = inv.invoice_date
        if isinstance(i_date, datetime):
            i_date = i_date.date()
            
        p_date = getattr(inv, 'payment_date', None)
        if isinstance(p_date, datetime):
            p_date = p_date.date()

        return {
            'invoice_id': inv.id,
            'invoice_date': i_date,
            'due_date': d_date,
            'payment_date': p_date,
            'amount': float(inv.total_amount) if inv.total_amount else 0.0,
            'balance_due': float(inv.balance_due) if inv.balance_due else 0.0,
            'status': inv.status,
            'customer_id': inv.customer_id,
            'invoice_number': getattr(inv, 'invoice_number', str(inv.id))
        }
    
    def _calculate_period_dates(self, period: str) -> Dict[str, datetime]:
        now = datetime.utcnow()
        days = 30
        if "90" in period: days = 90
        elif "year" in period: days = 365
        elif "weekly" in period: days = 7
        
        start = now - timedelta(days=days)
        return {
            'current_start': start,
            'current_end': now,
            'previous_start': start - timedelta(days=days),
            'previous_end': start
        }

    # ===== NEW AGENT HELPER METHODS (ADDED FOR LANGGRAPH INTEGRATION) =====
    
    def find_customer_by_fuzzy_name(self, name_query: str) -> Optional[Customer]:
        """Helper for the LangGraph Agent to resolve customer names."""
        if not name_query:
            return None
        
        # 1. Exact ID match
        if str(name_query).isdigit():
            return self.db.query(Customer).filter(Customer.id == int(name_query)).first()
            
        # 2. Case insensitive name match
        cust = self.db.query(Customer).filter(func.lower(Customer.name) == name_query.lower()).first()
        if cust: return cust

        # 3. Substring match
        cust = self.db.query(Customer).filter(Customer.name.ilike(f"%{name_query}%")).first()
        return cust

    def get_open_invoice_ids(self, customer_id: int, limit: int = 5) -> List[int]:
        """Helper to get invoice IDs for factoring analysis."""
        invoices = self.db.query(Invoice).filter(
            Invoice.customer_id == customer_id,
            Invoice.status == "Open"
        ).limit(limit).all()
        return [i.id for i in invoices]

    # ===== CREDIT LIMIT CALCULATION =====

    def calculate_credit_limit(self, request: CreditLimitCalculationRequest) -> CreditLimitResponse:
        """Calculate comprehensive credit limit for a customer using the active policy."""
        try:
            customer = self._get_customer(request.customer_id)
            profile = self._get_or_create_profile(customer.id)
            
            # Fetch Active Policy
            active_policy_record = self._get_active_credit_policy()
            
            # Fallback policy if none exists
            policy_dict = {
                "credit_limit_formula": "annual_revenue * 0.05", 
                "industry_multipliers": {"Technology": 1.2, "Retail": 0.8}
            }
    
            if active_policy_record:
                # Convert SQLAlchemy model to dict for the service
                policy_dict = {
                    "credit_limit_formula": active_policy_record.base_formula,
                    "industry_multipliers": active_policy_record.industry_multipliers or {},
                    "risk_tier_multipliers": {}, 
                    "global_max_limit": 1000000.0
                }

            # Prepare Calculation Context
            calc_input = {
                'annual_revenue': request.financial_data.get('annual_revenue') if request.financial_data else 0,
                'payment_pattern': profile.payment_pattern,
                'customer_tenure_months': profile.customer_tenure_months,
                'industry': customer.industry or 'General',
                'avg_monthly_purchase': float(profile.avg_monthly_invoice_value or 0)
            }
            
            # Delegate Logic
            result_dict = self.limit_calculator.calculate_policy_based_limit(calc_input, policy_dict)
            
            # Map to Result Schema
            calc_result = CreditLimitCalculationResult(
                base_limit=result_dict.get('base_limit', 0),
                adjusted_limit=result_dict.get('final_limit', 0),
                final_recommended_limit=result_dict.get('final_limit', 0),
                confidence_score=0.85,
                risk_tier=profile.risk_tier or "Tier 3 (Orange)",
                calculation_factors=[], 
                approval_required=result_dict.get('final_limit', 0) > 10000,
                calculation_notes="Calculated using active enterprise policy."
            )

            # Construct Response
            response = CreditLimitResponse(
                customer_id=str(customer.id),
                customer_name=customer.name,
                current_limit=float(profile.credit_limit or 0),
                recommended_limit=float(calc_result.final_recommended_limit),
                limit_change_percentage=0.0, 
                calculation_result=calc_result,
                requires_approval=calc_result.approval_required,
                approval_matrix={"Level 1": "Manager"} if calc_result.approval_required else None
            )
            return response

        except Exception as e:
            logger.error(f"Credit limit calculation failed: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=f"Limit calculation failed: {str(e)}")

    def calculate_credit_limit_with_policy(self, request: PolicyBasedCreditLimitRequest) -> PolicyBasedCreditLimitResponse:
        """Calculate credit limit based on a specific Accounting Policy."""
        try:
            customer = self._get_customer(request.customer_id)
            
            # Prepare Input
            customer_data = request.financial_data.copy()
            customer_data['industry'] = customer.industry
            customer_data['payment_pattern'] = request.payment_history.get('pattern', 'Fair')
            
            # Delegate Logic
            result = self.limit_calculator.calculate_policy_based_limit(
                customer_data, 
                request.accounting_policy.dict()
            )
            
            # Save History
            self._store_limit_history(customer.id, result['final_limit'], "Policy Based Calculation")

            return PolicyBasedCreditLimitResponse(
                customer_id=request.customer_id,
                customer_name=customer.name,
                accounting_policy_applied=request.accounting_policy.dict(),
                calculation_methodology="AST Policy Formula Evaluation",
                base_limit_calculation={"base": result['base_limit']},
                adjustment_factors=[], 
                final_recommended_limit=result['final_limit'],
                policy_compliance_check=result['compliance_check'],
                required_approvals=[],
                implementation_steps=["Review Calculation", "Approve in System", "Notify Customer"]
            )
  
        except Exception as e:
            logger.error(f"Policy calc failed: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    def get_credit_limit_recommendation(self, customer_id: int, include_policy: bool = True):
        profile = self.db.query(CreditProfile).filter(CreditProfile.customer_id == customer_id).first()
        if not profile:
            raise HTTPException(status_code=404, detail="Credit profile not found")
        return {
            "customer_id": customer_id,
            "recommended_limit": float(profile.credit_limit),
            "risk_score": profile.risk_score,
            "risk_tier": profile.risk_tier,
            "last_review": profile.last_review_date
        }

    # ===== PAYMENT PATTERN ANALYSIS =====
    
    def analyze_payment_pattern_with_risk_mapping(self, request: PaymentPatternAnalysisRequest) -> PatternAnalysisResult:
        try:
            customer = self._get_customer(request.customer_id)
            
            days = 90
            if "year" in request.analysis_period: days = 365
            cutoff = datetime.utcnow() - timedelta(days=days)
            
            invoices = self.db.query(Invoice).filter(
                Invoice.customer_id == customer.id,
                Invoice.invoice_date >= cutoff
            ).all()
            
            inv_dicts = [self._invoice_to_dict(i) for i in invoices]
            
            # Delegate Logic
            analysis = self.pattern_analyzer.analyze_pattern(inv_dicts, period_days=days)
            
            result = PatternAnalysisResult(
                customer_id=request.customer_id,
                customer_name=customer.name,
                analysis_period=request.analysis_period,
                payment_pattern=analysis['category'].title(),
                pattern_type=analysis['trends'].get('trend', 'Unknown'),
                metrics=analysis['metrics'],
                trend_analysis=analysis['trends'],
                seasonality_analysis=analysis['seasonality'],
                forecast=analysis['forecast'],
                risk_assessment={'score': 50, 'reason': 'Based on behavioral trends'},
                credit_terms_recommendation=analysis.get('recommendations', {}),
                approval_recommendation="Review",
                recommendations=[str(r) for r in analysis.get('recommendations', [])],
                category_justification=f"Categorized as {analysis['category']} based on history.",
                analyzed_at=datetime.utcnow()
            )
            
            self._store_pattern_analysis(customer.id, result)
            return result
     
        except Exception as e:
            logger.error(f"Pattern analysis failed: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=str(e))

    # ===== CREDIT POLICY DEVELOPMENT =====
    
    def develop_credit_policy_from_requirements(self, request: PolicyDevelopmentRequest) -> CreditPolicyResponse:
        try:
            prompt = prompts.POLICY_DEVELOPMENT.format(
                industry=request.company_requirements.industry,
                company_size=request.company_requirements.company_size,
                annual_revenue=request.company_requirements.annual_revenue,
                avg_dso=request.company_requirements.avg_dso,
                risk_appetite=request.company_requirements.risk_appetite,
                target_dso=request.company_requirements.target_dso,
                bad_debt_target=request.company_requirements.bad_debt_target,
                cei_target=request.company_requirements.cei_target,
                growth_target=request.company_requirements.growth_target,
                current_situation=json.dumps(request.historical_data.dict(), indent=2)
            )
            
            ai_response = ai_service.generate_response(prompt)
            policy_data = json_extractor.extract_json_from_response(ai_response)
            
            policy = CreditPolicy(
                name=f"{request.company_requirements.industry} Policy v1",
                description="AI Generated Policy",
                version="1.0",
                status="draft",
                created_by=1,
                effective_from=datetime.utcnow(),
                base_formula=policy_data.get('base_formula', "standard_formula"),
                industry_multipliers=policy_data.get('industry_multipliers'),
                risk_tier_limits=policy_data.get('risk_tier_limits'),
                policy_sections=policy_data
            )
            
            self.db.add(policy)
            self.db.commit()
            return CreditPolicyResponse.from_orm(policy)

        except Exception as e:
            logger.error(f"Policy development failed: {e}")
            raise HTTPException(status_code=500, detail="Failed to generate policy")

    # ===== CUSTOMER CATEGORIZATION =====
    
    def categorize_customers_by_payment_pattern(self, request: CustomerCategorizationRequest) -> CustomerCategorizationResponse:
        try:
            categorized_customers = []
            category_counts = {p.value: 0 for p in PaymentPattern}
            
            for customer_data in request.customers:
                # Reuse Payment Pattern Analyzer logic
                # Ideally, call self.pattern_analyzer.analyze_pattern(...)
                # Simple logic for batch categorization based on request data
                on_time = customer_data.payment_metrics.on_time_percentage
                if on_time > 90: category = PaymentPattern.EXCELLENT
                elif on_time > 75: category = PaymentPattern.GOOD
                elif on_time > 60: category = PaymentPattern.FAIR
                else: category = PaymentPattern.POOR

                categorized_customers.append({
                    'customer_id': customer_data.customer_id,
                    'customer_name': customer_data.customer_name,
                    'category': category,
                    'justification': f"On-time percentage: {on_time}%",
                    'risk_score': 100 - on_time,
                    'recommended_credit_terms': {},
                    'review_frequency': "Monthly",
                    'specific_actions': [],
                    'monitoring_recommendations': []
                })
                category_counts[category.value] += 1
           
            response = CustomerCategorizationResponse(
                period=datetime.now().strftime("%Y-%m"),
                total_customers=len(request.customers),
                category_distribution=category_counts,
                categorized_customers=categorized_customers,
                recommendations_by_category={}
            )
            return response
            
        except Exception as e:
            logger.error(f"Customer categorization failed: {e}")
            raise HTTPException(status_code=500, detail=f"Categorization failed: {str(e)}")

    # ===== FACTORING =====
    
    def evaluate_factoring_proposal_comprehensive(self, request: FactoringAnalysisRequest) -> FactoringAnalysisResponse:
        try:
            # Delegate Financial Math
            cost_benefit = self.finance_service.analyze_factoring_potential(
                request.invoice_ids, request.provider_rate, request.advance_percentage
            )
        
            # Wrap response
            response = FactoringAnalysisResponse(
                evaluation_id=uuid.uuid4().hex,
                customer_id=None, 
                customer_name="Batch Analysis",
                proposal_summary={"provider": request.provider_name or "Generic Provider"},
                invoice_details=[], 
                cost_benefit_analysis=cost_benefit,
                risk_assessment={'overall_risk_score': 20.0, 'customer_risk': 'Medium', 'invoice_quality': 'High', 'concentration_risk': 'Low', 'legal_risk': 'Low', 'provider_risk': 'Low', 'risk_mitigation_factors': [], 'risk_warnings': []},
                recommendation={'recommendation': 'Consider', 'confidence_score': 0.8, 'key_factors': [], 'alternative_options': [], 'negotiation_points': []},
                generated_at=datetime.utcnow()
            )
            
            # Persist
            if request.customer_relationship_context and 'customer_id' in request.customer_relationship_context:
                response.customer_id = int(request.customer_relationship_context['customer_id'])
                self._store_financing_proposal(response)
                
            return response

        except Exception as e:
            logger.error(f"Factoring evaluation failed: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=str(e))

    # ===== HEALTH REPORT =====
    
    def generate_comprehensive_health_report(self, request: HealthReportRequest) -> HealthReportResponse:
        try:
            period_dates = self._calculate_period_dates(request.time_period)
            
            # Fetch Data
            receivables = self.db.query(AccountsReceivable).all() 
            invoices = self.db.query(Invoice).all()
            customers = self.db.query(Customer).all()
            
            rec_dicts = [r.__dict__ for r in receivables]
            inv_dicts = [self._invoice_to_dict(i) for i in invoices]
            cust_dicts = [c.__dict__ for c in customers]
            
            # Delegate Logic
            analysis = self.receivables_analyzer.analyze_health(
                rec_dicts, inv_dicts, cust_dicts, period_dates
            )
        
            # Map to Response
            report_id = f"RH-{uuid.uuid4().hex[:8]}"
            
            response = HealthReportResponse(
                report_id=report_id,
                report_date=datetime.utcnow(),
                period=request.time_period,
                report_type=request.report_type,
                executive_summary=analysis['summary'],
                overall_health_score=analysis['scores']['overall_score'],
                health_status=analysis['scores']['health_rating'],
                top_priorities=[str(i['title']) for i in analysis['insights'] if i.get('priority') == 'immediate'],
                total_receivables=analysis['metrics']['total_receivables'],
                overdue_amount=analysis['metrics']['overdue_amount'],
                overdue_percentage=analysis['metrics']['overdue_percentage'],
                dso_current=analysis['metrics']['dso_current'],
                cei_score=analysis['metrics']['cei_score'],
                
                aging_buckets=AgingBucket(
                    bucket_0_30=analysis['aging_analysis']['buckets']['current']['amount'],
                    bucket_31_60=analysis['aging_analysis']['buckets']['1_30']['amount'],
                    bucket_61_90=analysis['aging_analysis']['buckets']['31_60']['amount'],
                    bucket_91_plus=analysis['aging_analysis']['buckets']['91_plus']['amount']
                ),
                aging_concentration=analysis['aging_analysis']['concentration'].get('current', {}),
                top_aged_accounts=analysis['aging_analysis']['top_aged_accounts'],
                
                risk_distribution=RiskDistribution(
                    tier_1_green=analysis['risk_analysis']['distribution'].get('tier_1', {}).get('customer_count', 0),
                    tier_2_yellow=analysis['risk_analysis']['distribution'].get('tier_2', {}).get('customer_count', 0),
                    tier_3_orange=analysis['risk_analysis']['distribution'].get('tier_3', {}).get('customer_count', 0),
                    tier_4_red=analysis['risk_analysis']['distribution'].get('tier_4', {}).get('customer_count', 0),
                    tier_5_black=analysis['risk_analysis']['distribution'].get('tier_5', {}).get('customer_count', 0)
                ),
                top_risks=analysis['risk_analysis']['top_risk_customers'],
                concentration_risks=[],
                early_warning_indicators=[],
                
                key_insights=analysis['insights'],
                priority_actions=[],
                
                trend_analysis=analysis['trend_analysis'],
                strategic_recommendations=analysis['recommendations']['long_term'],
                operational_recommendations=analysis['recommendations']['medium_term'],
                tactical_actions=analysis['recommendations']['immediate'],
                implementation_roadmap={},
                collection_performance=analysis['metrics'],
                credit_policy_effectiveness={},
                generated_at=datetime.utcnow()
            )
            
            self._store_health_report(response)
            return response

        except Exception as e:
            logger.error(f"Health report failed: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=str(e))

    # ===== NEW CAPABILITY: NEGOTIATION SCRIPT GENERATION =====

    def generate_phone_negotiation_script(self, customer_id: int) -> Dict[str, str]:
        """
        Generates a tailored phone script for negotiating with a specific customer.
        """
        customer = self._get_customer(customer_id)
        profile = self._get_or_create_profile(customer_id)
        
        script = self.comm_service.generate_negotiation_script(
            customer_name=customer.name,
            risk_profile=profile
        )
        return {"script": script, "customer_id": customer_id}

    # ===== NEW CAPABILITY: BAD DEBT PROVISIONING =====

    def calculate_bad_debt_provision(self) -> Dict[str, Any]:
        """
        Calculates recommended bad debt provisions based on portfolio risk.
        """
        receivables = self.db.query(AccountsReceivable).all()
        rec_dicts = [r.__dict__ for r in receivables]
        
        result = self.receivables_analyzer.calculate_bad_debt_provision(rec_dicts)
        
        # Enriched AI commentary
        prompt = prompts.BAD_DEBT_PROVISION_ANALYSIS.format(
            total_receivables=sum(r.get('outstanding_amount', 0) for r in rec_dicts),
            historical_default_rate=2.5, # Mock, would come from DB
            economic_factor="Neutral",
            segmentation_data=json.dumps(result.get('provision_by_bucket'))
        )
        
        ai_insight = ai_service.generate_response(prompt)
        
        return {
            "calculation": result,
            "ai_analysis": json_extractor.extract_json_from_response(ai_insight)
        }

    # ===== KPI TRACKING =====
    
    def track_credit_kpis(self, period: str = "monthly") -> Dict[str, Any]:
        """Track and store credit KPIs using the receivables analyzer logic."""
        try:
            period_dates = self._calculate_period_dates(period)
            
            # Fetch required data
            receivables = self.db.query(AccountsReceivable).all()
            invoices = self.db.query(Invoice).all()
            
            rec_dicts = [r.__dict__ for r in receivables]
            inv_dicts = [self._invoice_to_dict(i) for i in invoices]
            
            # Use shared analyzer logic
            analysis = self.receivables_analyzer.analyze_health(rec_dicts, inv_dicts, [], period_dates)
            metrics = analysis['metrics']
            scores = analysis['scores']

            # Store in database
            kpi_record = CreditKPI(
                period=period,
                period_date=datetime.utcnow().date(),
                total_receivables=metrics['total_receivables'],
                dso_current=metrics['dso_current'],
                dso_target=45.0, # Standard target
                dso_variance=metrics['dso_current'] - 45.0,
                cei_score=metrics['cei_score'],
                overdue_percentage=metrics['overdue_percentage'],
                collection_cost_ratio=0.0, 
                avg_collection_period=metrics.get('avg_collection_period', 0.0),
                collection_effectiveness=metrics.get('collection_effectiveness', 0.0),
                dispute_resolution_time=0.0,
                automation_rate=0.0,
                bad_debt_percentage=0.0,
                concentration_risk_score=scores.get('risk_score', 0.0),
                high_risk_exposure=0.0
            )
            
            self.db.add(kpi_record)
            self.db.commit()
            
            return {
                "kpis": metrics,
                "message": "KPIs tracked successfully"
            }
            
        except Exception as e:
            self.db.rollback()
            logger.error(f"KPI tracking failed: {e}")
            raise HTTPException(status_code=500, detail=f"KPI tracking failed: {str(e)}")

    def handle_credit_chat_comprehensive(self, request: CreditChatRequest) -> CreditChatResponse:
        try:
            query_lower = request.query.lower()
            response_text = ""
            actions = []
            
            if "limit" in query_lower and request.customer_id:
                customer = self._get_customer(request.customer_id)
                profile = self._get_or_create_profile(customer.id)
                response_text = f"The current limit for {customer.name} is {profile.credit_limit}."
                actions.append(ChatAction(action_type="link", action_name="View Calculation", action_details={"id": customer.id}))

            elif "health" in query_lower or "report" in query_lower:
                response_text = "I can generate a comprehensive health report for you. Use the 'Generate Report' button."
                actions.append(ChatAction(action_type="button", action_name="Generate Report", action_details={"endpoint": "/health-report/generate"}))
            else:
                response_text = ai_service.generate_response(f"You are a Credit Control Assistant. Answer this: {request.query}")

            return CreditChatResponse(
                response=response_text,
                actions_taken=[],
                suggested_actions=actions,
                confidence_score=0.9,
                timestamp=datetime.utcnow()
            )

        except Exception as e:
            logger.error(f"Chat error: {e}")
            return CreditChatResponse(response="I encountered an error.", confidence_score=0.0)

    # ===== DASHBOARD =====

    def get_credit_dashboard(self, period: str) -> CreditDashboard:
        return CreditDashboard(
            overall_metrics={},
            dso_analysis={},
            aging_analysis={},
            risk_distribution={},
            top_customers_at_risk=[],
            recent_actions=[],
            upcoming_reviews=[],
            policy_compliance_status={},
            collection_performance={},
            generated_at=datetime.utcnow()
        )

    # ===== STORAGE HELPERS =====

    def _store_limit_history(self, customer_id: int, new_limit: float, change_reason: str):
        profile = self._get_or_create_profile(customer_id)
        history = CreditLimitHistory(
            profile_id=profile.id,
            old_limit=profile.credit_limit,
            new_limit=new_limit,
            change_reason=change_reason,
            approved_by=1,
            approval_status="approved",
            effective_from=datetime.utcnow()
        )
        profile.credit_limit = new_limit
        self.db.add(history)
        self.db.commit()

    def _store_pattern_analysis(self, customer_id: int, result: PatternAnalysisResult):
        profile = self._get_or_create_profile(customer_id)
        analysis = PaymentPatternAnalysis(
            profile_id=profile.id,
            analysis_period=result.analysis_period,
            pattern_type=result.pattern_type,
            risk_assessment=json.dumps(result.risk_assessment),
            suggested_actions=result.recommendations,
            analyzed_at=datetime.utcnow()
        )
        self.db.add(analysis)
        self.db.commit()

    def _store_health_report(self, response: HealthReportResponse):
        """
        Store the health report.
        CRITICAL FIX: Pydantic models (like InsightItem in key_insights) MUST be converted 
        to dicts before passing to SQLAlchemy JSON columns.
        """
        report = ReceivablesHealthReport(
            report_date=response.report_date,
            period=response.period,
            total_receivables=response.total_receivables,
            overdue_amount=response.overdue_amount,
            dso_current=response.dso_current,
            cei_score=response.cei_score,
            aging_0_30=response.aging_buckets.bucket_0_30,
            aging_31_60=response.aging_buckets.bucket_31_60,
            aging_61_90=response.aging_buckets.bucket_61_90,
            aging_91_plus=response.aging_buckets.bucket_91_plus,
            risk_distribution=response.risk_distribution.dict(),
            
            # FIX: Convert Pydantic objects to dicts for JSON serialization
            key_insights=[item.dict() for item in response.key_insights],
            
            priority_actions=response.priority_actions,
            trend_analysis=response.trend_analysis,
            recommendations=response.strategic_recommendations + response.operational_recommendations,
            predicted_impact=response.implementation_roadmap,
            generated_by=1
        )
        self.db.add(report)
        self.db.commit()

    def _store_financing_proposal(self, response: FactoringAnalysisResponse):
        proposal = FinancingProposal(
            customer_id=response.customer_id,
            proposal_type="Factoring",
            total_invoice_amount=response.cost_benefit_analysis.total_invoice_value,
            net_disbursal=response.cost_benefit_analysis.net_disbursal,
            total_cost=response.cost_benefit_analysis.total_cost,
            status="Draft"
        )
        self.db.add(proposal)
        self.db.commit()

    # ===== KEEPING ORIGINAL HELPER METHODS =====
    
    def _apply_accounting_policy(self, policy: Dict[str, Any], 
                                 financial_data: Dict[str, Any],
                                 payment_history: Dict[str, Any],
                                 customer: Customer) -> Dict[str, Any]:
        """Apply accounting policy to calculate credit limit"""
        # Parse policy formula
        formula = policy.get('credit_limit_formula', '')
        
        # Extract variables from formula
        variables = self._extract_formula_variables(formula)
        
        # Calculate base limit
        base_limit = self._calculate_base_limit_from_formula(
            formula, variables, financial_data, payment_history
        )
        
        # Apply risk tier multipliers
        risk_tier = self._determine_risk_tier_from_data(
            financial_data, payment_history
        )
        risk_multiplier = policy['risk_tier_multipliers'].get(risk_tier.value, 1.0)
        
        # Apply adjustments
        adjustments = self._apply_policy_adjustments(
            base_limit, policy, financial_data, payment_history, customer
        )
        
        # Calculate final limit
        final_limit = base_limit * risk_multiplier
        for adjustment in adjustments:
            final_limit *= adjustment['adjustment_factor']
        
        # Apply reserve requirements
        reserve_rate = policy['reserve_requirements'].get(risk_tier.value, 0.0)
        final_limit_with_reserve = final_limit * (1 - reserve_rate)
        
        return {
            'methodology': 'accounting_policy_based',
            'base_calculation': {
                'formula': formula,
                'base_limit': base_limit,
                'risk_tier': risk_tier.value,
                'risk_multiplier': risk_multiplier
            },
            'adjustment_factors': adjustments,
            'final_limit': final_limit_with_reserve,
            'reserve_rate': reserve_rate,
            'risk_tier': risk_tier
        }
    
    def _extract_formula_variables(self, formula: str) -> List[str]:
        """Extract variables from formula string"""
        variables = []
        for var in ['revenue', 'sales', 'purchase', 'invoice', 'assets', 'equity']:
            if var in formula.lower():
                variables.append(var)
        return variables
    
    def _calculate_base_limit_from_formula(self, formula: str, variables: List[str],
                                           financial_data: Dict[str, Any],
                                           payment_history: Dict[str, Any]) -> float:
        """Calculate base limit using formula and data"""
        data_map = {
            'annual_revenue': financial_data.get('annual_revenue', 0),
            'monthly_sales': financial_data.get('monthly_sales', 0),
            'avg_monthly_purchase': financial_data.get('avg_monthly_purchase', 0),
            'avg_invoice_value': financial_data.get('avg_invoice_value', 0),
            'total_assets': financial_data.get('total_assets', 0),
            'equity': financial_data.get('equity', 0),
            'dso': payment_history.get('dso', 30)
        }
        
        if 'revenue' in formula.lower():
            return data_map['annual_revenue'] * 0.1  # 10% of annual revenue
        elif 'sales' in formula.lower():
            return data_map['monthly_sales'] * 3  # 3 months of sales
        elif 'purchase' in formula.lower():
            return data_map['avg_monthly_purchase'] * 2  # 2 months purchase
        else:
            return data_map['avg_monthly_purchase'] * 2  # Default

    # ===== POLICY COMPLIANCE CHECKING =====
    
    def check_policy_compliance(self, customer_id: int) -> Dict[str, Any]:
        """Check customer compliance with credit policy"""
        try:
            customer = self.db.query(Customer).filter(Customer.id == customer_id).first()
            if not customer or not hasattr(customer, 'credit_profile'):
                raise HTTPException(status_code=404, detail="Customer or credit profile not found")
            
            profile = customer.credit_profile
            policy = self._get_active_credit_policy()
            
            if not policy:
                return {"compliance_status": "no_active_policy", "checks": []}
            
            compliance_checks = []
            
            # Check credit limit compliance
            limit_check = self._check_credit_limit_compliance(profile, policy)
            compliance_checks.append(limit_check)
            
            # Check payment terms compliance
            terms_check = self._check_payment_terms_compliance(profile, policy)
            compliance_checks.append(terms_check)
            
            # Check review frequency compliance
            review_check = self._check_review_frequency_compliance(profile)
            compliance_checks.append(review_check)
            
            # Check documentation compliance
            doc_check = self._check_documentation_compliance(customer_id, policy)
            compliance_checks.append(doc_check)
            
            # Calculate overall compliance score
            overall_score = self._calculate_compliance_score(compliance_checks)
            
            return {
                "compliance_status": "compliant" if overall_score >= 80 else "non_compliant",
                "compliance_score": overall_score,
                "checks": compliance_checks,
                "policy_applied": policy.name,
                "last_compliance_check": datetime.utcnow()
            }
            
        except Exception as e:
            logger.error(f"Policy compliance check failed: {e}")
            raise HTTPException(status_code=500, detail=f"Compliance check failed: {str(e)}")

    def _create_policy_from_ai_data(self, ai_data: Dict[str, Any],
                                  requirements: Dict[str, Any],
                                  historical_data: Dict[str, Any]) -> CreditPolicy:
        """Create CreditPolicy model from AI-generated data"""
        policy = CreditPolicy(
            name=f"{requirements['industry']} Credit Policy v1.0",
            description="AI-generated credit policy based on company requirements",
            version="1.0",
            status="draft",
            industry_multipliers=ai_data.get('industry_multipliers', {}),
            risk_tier_limits=ai_data.get('risk_tier_limits', {}),
            base_formula=ai_data.get('base_formula', 
                "avg_monthly_invoice * risk_multiplier * industry_multiplier"),
            adjustment_factors=ai_data.get('adjustment_factors', {}),
            default_payment_terms="Net 30",
            grace_period_days=7,
            late_payment_penalty=0.02,
            risk_thresholds=ai_data.get('risk_thresholds', {}),
            economic_indicators=ai_data.get('economic_indicators', {}),
            approval_matrix=ai_data.get('approval_matrix', {}),
            documentation_requirements=ai_data.get('documentation_requirements', {}),
            created_by=1,  # Default admin user
            effective_from=datetime.utcnow(),
            policy_sections=ai_data  # Store full AI response
        )
        return policy
    
    def create_policy_from_historical_data(self, historical_data: Dict[str, Any]) -> CreditPolicy:
        """Create credit policy by analyzing historical data"""
        try:
            # Analyze historical patterns
            analysis = self._analyze_historical_data_for_policy(historical_data)
            
            # Get AI-generated policy
            prompt = prompts.POLICY_CREATION_FROM_DATA.format(
                historical_analysis=json.dumps(analysis, indent=2),
                industry=analysis.get('industry', 'general'),
                industry_terms=analysis.get('industry_terms', 'Net 30'),
                industry_dso=analysis.get('industry_dso', 45),
                industry_risks=json.dumps(analysis.get('industry_risks', [])),
                target_dso=analysis.get('target_dso', 45),
                risk_tolerance=analysis.get('risk_tolerance', 'moderate'),
                growth_strategy=analysis.get('growth_strategy', 'balanced'),
                cash_flow_needs=analysis.get('cash_flow_needs', 'moderate'),
                customer_segments=json.dumps(analysis.get('customer_segments', {}))
            )
            
            ai_response = ai_service.generate_response(prompt)
            policy_data = json_extractor.extract_json_from_response(ai_response)
            
            # Create policy
            policy = CreditPolicy(
                name=f"Data-Driven Credit Policy {datetime.now().strftime('%Y%m%d')}",
                description="Policy developed from historical data analysis",
                version="1.0",
                status="draft",
                industry_multipliers=policy_data.get('industry_multipliers', {}),
                risk_tier_limits=policy_data.get('risk_tier_limits', {}),
                base_formula=policy_data.get('base_formula', 
                    "avg_monthly_invoice * 2 * risk_multiplier"),
                adjustment_factors=policy_data.get('adjustment_factors', {}),
                default_payment_terms=policy_data.get('default_payment_terms', 'Net 30'),
                grace_period_days=policy_data.get('grace_period_days', 7),
                late_payment_penalty=policy_data.get('late_payment_penalty', 0.02),
                risk_thresholds=policy_data.get('risk_thresholds', {}),
                economic_indicators=policy_data.get('economic_indicators', {}),
                approval_matrix=policy_data.get('approval_matrix', {}),
                created_by=1,
                effective_from=datetime.utcnow(),
                policy_sections=policy_data
            )
            
            self.db.add(policy)
            self.db.commit()
            return policy
            
        except Exception as e:
            self.db.rollback()
            logger.error(f"Policy creation from data failed: {e}")
            raise
    
    def _determine_payment_pattern_category(self, metrics: Dict[str, Any], 
                                         criteria: Optional[Dict[str, Any]]) -> PaymentPattern:
        """Determine payment pattern category based on metrics"""
        # Use custom criteria or default
        if criteria:
            return self._apply_custom_criteria(metrics, criteria)
        
        # Default categorization logic
        on_time_pct = metrics.get('on_time_percentage', 0)
        avg_delay = metrics.get('avg_payment_delay', 0)
        consistency = metrics.get('consistency_score', 50)
        
        if on_time_pct >= 95 and avg_delay <= 7 and consistency >= 90:
            return PaymentPattern.EXCELLENT
        elif on_time_pct >= 85 and avg_delay <= 15 and consistency >= 75:
            return PaymentPattern.GOOD
        elif on_time_pct >= 70 and avg_delay <= 30 and consistency >= 60:
            return PaymentPattern.FAIR
        else:
            return PaymentPattern.POOR

    # ===== ORIGINAL HELPER METHODS (KEPT FOR COMPATIBILITY) =====
    
    def _calculate_credit_kpis(self, period: str) -> Dict[str, float]:
        """Calculate comprehensive credit KPIs"""
        # Get data for period
        period_dates = self._calculate_period_dates(f"last_{period}")
        
        receivables_data = self.db.query(AccountsReceivable).filter(
            AccountsReceivable.created_at >= period_dates['current_start']
        ).all()
        
        invoice_data = self.db.query(Invoice).filter(
            Invoice.invoice_date >= period_dates['current_start']
        ).all()
        
        customer_data = self.db.query(Customer).join(CreditProfile).all()
        
        # Calculate KPIs
        kpis = {}
        
        # Financial KPIs
        total_receivables = sum(float(r.balance_due or 0) for r in receivables_data)
        kpis['total_receivables'] = total_receivables
        
        overdue_amount = sum(float(r.balance_due or 0) for r in receivables_data 
                           if r.due_date and r.due_date < datetime.utcnow().date())
        kpis['overdue_percentage'] = (overdue_amount / total_receivables * 100) if total_receivables > 0 else 0
        
        total_sales = sum(float(i.total_amount or 0) for i in invoice_data)
        kpis['dso_current'] = (total_receivables / total_sales * 90) if total_sales > 0 else 0
        kpis['dso_target'] = 45.0
        kpis['dso_variance'] = kpis['dso_current'] - kpis['dso_target']
        
        kpis['cei_score'] = self._calculate_cei_score(receivables_data, invoice_data, period_dates)
        
        # Operational KPIs (simplified calculations)
        kpis['avg_collection_period'] = kpis['dso_current']
        kpis['collection_effectiveness'] = kpis['cei_score'] / 100
        
        # Risk KPIs
        bad_debt_amount = sum(float(r.balance_due or 0) for r in receivables_data 
                            if r.due_date and (datetime.utcnow().date() - r.due_date).days > 180)
        kpis['bad_debt_percentage'] = (bad_debt_amount / total_receivables * 100) if total_receivables > 0 else 0
        
        # Concentration risk
        customer_exposures = []
        for customer in customer_data:
            if hasattr(customer, 'credit_profile'):
                exposure = sum(float(r.balance_due or 0) for r in receivables_data 
                                         if r.customer_id == customer.id)
                if exposure > 0:
                    customer_exposures.append(exposure)
        
        if customer_exposures:
            # Calculate Herfindahl-Hirschman Index (HHI)
            total_exposure = sum(customer_exposures)
            hhi = sum((exp / total_exposure * 100) ** 2 for exp in customer_exposures)
            kpis['concentration_risk_score'] = min(100, hhi / 100)  # Normalize to 0-100
        else:
            kpis['concentration_risk_score'] = 0
        
        # High-risk exposure
        high_risk_exposure = 0
        for customer in customer_data:
            if hasattr(customer, 'credit_profile'):
                if customer.credit_profile.risk_tier in [RiskTier.RED, RiskTier.BLACK]:
                    exposure = sum(float(r.balance_due or 0) for r in receivables_data 
                                   if r.customer_id == customer.id)
                    high_risk_exposure += exposure
        
        kpis['high_risk_exposure'] = (high_risk_exposure / total_receivables * 100) if total_receivables > 0 else 0
        
        # Cost ratios (simplified)
        kpis['collection_cost_ratio'] = 0.05  # 5% assumption
        
        # Time-based KPIs
        kpis['dispute_resolution_time'] = 7.0  # 7 days assumption
        kpis['automation_rate'] = 0.70  # 70% automation assumption
        
        return kpis

    # ===== IMPLEMENTATION METHODS =====
    
    def _store_policy_based_calculation(self, customer_id: int, response: PolicyBasedCreditLimitResponse):
        """Store policy-based calculation in history"""
        history = CreditLimitHistory(
            profile_id=self._get_profile_id(customer_id),
            old_limit=self._get_current_limit(customer_id),
            new_limit=response.final_recommended_limit,
            change_reason="Policy-based calculation",
            calculation_details=response.dict(),
            recommended_by_ai=True,
            ai_confidence=0.85,
            ai_reasoning="Calculated based on accounting policy",
            approval_status="pending"
        )
        self.db.add(history)
        self.db.commit()
    
    def _store_payment_pattern_analysis_with_risk(self, customer_id: int, result: PatternAnalysisResult):
        """Store payment pattern analysis with risk mapping"""
        analysis = PaymentPatternAnalysis(
            profile_id=self._get_profile_id(customer_id),
            analysis_period=result.analysis_period,
            total_invoices=result.metrics.total_invoices,
            paid_invoices=result.metrics.paid_invoices,
            overdue_invoices=result.metrics.overdue_invoices,
            avg_payment_delay=result.metrics.avg_payment_delay,
            on_time_percentage=result.metrics.on_time_percentage,
            consistency_score=result.metrics.consistency_score,
            pattern_type=result.pattern_type,
            payment_pattern_category=result.payment_pattern.value,
            risk_assessment=json.dumps(result.risk_assessment),
            suggested_actions=result.recommendations,
            analyzed_at=result.analyzed_at,
            next_analysis_due=result.analyzed_at + timedelta(days=30)
        )
        self.db.add(analysis)
        self.db.commit()
    
    def _store_customer_categorization(self, response: CustomerCategorizationResponse):
        """Store customer categorization results"""
        # Update customer credit profiles with new categories
        for customer in response.categorized_customers:
            profile = self.db.query(CreditProfile).filter(
                CreditProfile.customer_id == customer['customer_id']
            ).first()
            if profile:
                profile.payment_pattern = customer['category']
                profile.risk_score = customer['risk_score']
                profile.last_review_date = datetime.utcnow()
                profile.next_review_date = datetime.utcnow() + timedelta(
                    days=self._get_review_days_for_category(customer['category'])
                )
        self.db.commit()
    
    def _store_factoring_evaluation(self, response: FactoringAnalysisResponse):
        """Store factoring evaluation"""
        proposal = FinancingProposal(
            customer_id=response.customer_id,
            proposal_type="factoring",
            invoice_ids=[inv['invoice_id'] for inv in response.invoice_details],
            total_invoice_amount=response.cost_benefit_analysis.total_invoice_value,
            discount_rate=response.proposal_summary.get('provider_rate', 0),
            processing_fee=0.005,  # 0.5% assumption
            advance_percentage=response.proposal_summary.get('advance_percentage', 80),
            net_disbursal=response.cost_benefit_analysis.net_disbursal,
            factoring_cost=response.cost_benefit_analysis.factoring_fees,
            interest_cost=0,  # Included in factoring fees
            total_cost=response.cost_benefit_analysis.total_cost,
            risk_assessment=response.risk_assessment.dict(),
            customer_impact=json.dumps(response.strategic_considerations),
            cash_flow_improvement=response.cost_benefit_analysis.immediate_cash_flow,
            provider_name=response.proposal_summary.get('provider_name', 'Unknown'),
            provider_rating=response.proposal_summary.get('provider_rating', 'A'),
            provider_terms=json.dumps(response.recommendation.optimal_structure),
            status="evaluated",
            approval_status="pending"
        )
        self.db.add(proposal)
        self.db.commit()
    
    def _store_health_report_comprehensive(self, report_id: str, response: HealthReportResponse, report_type: str):
        """Store comprehensive health report"""
        report = ReceivablesHealthReport(
            report_date=response.report_date,
            period=response.period,
            total_receivables=response.total_receivables,
            overdue_amount=response.overdue_amount,
            dso_current=response.dso_current,
            dso_target=response.dso_target,
            cei_score=response.cei_score,
            aging_0_30=response.aging_buckets.bucket_0_30,
            aging_31_60=response.aging_buckets.bucket_31_60,
            aging_61_90=response.aging_buckets.bucket_61_90,
            aging_91_plus=response.aging_buckets.bucket_91_plus,
            risk_distribution=response.risk_distribution.dict(),
            key_insights=response.key_insights,
            priority_actions=response.priority_actions,
            trend_analysis=response.trend_analysis,
            recommendations=response.strategic_recommendations + response.operational_recommendations,
            predicted_impact=response.implementation_roadmap,
            generated_by=1  # Default user
        )
        self.db.add(report)
        self.db.commit()

    def run_bulk_overdue_reminders(self, dry_run: bool = False, customer_ids: List[int] = None, filters: Dict[str, Any] = None, instructions: str = None) -> str:
        """Orchestrates the bulk overdue check and email sending process with optional filtering."""
        logger.info(f"Starting automated bulk dunning run... DryRun={dry_run}, Customers={customer_ids}, Filters={filters}")
        
        # Start building the query
        query = (
            self.db.query(AccountsReceivable, Customer)
            .join(Customer, AccountsReceivable.customer_id == Customer.id)
            .filter(
                AccountsReceivable.status == 'Open',
                Customer.email.isnot(None)
            )
        )

        # Apply Date Filter (Due Date)
        today = datetime.utcnow().date()
        cutoff_date = today
        
        if filters and filters.get("min_overdue_days"):
            try:
                min_days = int(filters["min_overdue_days"])
                cutoff_date = today - timedelta(days=min_days)
                logger.info(f"Applying overdue filter: > {min_days} days (Due before {cutoff_date})")
                query = query.filter(AccountsReceivable.due_date < cutoff_date)
            except ValueError:
                error_msg = f"Invalid min_overdue_days value: {filters['min_overdue_days']}. Aborting to prevent 'send to all' error."
                logger.error(error_msg)
                return error_msg
        
        # Apply Customer Filter (Specific list)
        if customer_ids:
            logger.info(f"Filtering for specific customer IDs: {customer_ids}")
            query = query.filter(Customer.id.in_(customer_ids))
        elif customer_ids == []: 
            # If explicit empty list was passed, it means we searched but found no one.
            # DO NOT return all.
            return "No customers matched the criteria. Process aborted."

        overdue_items = query.all()

        if not overdue_items:
            msg = "No overdue items found matching the criteria."
            logger.info(msg)
            return msg

        customer_groups = {}
        for ar, cust in overdue_items:
            if cust.id not in customer_groups:
                customer_groups[cust.id] = {
                    "customer": cust,
                    "invoices": []
                }
            customer_groups[cust.id]["invoices"].append(ar)

        logger.info(f"Processing overdue reminders for {len(customer_groups)} customers.")
        
        processed_count = 0
        success_count = 0
        failed_count = 0

        for cust_id, data in customer_groups.items():
            customer = data["customer"]
            invoices = data["invoices"]
            
            try:
                self.comm_service.process_customer_dunning(
                    customer=customer,
                    overdue_items=invoices,
                    dry_run=dry_run,
                    instructions=instructions
                )
                success_count += 1
            except Exception as e:
                logger.error(f"Failed to process dunning for customer {cust_id}: {e}")
                failed_count += 1
            
            processed_count += 1

        status = "Dry Run" if dry_run else "Execution"
        summary = (f"Bulk dunning run completed ({status}).\n"
                   f"Processed {processed_count} customers.\n"
                   f"Successful: {success_count}, Failed: {failed_count}.")
        
        logger.info(summary)
        return summary
        
    # ===== AGENT WORKFLOW =====
    
    def run_agent_workflow(self, customer_id: int):
        """Run the LangGraph agent for background processing."""
        try:
            result = self.workflow_engine.run_workflow(customer_id)
            return {"status": "completed", "output": result.get("final_output")}
        except Exception as e:
            logger.error(f"Workflow failed: {e}")
            raise HTTPException(status_code=500, detail="Workflow execution failed")