## services/intelligence_service.py
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import Dict, Any, List, Optional
from datetime import datetime
import pandas as pd
import numpy as np
import logging

from ..models import CreditProfile, RiskTier
from core_data_transformation.models import Invoice, Customer, AccountsReceivable
from utils.watsonx import ai_service
from utils.json_utils import json_extractor
from .. import prompts  # CHANGED: Import from prompts module

logger = logging.getLogger(__name__)

class IntelligenceService:
    def __init__(self, db: Session):
        self.db = db

    def calculate_credit_score(self, customer_id: int) -> Dict[str, Any]:
        """
        Calculates internal credit score based on real payment history and invokes AI for qualitative assessment.
        Updated to use AccountsReceivable table for precise aging data.
        """
        try:
            # 1. Gather Real Data
            customer = self.db.query(Customer).filter(Customer.id == customer_id).first()
            if not customer:
                logger.error(f"Customer {customer_id} not found during credit score calculation")
                raise ValueError(f"Customer {customer_id} not found")

            # Fetch AR data for this customer
            ar_entries = self.db.query(AccountsReceivable).filter(AccountsReceivable.customer_id == customer_id).all()
            
            # Default values for new customers
            if not ar_entries:
                logger.info(f"No AR history found for customer {customer_id}, returning default new customer profile")
                return {
                    "score": 50.0, 
                    "tier": RiskTier.YELLOW, 
                    "limit_recommendation": 0.0,
                    "reason": "New customer with no transaction history"
                }

            # 2. Calculate Quantitative Metrics using AR table
            total_entries = len(ar_entries)
            
            # Convert to DataFrame
            data = []
            for entry in ar_entries:
                data.append({
                    "status": entry.status,
                    "days_past_due": entry.days_past_due or 0,
                    "amount": float(entry.amount or 0),
                    "dunning_level": entry.dunning_level or 0
                })
            
            df = pd.DataFrame(data)

            # Metrics
            # Weighted Average Days Past Due
            total_due = df['amount'].sum()
            if total_due > 0:
                weighted_dpd = (df['days_past_due'] * df['amount']).sum() / total_due
            else:
                weighted_dpd = 0

            # Dunning Risk Factor
            max_dunning = df['dunning_level'].max()
            
            # On-Time Percentage (items with <= 0 DPD)
            on_time_count = len(df[df['days_past_due'] <= 0])
            on_time_pct = (on_time_count / total_entries * 100) if total_entries > 0 else 0
            
            # Tenure Calculation
            tenure_months = 0
            if customer.created_at:
                tenure_months = (datetime.now() - customer.created_at).days // 30

            # Trend Analysis (Simple heuristic based on recent max dunning)
            trend_description = "Stable"
            if max_dunning > 2:
                trend_description = "Critical - High Dunning Level"
            elif weighted_dpd > 30:
                trend_description = "Deteriorating - Slow Payment"
            elif weighted_dpd < 5:
                trend_description = "Excellent"

            # Profile Data
            profile = self.db.query(CreditProfile).filter(CreditProfile.customer_id == customer_id).first()
            current_limit = float(profile.credit_limit) if profile else float(customer.credit_limit or 0)
            external_rating = profile.external_rating_value if profile and profile.external_rating_value else "Not Rated"

            # 3. AI Qualitative Assessment
            prompt = prompts.RISK_ASSESSMENT.format(  # CHANGED: Use module var
                customer_name=customer.name,
                industry=customer.industry or "General",
                tenure_months=tenure_months,
                total_purchase_value=total_due, # approximation
                avg_monthly_invoice=total_due/12 if total_due else 0,
                max_invoice=df['amount'].max(),
                utilization_percentage=0, # calculated elsewhere
                payment_pattern="Variable",
                avg_delay_days=weighted_dpd,
                on_time_pct=round(on_time_pct, 2),
                consistency_score=70, # placeholder
                industry_risk_score=50,
                economic_outlook="Stable",
                seasonality_detected="No",
                recent_anomalies="None",
                trend_description=trend_description,
                external_rating=external_rating,
                current_limit=current_limit
            )
            
            ai_response = ai_service.generate_response(prompt)
            ai_result = json_extractor.extract_json_from_response(ai_response)
            
            # Validation of AI response
            if not isinstance(ai_result, dict) or "score" not in ai_result:
                raise ValueError("Invalid format received from AI service")

            return ai_result

        except Exception as e:
            logger.error(f"Credit Score Calculation failed for customer {customer_id}: {str(e)}", exc_info=True)
            # Fail-safe return
            return {
                "score": 50.0, 
                "tier": RiskTier.YELLOW, 
                "limit_recommendation": 0.0, 
                "reason": "System error during calculation, default values applied."
            }

    def update_profile_stats(self, profile: CreditProfile) -> None:
        """
        Recalculates utilization and overdue metrics for a profile using database aggregation.
        """
        try:
            # Efficient Aggregation query using Invoice table
            stats = self.db.query(
                func.sum(Invoice.balance_due).label('total_outstanding')
            ).filter(
                Invoice.customer_id == profile.customer_id,
                Invoice.status == 'Open'
            ).first()

            total_outstanding = stats.total_outstanding if stats and stats.total_outstanding else 0.0
            
            # Update Profile
            profile.utilized_limit = total_outstanding
            
            if profile.credit_limit and profile.credit_limit > 0:
                profile.utilization_percentage = (float(total_outstanding) / float(profile.credit_limit)) * 100
            else:
                profile.utilization_percentage = 0.0 if total_outstanding == 0 else 100.0
                
            profile.updated_at = datetime.utcnow()
            self.db.add(profile)
            self.db.commit()
            
        except Exception as e:
            self.db.rollback()
            logger.error(f"Failed to update profile stats for profile {profile.id}: {str(e)}")
            raise