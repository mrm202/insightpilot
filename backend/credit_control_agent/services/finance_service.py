# services/finance_service.py
from sqlalchemy.orm import Session
from typing import List, Dict, Any, Optional
from datetime import datetime
from ..models import FinancingProposal
from ..schemas import FactoringAnalysisResponse, CostBenefitAnalysis
from .. import prompts # CHANGED: Import from prompts module
from utils.watsonx import ai_service
from core_data_transformation.models import Invoice

class FinanceService:
    def __init__(self, db: Session):
        self.db = db

    def analyze_factoring_potential(self, invoice_ids: List[int], provider_rate: float, advance_percentage: float = 80.0) -> FactoringAnalysisResponse:
        """
        Analyzes invoices for factoring potential using real calculations (Weighted Avg Days, Net Impact).
        """
        invoices = self.db.query(Invoice).filter(Invoice.id.in_(invoice_ids)).all()
        
        if not invoices:
            raise ValueError("No valid invoices found for factoring analysis")

        total_val = sum(inv.balance_due for inv in invoices)
        
        # Calculate Weighted Average Days to Maturity (WADM)
        today = datetime.now().date()
        weighted_days_sum = 0
        
        for inv in invoices:
            due_date = inv.due_date if inv.due_date else today
            days_to_pay = (due_date - today).days
            days_to_pay = max(1, days_to_pay) 
            weighted_days_sum += (inv.balance_due * days_to_pay)
        
        avg_days = weighted_days_sum / total_val if total_val > 0 else 30
        
        # Cost Calculation
        factoring_fees = total_val * (provider_rate / 100) * (avg_days / 365)
        processing_fees = total_val * 0.005 # 0.5% standard processing fee
        
        advance_amount = total_val * (advance_percentage / 100)
        reserve_amount = total_val * (1 - (advance_percentage / 100))
        net_disbursal = advance_amount - factoring_fees - processing_fees
        total_cost = factoring_fees + processing_fees

        # AI Strategic Advice
        prompt = prompts.FINANCING_ADVISOR.format( # CHANGED: Use module var
            total_amount=f"{total_val:,.2f}",
            avg_days_to_due=int(avg_days),
            risk_tier="Mixed", 
            cost_rate=provider_rate,
            internal_rate=5.0 
        )

        try:
            recommendation_text = ai_service.generate_response(prompt)
        except:
            recommendation_text = "Proceed if cash flow urgency is high, as costs are moderate relative to immediate liquidity benefits."

        # Construct Analysis Object
        analysis_data = CostBenefitAnalysis(
            total_invoice_value=float(total_val),
            advance_amount=float(advance_amount),
            factoring_fees=float(factoring_fees),
            processing_fees=float(processing_fees),
            reserve_amount=float(reserve_amount),
            net_disbursal=float(net_disbursal),
            total_cost=float(total_cost),
            cost_as_percentage=(total_cost / total_val) * 100 if total_val else 0,
            annualized_cost_rate=provider_rate + (processing_fees/total_val * 100 * (365/avg_days)) if avg_days else 0,
            effective_interest_rate=provider_rate, 
            roi_analysis={"cost_ratio": f"{(total_cost/total_val)*100:.2f}%"},
            break_even_days=avg_days, 
            immediate_cash_flow=float(net_disbursal),
            cash_flow_timing_benefit=float(avg_days),
            working_capital_improvement=float(net_disbursal)
        )

        return analysis_data

    def optimize_factoring_selection(self, 
                                   target_cash_amount: float, 
                                   customer_ids: Optional[List[int]] = None,
                                   max_cost_percent: float = 5.0) -> Dict[str, Any]:
        """
        Advanced Optimization: Solves the 'Knapsack Problem' for liquidity.
        """
        # 1. Fetch Candidates
        query = self.db.query(Invoice).filter(Invoice.status == 'Open', Invoice.balance_due > 0)
        if customer_ids:
            query = query.filter(Invoice.customer_id.in_(customer_ids))
        
        candidates = query.all()
        
        if not candidates:
            return {"status": "error", "message": "No open invoices found to factor."}

        # 2. Score Candidates
        today = datetime.now().date()
        valid_invoices = []
        
        for inv in candidates:
            due = inv.due_date if inv.due_date else today
            days = (due - today).days
            
            # Provider Constraints Logic
            if days < 10: continue # Too soon to factor
            if days > 120: continue # Too old/risky
            
            # Estimated Cost (Simplified 3% rate for selection logic)
            est_cost = float(inv.balance_due) * 0.03 * (days / 30)
            
            valid_invoices.append({
                "id": inv.id,
                "amount": float(inv.balance_due),
                "days": days,
                "cost": est_cost,
                "inv_obj": inv
            })

        # 3. Optimization Algorithm (Greedy approach for performance)
        valid_invoices.sort(key=lambda x: x['cost'] / x['amount'])
        
        selected_invoices = []
        current_cash = 0.0
        total_cost = 0.0
        
        for item in valid_invoices:
            if current_cash >= target_cash_amount:
                break
            
            # Check if this single invoice blows the cost budget
            cost_pct = (item['cost'] / item['amount']) * 100
            if cost_pct > max_cost_percent:
                continue
                
            selected_invoices.append(item)
            current_cash += item['amount'] * 0.80 # Assuming 80% advance rate
            total_cost += item['cost']

        return {
            "target_cash": target_cash_amount,
            "achieved_cash": current_cash,
            "invoices_selected": [i['id'] for i in selected_invoices],
            "total_face_value": sum(i['amount'] for i in selected_invoices),
            "estimated_cost": total_cost,
            "invoice_count": len(selected_invoices)
        }

    # NEW METHOD: Scenario Comparison
    def simulate_factoring_scenario(self, invoice_ids: List[int]) -> Dict[str, Any]:
        """
        Compare factoring costs across multiple provider tiers (Low Cost/Slow vs High Cost/Fast).
        """
        scenarios = [
            {"name": "Bank Line", "rate": 8.0, "advance": 90.0},
            {"name": "Fintech A", "rate": 12.0, "advance": 85.0},
            {"name": "Instant Factor", "rate": 18.0, "advance": 80.0}
        ]
        
        results = []
        for s in scenarios:
            res = self.analyze_factoring_potential(invoice_ids, s['rate'], s['advance'])
            results.append({
                "provider": s['name'],
                "net_cash": res.net_disbursal,
                "total_fee": res.total_cost,
                "apr": res.annualized_cost_rate
            })
            
        return {"scenarios": results, "recommendation": min(results, key=lambda x: x['total_fee'])}