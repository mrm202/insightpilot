# # credit_control_agent/router.py
# from datetime import datetime
# from typing import Dict, Any, List
# from fastapi import APIRouter, Depends, HTTPException
# from sqlalchemy.orm import Session

# from database.session import get_db
# from nlp_interface.agents.credit_agent import CreditAgent
# from .service import CreditControlService
# from .schemas import (
#     CreditChatRequest, 
#     CreditChatResponse,
#     CreditLimitCalculationRequest,
#     CreditLimitResponse,
#     PaymentPatternAnalysisRequest,
#     PatternAnalysisResult,
#     HealthReportRequest,
#     HealthReportResponse,
#     FactoringAnalysisRequest,
#     FactoringAnalysisResponse,
#     PolicyDevelopmentRequest,
#     CreditPolicyResponse,
#     CreditDashboard
# )

# router = APIRouter(prefix="/credit-control", tags=["Credit Control"])

# # --- Dependencies ---
# def get_service(db: Session = Depends(get_db)) -> CreditControlService:
#     return CreditControlService(db)

# def get_agent(db: Session = Depends(get_db)) -> CreditAgent:
#     return CreditAgent(db)

# # --- Chat Endpoint ---
# @router.post("/chat", response_model=CreditChatResponse)
# async def chat(
#     request: CreditChatRequest,
#     agent: CreditAgent = Depends(get_agent)
# ):
#     """
#     Chat with the Credit Control Agent. 
#     Handles natural language queries about credit limits, reports, and policies.
#     """
#     try:
#         # We assume the agent has a method to process messages or executes via its 'execute' method
#         # Mapping to the existing execute method signature in CreditAgent
#         input_data = {
#             "query": request.query,
#             "history": request.chat_history or [],
#             "current_context": request.context.dict() if request.context else {}
#         }
        
#         result = await agent.execute(input_data)
        
#         return CreditChatResponse(
#             response=result.get("response", ""),
#             result_data=result.get("data"),
#             confidence_score=0.95,
#             timestamp=datetime.utcnow()
#         )
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=f"Agent error: {str(e)}")

# # --- Direct Service Endpoints ---

# @router.post("/limits/calculate", response_model=CreditLimitResponse)
# def calculate_credit_limit(
#     request: CreditLimitCalculationRequest,
#     service: CreditControlService = Depends(get_service)
# ):
#     """
#     Calculate or recalculate a credit limit for a specific customer.
#     """
#     try:
#         return service.calculate_credit_limit(request)
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))

# @router.post("/patterns/analyze", response_model=PatternAnalysisResult)
# def analyze_payment_pattern(
#     request: PaymentPatternAnalysisRequest,
#     service: CreditControlService = Depends(get_service)
# ):
#     """
#     Analyze payment patterns (seasonality, trends, delays) for a customer.
#     """
#     try:
#         return service.analyze_payment_pattern_with_risk_mapping(request)
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))

# @router.post("/reports/health", response_model=HealthReportResponse)
# def generate_health_report(
#     request: HealthReportRequest,
#     service: CreditControlService = Depends(get_service)
# ):
#     """
#     Generate a comprehensive receivables health report (DSO, Aging, Risk).
#     """
#     try:
#         return service.generate_comprehensive_health_report(request)
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))

# @router.post("/factoring/evaluate", response_model=FactoringAnalysisResponse)
# def evaluate_factoring(
#     request: FactoringAnalysisRequest,
#     service: CreditControlService = Depends(get_service)
# ):
#     """
#     Evaluate specific invoices for factoring suitability and cost/benefit.
#     """
#     try:
#         return service.evaluate_factoring_proposal_comprehensive(request)
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))

# @router.post("/policies/develop", response_model=CreditPolicyResponse)
# def develop_policy(
#     request: PolicyDevelopmentRequest,
#     service: CreditControlService = Depends(get_service)
# ):
#     """
#     Develop a new credit policy based on company requirements and historical data.
#     """
#     try:
#         return service.develop_credit_policy_from_requirements(request)
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))

# @router.post("/kpis/track")
# def track_kpis(
#     period: str = "monthly",
#     service: CreditControlService = Depends(get_service)
# ):
#     """
#     Trigger a calculation and storage of current Credit KPIs.
#     """
#     try:
#         return service.track_credit_kpis(period)
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))

# @router.get("/dashboard", response_model=CreditDashboard)
# def get_dashboard(
#     period: str = "monthly",
#     service: CreditControlService = Depends(get_service)
# ):
#     """
#     Retrieve the current Credit Control Dashboard metrics.
#     """
#     try:
#         return service.get_credit_dashboard(period)
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))

# @router.get("/negotiation-script/{customer_id}")
# def get_negotiation_script(
#     customer_id: int,
#     service: CreditControlService = Depends(get_service)
# ):
#     """
#     Generate a negotiation script for a specific customer.
#     """
#     try:
#         return service.generate_phone_negotiation_script(customer_id)
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))