## services/workflow_graph.py
from typing import Dict, TypedDict, Any
from langgraph.graph import StateGraph, END
from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import datetime
from .intelligence_service import IntelligenceService
from .communication_service import CommunicationService
from ..models import CreditActionQueue, ActionStatus, CreditProfile
from core_data_transformation.models import Invoice

# Define State
class AgentState(TypedDict):
    customer_id: int
    profile_id: int
    risk_data: Dict[str, Any]
    overdue_status: Dict[str, Any]
    action_plan: Dict[str, Any]
    final_output: str

class CreditWorkflowGraph:
    """
    LangGraph-based workflow for the Credit Control Agent.
    Nodes: Assess Risk -> Check Overdue -> Determine Action -> (Human Approval)
    """
    def __init__(self, db: Session):
        self.db = db
        self.intel_service = IntelligenceService(db)
        self.comm_service = CommunicationService(db)
        self.workflow = self._build_graph()

    def _build_graph(self):
        workflow = StateGraph(AgentState)

        workflow.add_node("assess_risk", self.assess_risk_node)
        workflow.add_node("check_overdue", self.check_overdue_node)
        workflow.add_node("plan_action", self.plan_action_node)
        workflow.add_node("create_db_task", self.create_db_task_node)

        workflow.set_entry_point("check_overdue")
        
        # Logic: If overdue, assess risk. If not, end.
        workflow.add_conditional_edges(
            "check_overdue",
            lambda x: "assess_risk" if x['overdue_status']['is_overdue'] else "end"
        )
        
        workflow.add_edge("assess_risk", "plan_action")
        workflow.add_edge("plan_action", "create_db_task")
        workflow.add_edge("create_db_task", END)
        
        return workflow.compile()

    def check_overdue_node(self, state: AgentState) -> AgentState:
        """
        Check for actual overdue invoices in the database.
        """
        customer_id = state['customer_id']
        today = datetime.now().date()
        
        # Query overdue invoices
        overdue_invoices = self.db.query(Invoice).filter(
            Invoice.customer_id == customer_id,
            Invoice.status == 'Open',
            Invoice.due_date < today
        ).all()
        
        if not overdue_invoices:
            state['overdue_status'] = {"is_overdue": False, "amount": 0.0, "days": 0}
            state['final_output'] = "No overdue invoices found. Workflow ending."
            return state

        total_amount = sum(float(inv.balance_due) for inv in overdue_invoices)
        
        # Calculate max overdue days
        max_days = 0
        for inv in overdue_invoices:
            if inv.due_date:
                days = (today - inv.due_date).days
                if days > max_days:
                    max_days = days

        state['overdue_status'] = {
            "is_overdue": True, 
            "amount": total_amount, 
            "days": max_days,
            "count": len(overdue_invoices)
        }
        return state

    def assess_risk_node(self, state: AgentState) -> AgentState:
        # Re-calculate score dynamically
        risk_data = self.intel_service.calculate_credit_score(state['customer_id'])
        state['risk_data'] = risk_data
        return state

    def plan_action_node(self, state: AgentState) -> AgentState:
        risk = state['risk_data']
        days = state['overdue_status']['days']
        amount = state['overdue_status']['amount']
        
        # Default action
        action = {
            "type": "email",
            "priority": "medium",
            "reason": f"Customer is {days} days overdue (${amount}) and Risk Tier is {risk.get('tier')}"
        }

        # Escalation Logic
        risk_tier_str = str(risk.get('tier', ''))
        if days > 60 or "Red" in risk_tier_str or "Black" in risk_tier_str:
            action["type"] = "call"
            action["priority"] = "high"
            action["reason"] += ". High risk/delay triggers call."
        elif amount > 50000:
            action["type"] = "call"
            action["priority"] = "high"
            action["reason"] += ". High value overdue triggers call."
        
        # Generate content
        if action["type"] == "email":
            draft = self.comm_service.generate_draft_email(
                state['profile_id'], 
                {"overdue_amount": amount, "days_overdue": days}
            )
            action["content"] = draft
        else:
            action["content"] = (
                f"CALL SCRIPT: \n"
                f"1. Reference overdue amount: ${amount}\n"
                f"2. Mention days overdue: {days}\n"
                f"3. Risk Level: {risk_tier_str}\n"
                f"4. Goal: Secure promise to pay date within 3 days."
            )
            
        state['action_plan'] = action
        return state

    def create_db_task_node(self, state: AgentState) -> AgentState:
        # Save to database for Human-in-the-Loop approval
        new_action = CreditActionQueue(
            profile_id=state['profile_id'],
            action_type=state['action_plan']['type'],
            priority=state['action_plan']['priority'],
            ai_reasoning=state['action_plan']['reason'],
            expected_impact="Reduce DSO and improve cash flow.",
            generated_content=state['action_plan']['content'],
            status=ActionStatus.PENDING,
            context_data={
                "overdue_amount": state['overdue_status']['amount'],
                "overdue_days": state['overdue_status']['days']
            }
        )
        self.db.add(new_action)
        self.db.commit()
        self.db.refresh(new_action)
        
        state['final_output'] = f"Action created in queue with ID: {new_action.id}"
        return state

    def run_workflow(self, customer_id: int):
        profile = self.db.query(CreditProfile).filter(CreditProfile.customer_id == customer_id).first()
        if not profile:
            return {"status": "error", "message": "Profile not found"}
            
        initial_state = {
            "customer_id": customer_id,
            "profile_id": profile.id,
            "risk_data": {},
            "overdue_status": {},
            "action_plan": {},
            "final_output": ""
        }
        
        return self.workflow.invoke(initial_state)