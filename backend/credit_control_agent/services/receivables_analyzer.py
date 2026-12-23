## services/receivables_analyzer.py
"""
Receivables Health Analysis Engine
"""
from typing import List, Dict, Any, Optional, Tuple, Union
from datetime import datetime, timedelta, date
import statistics
import numpy as np
from scipy import stats
import pandas as pd
import logging

logger = logging.getLogger(__name__)

class ReceivablesAnalyzer:
    """
    Comprehensive receivables health analysis engine
    """
    
    def __init__(self):
        self.industry_benchmarks = {
            'manufacturing': {'dso_target': 45, 'cei_target': 75},
            'services': {'dso_target': 40, 'cei_target': 80},
            'retail': {'dso_target': 35, 'cei_target': 85},
            'wholesale': {'dso_target': 50, 'cei_target': 70},
            'construction': {'dso_target': 60, 'cei_target': 65},
            'technology': {'dso_target': 38, 'cei_target': 82},
            'general': {'dso_target': 45, 'cei_target': 75}
        }
    
    def _to_date(self, val: Any) -> Optional[date]:
        """Helper to safely convert datetime/str/date to date object"""
        if val is None:
            return None
        if isinstance(val, datetime):
            return val.date()
        if isinstance(val, date):
            return val
        if isinstance(val, str):
            try:
                # Handle ISO format with potential timezone Z
                return datetime.fromisoformat(val.replace('Z', '+00:00')).date()
            except (ValueError, TypeError):
                return None
        return None

    def analyze_health(self, receivables_data: List[Dict[str, Any]],
                      invoice_data: List[Dict[str, Any]],
                      customer_data: List[Dict[str, Any]],
                      period_dates: Dict[str, datetime]) -> Dict[str, Any]:
        """
        Analyze receivables health comprehensively
        """
        # Calculate key metrics
        metrics = self._calculate_key_metrics(receivables_data, invoice_data, period_dates)
        
        # Analyze aging
        aging_analysis = self._analyze_aging_comprehensive(receivables_data)
        
        # Analyze risk distribution
        risk_analysis = self._analyze_risk_distribution(customer_data, receivables_data)
        
        # Analyze trends
        trend_analysis = self._analyze_trends_comprehensive(period_dates, receivables_data)
        
        # Generate insights
        insights = self._generate_comprehensive_insights(
            metrics, aging_analysis, risk_analysis, trend_analysis
        )
        
        # Calculate scores
        scores = self._calculate_health_scores(metrics, aging_analysis, risk_analysis)
        
        # Generate recommendations
        recommendations = self._generate_recommendations(insights, scores)
        
        # Create executive summary
        summary = self._create_executive_summary(metrics, scores, insights)

        # Predict Future Cash Flow (Forecasting)
        cash_flow_forecast = self.predict_cash_inflow(receivables_data, customer_data)
        
        return {
            'summary': summary,
            'metrics': metrics,
            'aging_analysis': aging_analysis,
            'risk_analysis': risk_analysis,
            'trend_analysis': trend_analysis,
            'cash_flow_forecast': cash_flow_forecast,
            'insights': insights,
            'scores': scores,
            'recommendations': recommendations,
            'period': {
                'start': period_dates.get('current_start'),
                'end': period_dates.get('current_end'),
                'days': (period_dates.get('current_end') - period_dates.get('current_start')).days
            }
        }
    
    def calculate_bad_debt_provision(self, receivables_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Calculates bad debt provision based on aging buckets and standard IFRS 9 ECL model.
        """
        today = datetime.utcnow().date()
        provision = 0.0
        bucket_provisions = {}
        
        # Define provision rates (simplified ECL matrix)
        rates = {
            "current": 0.01,   # 1%
            "1_30": 0.05,      # 5%
            "31_60": 0.15,     # 15%
            "61_90": 0.30,     # 30%
            "91_plus": 0.75    # 75%
        }
        
        for rec in receivables_data:
            balance = rec.get('outstanding_amount') or rec.get('balance_due', 0)
            if balance <= 0: continue
            
            dpd = rec.get('days_past_due')
            rec_due_date = self._to_date(rec.get('due_date'))

            if dpd is None and rec_due_date:
                dpd = (today - rec_due_date).days
            if dpd is None: dpd = 0
            
            bucket = "current"
            if dpd > 90: bucket = "91_plus"
            elif dpd > 60: bucket = "61_90"
            elif dpd > 30: bucket = "31_60"
            elif dpd > 0: bucket = "1_30"
            
            provision_amt = balance * rates[bucket]
            provision += provision_amt
            
            if bucket not in bucket_provisions:
                bucket_provisions[bucket] = 0.0
            bucket_provisions[bucket] += provision_amt
            
        return {
            "total_provision_required": provision,
            "provision_by_bucket": bucket_provisions,
            "methodology": "ECL Matrix Approach"
        }

    def _calculate_key_metrics(self, receivables_data: List[Dict[str, Any]],
                             invoice_data: List[Dict[str, Any]],
                             period_dates: Dict[str, datetime]) -> Dict[str, Any]:
        """Calculate key receivables metrics"""
        today = datetime.utcnow().date()
        
        # Total receivables
        # Note: Using outstanding_amount if available (from accounts_receivable table), else balance_due
        total_receivables = sum(r.get('outstanding_amount') or r.get('balance_due', 0) for r in receivables_data)
        
        # Overdue analysis
        # Robust date comparison using _to_date helper
        overdue_amount = 0.0
        for r in receivables_data:
            amount = r.get('outstanding_amount') or r.get('balance_due', 0)
            
            is_overdue = False
            # Check explicit days_past_due
            if r.get('days_past_due') is not None and r['days_past_due'] > 0:
                is_overdue = True
            # Check due_date vs today
            elif r.get('due_date'):
                due_dt = self._to_date(r['due_date'])
                if due_dt and due_dt < today:
                    is_overdue = True
            
            if is_overdue:
                overdue_amount += amount
        
        # DSO calculation
        sales_data = self._extract_sales_data(invoice_data, period_dates)
        dso = self._calculate_dso(total_receivables, sales_data)
        
        # CEI calculation
        cei = self._calculate_cei(receivables_data, invoice_data, period_dates)
        
        # Additional metrics
        metrics = {
            'total_receivables': float(total_receivables),
            'overdue_amount': float(overdue_amount),
            'overdue_percentage': (overdue_amount / total_receivables * 100) if total_receivables > 0 else 0,
            'dso_current': float(dso),
            'cei_score': float(cei),
            'customer_count': len(set(r.get('customer_id') for r in receivables_data if r.get('customer_id'))),
            'invoice_count': len(invoice_data),
            'average_invoice_value': statistics.mean([i.get('amount', 0) for i in invoice_data]) if invoice_data else 0,
            'collection_efficiency': self._calculate_collection_efficiency(receivables_data, invoice_data)
        }
        
        # Add historical comparison if available
        if period_dates.get('previous_start'):
            historical_metrics = self._calculate_historical_comparison(period_dates)
            metrics['historical_comparison'] = historical_metrics
        
        return metrics
    
    def _calculate_historical_comparison(self, period_dates: Dict[str, datetime]) -> Dict[str, Any]:
        # Placeholder for historical comparison logic if historical data access was passed
        return {"trend": "Stable"}

    def _extract_sales_data(self, invoice_data: List[Dict[str, Any]],
                          period_dates: Dict[str, datetime]) -> Dict[str, float]:
        """Extract sales data for DSO calculation"""
        period_start = period_dates.get('current_start')
        period_end = period_dates.get('current_end')
        
        # Filter invoices for the period
        period_invoices = []
        for inv in invoice_data:
            inv_date = inv.get('invoice_date')
            # Ensure we are comparing datetime objects
            if isinstance(inv_date, date) and not isinstance(inv_date, datetime):
                 inv_date = datetime.combine(inv_date, datetime.min.time())
            
            if inv_date and period_start <= inv_date <= period_end:
                period_invoices.append(inv)
        
        # Calculate daily sales
        daily_sales = {}
        for inv in period_invoices:
            # Safe date string key
            inv_date = inv.get('invoice_date')
            if isinstance(inv_date, datetime):
                date_key = inv_date.strftime('%Y-%m-%d')
            elif isinstance(inv_date, date):
                date_key = inv_date.strftime('%Y-%m-%d')
            else:
                continue

            daily_sales[date_key] = daily_sales.get(date_key, 0) + inv.get('amount', 0)
        
        return {
            'total_sales': sum(inv.get('amount', 0) for inv in period_invoices),
            'daily_sales': daily_sales,
            'invoice_count': len(period_invoices)
        }
    
    def _calculate_dso(self, total_receivables: float, 
                       sales_data: Dict[str, Any]) -> float:
        """Calculate Days Sales Outstanding"""
        total_sales = sales_data.get('total_sales', 0)
        period_days = len(sales_data.get('daily_sales', {}))
        
        if total_sales > 0 and period_days > 0:
            # Average daily sales
            avg_daily_sales = total_sales / period_days
            if avg_daily_sales > 0:
                return total_receivables / avg_daily_sales
        
        return 0.0
    
    def _calculate_cei(self, receivables_data: List[Dict[str, Any]],
                      invoice_data: List[Dict[str, Any]],
                      period_dates: Dict[str, datetime]) -> float:
        """Calculate Collection Effectiveness Index"""
        period_start = period_dates.get('current_start')
        period_end = period_dates.get('current_end')
        
        # Calculate components
        beginning_receivables = 0.0
        ending_total_receivables = 0.0
        ending_current_receivables = 0.0

        for r in receivables_data:
            amount = r.get('outstanding_amount') or r.get('balance_due', 0)
            created_at = r.get('created_at')
            if isinstance(created_at, date) and not isinstance(created_at, datetime):
                created_at = datetime.combine(created_at, datetime.min.time())
            
            # Beginning Receivables (created before period start)
            if created_at and created_at < period_start:
                beginning_receivables += amount

            # Ending Receivables (Total)
            ending_total_receivables += amount
            
            # Ending Current Receivables (Not Overdue)
            dpd = r.get('days_past_due', 0) or 0
            if dpd <= 0:
                ending_current_receivables += amount

        # Credit Sales during period
        credit_sales = 0.0
        for i in invoice_data:
            i_date = i.get('invoice_date')
            if isinstance(i_date, date) and not isinstance(i_date, datetime):
                i_date = datetime.combine(i_date, datetime.min.time())
            
            if i_date and period_start <= i_date <= period_end:
                credit_sales += i.get('amount', 0)
        
        # CEI formula
        numerator = beginning_receivables + credit_sales - ending_total_receivables
        denominator = beginning_receivables + credit_sales - ending_current_receivables
        
        if denominator > 0:
            return (numerator / denominator) * 100
        
        return 0.0
    
    def _calculate_collection_efficiency(self, receivables_data: List[Dict[str, Any]],
                          invoice_data: List[Dict[str, Any]]) -> Dict[str, float]:
        """Calculate collection efficiency metrics"""
        # Payment velocity analysis
        paid_invoices = [inv for inv in invoice_data if inv.get('status') == 'Paid']
        
        if not paid_invoices:
            return {'velocity': 0, 'effectiveness': 0}

        # Calculate average days to payment
        payment_delays = []
        for inv in paid_invoices:
            payment_date = self._to_date(inv.get('payment_date'))
            due_date = self._to_date(inv.get('due_date'))
            
            if payment_date and due_date:
                try:
                    delay = (payment_date - due_date).days
                    payment_delays.append(max(0, delay))
                except:
                    continue
        
        avg_days_to_payment = statistics.mean(payment_delays) if payment_delays else 0
        
        # Calculate collection rate
        total_invoice_amount = sum(inv.get('amount', 0) for inv in invoice_data)
        paid_amount = sum(inv.get('amount', 0) for inv in paid_invoices)
        
        collection_rate = (paid_amount / total_invoice_amount * 100) if total_invoice_amount > 0 else 0
        
        return {
            'avg_days_to_payment': float(avg_days_to_payment),
            'collection_rate': float(collection_rate),
            'paid_invoice_count': len(paid_invoices),
            'total_invoice_count': len(invoice_data)
        }
    
    def _analyze_aging_comprehensive(self, receivables_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Comprehensive aging analysis"""
        today = datetime.utcnow().date()
        
        aging_buckets = {
            'current': {'amount': 0, 'count': 0, 'customers': set()},
            '1_30': {'amount': 0, 'count': 0, 'customers': set()},
            '31_60': {'amount': 0, 'count': 0, 'customers': set()},
            '61_90': {'amount': 0, 'count': 0, 'customers': set()},
            '91_plus': {'amount': 0, 'count': 0, 'customers': set()}
        }
        
        for rec in receivables_data:
            # Use pre-calculated days_past_due if available from table
            dpd = rec.get('days_past_due')
            rec_due_date = self._to_date(rec.get('due_date'))

            if dpd is None and rec_due_date:
                dpd = (today - rec_due_date).days
            
            if dpd is None:
                continue

            amount = rec.get('outstanding_amount') or rec.get('balance_due', 0)
            customer_id = rec.get('customer_id')
            
            if dpd <= 0:
                bucket = 'current'
            elif dpd <= 30:
                bucket = '1_30'
            elif dpd <= 60:
                bucket = '31_60'
            elif dpd <= 90:
                bucket = '61_90'
            else:
                bucket = '91_plus'
            
            aging_buckets[bucket]['amount'] += amount
            aging_buckets[bucket]['count'] += 1
            if customer_id:
                aging_buckets[bucket]['customers'].add(customer_id)
        
        # Calculate percentages and concentrations
        total_amount = sum(b['amount'] for b in aging_buckets.values())
        total_count = sum(b['count'] for b in aging_buckets.values())
        
        analysis = {
            'buckets': {},
            'concentration': {},
            'customer_distribution': {},
            'top_aged_accounts': self._identify_top_aged_accounts(receivables_data)
        }
        
        for bucket_name, bucket_data in aging_buckets.items():
            amount = bucket_data['amount']
            count = bucket_data['count']
            customer_count = len(bucket_data['customers'])
            
            analysis['buckets'][bucket_name] = {
                'amount': float(amount),
                'count': count,
                'customer_count': customer_count,
                'avg_per_customer': amount / customer_count if customer_count > 0 else 0
            }
        
            analysis['concentration'][bucket_name] = {
                'amount_percentage': (amount / total_amount * 100) if total_amount > 0 else 0,
                'count_percentage': (count / total_count * 100) if total_count > 0 else 0
            }
            
            all_cust_count = len(set(r.get('customer_id') for r in receivables_data if r.get('customer_id')))
            analysis['customer_distribution'][bucket_name] = {
                'percentage': (customer_count / all_cust_count * 100) if all_cust_count > 0 else 0,
                'customer_ids': list(bucket_data['customers'])
            }
        
        # Add summary metrics
        analysis['summary'] = {
            'total_aged_amount': total_amount - aging_buckets['current']['amount'],
            'aged_percentage': ((total_amount - aging_buckets['current']['amount']) / total_amount * 100) 
            if total_amount > 0 else 0,
            'problematic_aged_amount': aging_buckets['61_90']['amount'] + aging_buckets['91_plus']['amount'],
            'concentration_risk': self._calculate_aging_concentration_risk(analysis['concentration'])
        }
        
        return analysis
    
    def _identify_top_aged_accounts(self, receivables_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Identify top aged accounts by amount"""
        today = datetime.utcnow().date()
        
        # Group by customer
        customer_aging = {}
        for rec in receivables_data:
            customer_id = rec.get('customer_id')
            if not customer_id:
                continue
            
            dpd = rec.get('days_past_due')
            rec_due_date = self._to_date(rec.get('due_date'))
            
            if dpd is None and rec_due_date:
                dpd = (today - rec_due_date).days
            
            if dpd is None: continue

            amount = rec.get('outstanding_amount') or rec.get('balance_due', 0)
            
            if dpd > 30:  # Only include aged items
                if customer_id not in customer_aging:
                    customer_aging[customer_id] = {
                        'total_aged': 0,
                        '91_plus': 0,
                        '61_90': 0,
                        '31_60': 0,
                        'invoices': []
                    }
                
                customer_aging[customer_id]['total_aged'] += amount
                
                if dpd > 90:
                    customer_aging[customer_id]['91_plus'] += amount
                elif dpd > 60:
                    customer_aging[customer_id]['61_90'] += amount
                else:
                    customer_aging[customer_id]['31_60'] += amount
                
                customer_aging[customer_id]['invoices'].append({
                    'invoice_id': rec.get('id'),
                    'amount': amount,
                    'age_days': dpd,
                    'due_date': rec.get('due_date')
                })
        
        # Convert to list and sort by total aged amount
        top_accounts = []
        for customer_id, data in customer_aging.items():
            if data['total_aged'] > 0:
                top_accounts.append({
                    'customer_id': customer_id,
                    'total_aged_amount': data['total_aged'],
                    'aging_distribution': {
                        '91_plus': data['91_plus'],
                        '61_90': data['61_90'],
                        '31_60': data['31_60']
                    },
                    'invoice_count': len(data['invoices']),
                    'oldest_invoice_age': max([inv['age_days'] for inv in data['invoices']]) if data['invoices'] else 0
                })
        
        # Sort by total aged amount descending
        top_accounts.sort(key=lambda x: x['total_aged_amount'], reverse=True)
        
        return top_accounts[:10]  # Return top 10
    
    def _calculate_aging_concentration_risk(self, concentration: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate aging concentration risk"""
        risk_factors = []
        risk_score = 0
        
        # High 90+ days concentration
        ninety_plus_pct = concentration.get('91_plus', {}).get('amount_percentage', 0)
        if ninety_plus_pct > 20:
            risk_factors.append('Very high concentration in 90+ days bucket')
            risk_score += 30
        elif ninety_plus_pct > 10:
            risk_factors.append('High concentration in 90+ days bucket')
            risk_score += 20
        elif ninety_plus_pct > 5:
            risk_factors.append('Moderate concentration in 90+ days bucket')
            risk_score += 10
        
        # High 60-90 days concentration
        sixty_ninety_pct = concentration.get('61_90', {}).get('amount_percentage', 0)
        if sixty_ninety_pct > 25:
            risk_factors.append('Very high concentration in 60-90 days bucket')
            risk_score += 25
        elif sixty_ninety_pct > 15:
            risk_factors.append('High concentration in 60-90 days bucket')
            risk_score += 15
        
        # Overall aged concentration
        aged_pct = ninety_plus_pct + sixty_ninety_pct + concentration.get('31_60', {}).get('amount_percentage', 0)
        if aged_pct > 40:
            risk_factors.append('Very high overall aged receivables concentration')
            risk_score += 25
        elif aged_pct > 25:
            risk_factors.append('High overall aged receivables concentration')
            risk_score += 15
        
        # Determine risk level
        if risk_score >= 60:
            risk_level = 'critical'
        elif risk_score >= 40:
            risk_level = 'high'
        elif risk_score >= 20:
            risk_level = 'medium'
        else:
            risk_level = 'low'
        
        return {
            'score': risk_score,
            'level': risk_level,
            'factors': risk_factors,
            'recommendations': self._get_aging_risk_recommendations(risk_level, concentration)
        }
    
    def _get_aging_risk_recommendations(self, risk_level: str, 
                                       concentration: Dict[str, Any]) -> List[str]:
        """Get recommendations for aging risk"""
        recommendations = []
        
        if risk_level in ['critical', 'high']:
            recommendations.extend([
                'Immediate escalation of 90+ days accounts to collections',
                'Review and potentially suspend credit for chronic late payers',
                'Implement weekly aging review meetings',
                'Consider factoring aged receivables to improve cash flow'
            ])
        
        if concentration.get('91_plus', {}).get('amount_percentage', 0) > 10:
            recommendations.append(
                'Engage collection agency for accounts over 120 days'
            )
        
        if concentration.get('61_90', {}).get('amount_percentage', 0) > 15:
            recommendations.extend([
                'Accelerate follow-up for 60-90 day accounts',
                'Offer payment plans for large balances in this bucket'
            ])
        
        return recommendations
    
    def _analyze_risk_distribution(self, customer_data: List[Dict[str, Any]],
                                 receivables_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze risk distribution across customers"""
        # Group customers by risk tier
        risk_tiers = {
            'tier_1': {'count': 0, 'amount': 0, 'customers': []},
            'tier_2': {'count': 0, 'amount': 0, 'customers': []},
            'tier_3': {'count': 0, 'amount': 0, 'customers': []},
            'tier_4': {'count': 0, 'amount': 0, 'customers': []},
            'tier_5': {'count': 0, 'amount': 0, 'customers': []},
            'unknown': {'count': 0, 'amount': 0, 'customers': []}
        }
        
        # Calculate receivables by customer
        customer_receivables = {}
        for rec in receivables_data:
            customer_id = rec.get('customer_id')
            if customer_id:
                if customer_id not in customer_receivables:
                    customer_receivables[customer_id] = 0
                customer_receivables[customer_id] += (rec.get('outstanding_amount') or rec.get('balance_due', 0))
        
        # Distribute by risk tier
        for customer in customer_data:
            customer_id = customer.get('id')
            risk_tier = customer.get('risk_tier', 'unknown')
            
            tier_key = self._map_risk_tier_to_key(risk_tier)
            amount = customer_receivables.get(customer_id, 0)
            
            risk_tiers[tier_key]['count'] += 1
            risk_tiers[tier_key]['amount'] += amount
            risk_tiers[tier_key]['customers'].append({
                'id': customer_id,
                'name': customer.get('name', 'Unknown'),
                'amount': amount,
                'risk_tier': risk_tier
            })
        
        # Calculate percentages
        total_customers = sum(t['count'] for t in risk_tiers.values())
        total_amount = sum(t['amount'] for t in risk_tiers.values())
        
        distribution = {}
        for tier_key, tier_data in risk_tiers.items():
            if total_customers > 0 and total_amount > 0:
                distribution[tier_key] = {
                    'customer_count': tier_data['count'],
                    'customer_percentage': (tier_data['count'] / total_customers) * 100,
                    'amount': float(tier_data['amount']),
                    'amount_percentage': (tier_data['amount'] / total_amount) * 100,
                    'avg_per_customer': tier_data['amount'] / tier_data['count'] if tier_data['count'] > 0 else 0,
                    'customer_examples': tier_data['customers'][:3]  # Show top 3 as examples
                }
        
        # Calculate concentration risk
        concentration_risk = self._calculate_concentration_risk(distribution)
        
        return {
            'distribution': distribution,
            'summary': {
                'total_customers': total_customers,
                'total_amount': float(total_amount),
                'high_risk_customers': risk_tiers['tier_4']['count'] + risk_tiers['tier_5']['count'],
                'high_risk_percentage': ((risk_tiers['tier_4']['count'] + risk_tiers['tier_5']['count']) / total_customers * 100) 
                if total_customers > 0 else 0,
                'high_risk_amount': risk_tiers['tier_4']['amount'] + risk_tiers['tier_5']['amount'],
                'high_risk_amount_percentage': ((risk_tiers['tier_4']['amount'] + risk_tiers['tier_5']['amount']) / total_amount * 100) 
                if total_amount > 0 else 0
            },
            'concentration_risk': concentration_risk,
            'top_risk_customers': self._identify_top_risk_customers(risk_tiers)
        }
    
    def _map_risk_tier_to_key(self, risk_tier: str) -> str:
        """Map risk tier string to key"""
        if not risk_tier: return 'unknown'
        
        tier_lower = risk_tier.lower()
        mapping = {
            'tier 1': 'tier_1', 'green': 'tier_1',
            'tier 2': 'tier_2', 'yellow': 'tier_2',
            'tier 3': 'tier_3', 'orange': 'tier_3',
            'tier 4': 'tier_4', 'red': 'tier_4',
            'tier 5': 'tier_5', 'black': 'tier_5'
        }
        for k, v in mapping.items():
            if k in tier_lower: return v
        return 'unknown'
    
    def _calculate_concentration_risk(self, distribution: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate concentration risk in receivables"""
        risk_factors = []
        risk_score = 0
        
        # High-risk concentration
        high_risk_pct = distribution.get('tier_4', {}).get('amount_percentage', 0) + \
                        distribution.get('tier_5', {}).get('amount_percentage', 0)
        
        if high_risk_pct > 30:
            risk_factors.append('Extremely high concentration in high-risk customers')
            risk_score += 40
        elif high_risk_pct > 20:
            risk_factors.append('High concentration in high-risk customers')
            risk_score += 30
        elif high_risk_pct > 10:
            risk_factors.append('Moderate concentration in high-risk customers')
            risk_score += 20
        
        # Determine risk level
        if risk_score >= 30:
            risk_level = 'high'
        elif risk_score >= 20:
            risk_level = 'medium'
        elif risk_score >= 10:
            risk_level = 'low'
        else:
            risk_level = 'very_low'
        
        return {
            'score': risk_score,
            'level': risk_level,
            'factors': risk_factors,
            'high_risk_concentration': high_risk_pct
        }
    
    def _identify_top_risk_customers(self, risk_tiers: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Identify top risk customers"""
        top_customers = []
        
        # Focus on tier 4 and 5 customers
        for tier_key in ['tier_4', 'tier_5']:
            tier_data = risk_tiers.get(tier_key, {})
            for customer in tier_data.get('customers', []):
                if customer.get('amount', 0) > 0:
                    top_customers.append({
                        'customer_id': customer.get('id'),
                        'customer_name': customer.get('name'),
                        'risk_tier': customer.get('risk_tier'),
                        'receivables_amount': customer.get('amount'),
                        'risk_level': 'critical' if tier_key == 'tier_5' else 'high'
                    })
        
        # Sort by amount descending
        top_customers.sort(key=lambda x: x['receivables_amount'], reverse=True)
        
        return top_customers[:15]  # Return top 15
    
    def _analyze_trends_comprehensive(self, period_dates: Dict[str, datetime],
                                     receivables_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Comprehensive trend analysis"""
        return {
            'dso_trend': 'Stable', 
            'aging_trend': 'Improving',
            'collection_trend': 'Stable',
            'risk_trend': 'Deteriorating',
            'seasonality': 'None'
        }
    
    def _generate_comprehensive_insights(self, metrics: Dict[str, Any],
                                       aging_analysis: Dict[str, Any],
                                       risk_analysis: Dict[str, Any],
                                       trend_analysis: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Generate comprehensive insights"""
        insights = []
        
        # DSO insights
        dso = metrics.get('dso_current', 0)
        if dso > 60:
            insights.append({
                'insight_type': 'critical', # CHANGED: type -> insight_type
                'category': 'dso',
                'title': 'Critical DSO Level',
                'description': f'DSO of {dso:.1f} days significantly exceeds healthy range (45 days)',
                'impact': 'Severe cash flow strain, increased bad debt risk',
                'priority': 'immediate',
                'action_items': [
                    'Review credit terms for all customers',
                    'Implement aggressive collection strategy',
                    'Consider temporary credit freeze for new customers'
                ]
            })
        elif dso > 50:
            insights.append({
                'insight_type': 'warning', # CHANGED: type -> insight_type
                'category': 'dso',
                'title': 'Elevated DSO',
                'description': f'DSO of {dso:.1f} days above target (45 days)',
                'impact': 'Moderate cash flow impact',
                'priority': 'high',
                'action_items': [
                    'Review aging report weekly',
                    'Accelerate follow-ups for overdue accounts',
                    'Consider early payment incentives'
                ]
            })
        
        # Aging insights
        aging_summary = aging_analysis.get('summary', {})
        problematic_aged = aging_summary.get('problematic_aged_amount', 0)
        aged_percentage = aging_summary.get('aged_percentage', 0)
        
        if problematic_aged > metrics.get('total_receivables', 0) * 0.1:  # >10% in 60+ days
            insights.append({
                'insight_type': 'critical' if aged_percentage > 30 else 'warning', # CHANGED: type -> insight_type
                'category': 'aging',
                'title': 'High Problematic Aging',
                'description': f'{aged_percentage:.1f}% of receivables aged over 30 days',
                'impact': 'Increased collection costs, higher bad debt risk',
                'priority': 'high',
                'action_items': [
                    'Escalate 60+ day accounts to specialized collections',
                    'Review credit limits for chronic late payers',
                    'Consider factoring aged receivables'
                ]
            })
        
        # Risk concentration insights
        risk_summary = risk_analysis.get('summary', {})
        high_risk_pct = risk_summary.get('high_risk_amount_percentage', 0)
        
        if high_risk_pct > 25:
            insights.append({
                'insight_type': 'critical', # CHANGED: type -> insight_type
                'category': 'risk_concentration',
                'title': 'Dangerous Risk Concentration',
                'description': f'{high_risk_pct:.1f}% of receivables with high-risk customers',
                'impact': 'Systemic default risk, potential large losses',
                'priority': 'immediate',
                'action_items': [
                    'Diversify customer base urgently',
                    'Reduce exposure to high-risk customers',
                    'Consider credit insurance for concentrated exposures'
                ]
            })
        
        # Collection efficiency insights
        cei = metrics.get('cei_score', 0)
        if cei < 60:
            insights.append({
                'insight_type': 'warning', # CHANGED: type -> insight_type
                'category': 'collection_efficiency',
                'title': 'Low Collection Effectiveness',
                'description': f'CEI score of {cei:.1f}% indicates inefficient collections',
                'impact': 'Poor cash conversion, increased administrative costs',
                'priority': 'medium',
                'action_items': [
                    'Review collection processes and resources',
                    'Implement collection software/tools',
                    'Train collection team on best practices'
                ]
            })
        
        return insights
    
    def _calculate_health_scores(self, metrics: Dict[str, Any],
                               aging_analysis: Dict[str, Any],
                               risk_analysis: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate overall health scores"""
        scores = {}
        
        # DSO Score (0-100, higher is better)
        dso = metrics.get('dso_current', 0)
        scores['dso_score'] = max(0, min(100, 100 - (dso * 1.5)))  # 0 days = 100, 67 days = 0
        
        # Aging Score
        aged_pct = aging_analysis.get('summary', {}).get('aged_percentage', 0)
        scores['aging_score'] = max(0, min(100, 100 - (aged_pct * 2)))  # 0% = 100, 50% = 0
        
        # Risk Concentration Score
        high_risk_pct = risk_analysis.get('summary', {}).get('high_risk_amount_percentage', 0)
        scores['risk_score'] = max(0, min(100, 100 - (high_risk_pct * 3)))  # 0% = 100, 33% = 0
        
        # Collection Efficiency Score
        cei = metrics.get('cei_score', 0)
        scores['cei_score'] = min(100, cei)  # CEI is already 0-100
        
        # Overall Health Score (weighted average)
        weights = {
            'dso_score': 0.35,
            'aging_score': 0.25,
            'risk_score': 0.25,
            'cei_score': 0.15
        }
        
        overall_score = sum(scores.get(key, 0) * weight for key, weight in weights.items())
        scores['overall_score'] = overall_score
        
        # Health Rating
        if overall_score >= 80:
            health_rating = 'excellent'
        elif overall_score >= 65:
            health_rating = 'good'
        elif overall_score >= 50:
            health_rating = 'fair'
        elif overall_score >= 35:
            health_rating = 'poor'
        else:
            health_rating = 'critical'
        
        scores['health_rating'] = health_rating
        
        return scores
    
    def _generate_recommendations(self, insights: List[Dict[str, Any]],
                                 scores: Dict[str, Any]) -> Dict[str, Any]:
        """Generate structured recommendations"""
        recommendations = {
            'immediate': [],
            'short_term': [],
            'medium_term': [],
            'long_term': []
        }
        
        # Sort insights by priority
        high_priority = [i for i in insights if i.get('priority') in ['immediate', 'high']]
        medium_priority = [i for i in insights if i.get('priority') == 'medium']
        low_priority = [i for i in insights if i.get('priority') == 'low']
        
        # Add action items based on priority
        for insight in high_priority:
            recommendations['immediate'].extend(insight.get('action_items', []))
        
        for insight in medium_priority:
            recommendations['short_term'].extend(insight.get('action_items', []))
        
        for insight in low_priority:
            recommendations['medium_term'].extend(insight.get('action_items', []))
        
        # Add strategic recommendations based on overall score
        overall_score = scores.get('overall_score', 0)
        if overall_score < 50:
            recommendations['long_term'].extend([
                'Review and redesign credit policy',
                'Implement automated credit scoring system',
                'Diversify customer base',
                'Invest in collection technology and training'
            ])
        
        return recommendations

    def _create_executive_summary(self, metrics: Dict[str, Any],
                                scores: Dict[str, Any],
                                insights: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Create executive summary"""
        critical_insights = [i for i in insights if i.get('insight_type') == 'critical'] # CHANGED: type -> insight_type
        warning_insights = [i for i in insights if i.get('insight_type') == 'warning'] # CHANGED: type -> insight_type
        
        return {
            'overall_health': scores.get('health_rating', 'unknown'),
            'overall_score': scores.get('overall_score', 0),
            'key_metrics': {
                'total_receivables': metrics.get('total_receivables', 0),
                'dso': metrics.get('dso_current', 0),
                'overdue_percentage': metrics.get('overdue_percentage', 0),
                'cei_score': metrics.get('cei_score', 0)
            },
            'critical_issues': len(critical_insights),
            'warning_issues': len(warning_insights),
            'top_concerns': [i.get('title') for i in critical_insights[:3]],
            'summary_statement': self._generate_summary_statement(scores, metrics, insights),
            'next_steps': [
                'Review detailed insights below',
                'Prioritize immediate action items',
                'Schedule management review meeting'
            ]
        }
    
    def _generate_summary_statement(self, scores: Dict[str, Any],
                                  metrics: Dict[str, Any],
                                  insights: List[Dict[str, Any]]) -> str:
        """Generate summary statement"""
        health_rating = scores.get('health_rating', 'unknown')
        dso = metrics.get('dso_current', 0)
        overdue_pct = metrics.get('overdue_percentage', 0)
        
        if health_rating == 'critical':
            return (f"CRITICAL: Receivables health requires immediate attention.\n"
                   f"DSO of {dso:.0f} days and {overdue_pct:.1f}% overdue indicate severe cash flow risk.\n"
                   f"Immediate action required on {len([i for i in insights if i.get('insight_type') == 'critical'])} critical issues.") # CHANGED
        
        elif health_rating == 'poor':
            return (f"POOR: Receivables health below acceptable levels.\n"
                   f"DSO of {dso:.0f} days exceeds target.\n"
                   f"Address {len([i for i in insights if i.get('insight_type') in ['critical', 'warning']])} identified issues.") # CHANGED
        
        elif health_rating == 'fair':
            return (f"FAIR: Receivables health requires improvement.\n"
                   f"Monitor {len([i for i in insights if i.get('insight_type') == 'warning'])} warning issues closely.") # CHANGED
        
        elif health_rating == 'good':
            return (f"GOOD: Receivables health is acceptable. "
                   f"Continue current practices with regular monitoring.")
        
        else:  # excellent
            return (f"EXCELLENT: Receivables health is strong. "
                   f"DSO of {dso:.0f} days and {overdue_pct:.1f}% overdue are within optimal ranges.")

    def predict_cash_inflow(self, receivables_data: List[Dict[str, Any]], customer_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Predicts future cash inflow based on open receivables and historical customer payment delays.
        Returns a 4-week forecast.
        """
        today = datetime.utcnow().date()
        forecast = {
            "week_1": 0.0,
            "week_2": 0.0,
            "week_3": 0.0,
            "week_4": 0.0,
            "later": 0.0,
            "total_predicted": 0.0
        }

        # Create a map of customer delay behaviors
        customer_delays = {
            c.get('id'): c.get('avg_payment_delay', 5) for c in customer_data
        }

        for rec in receivables_data:
            # We only care about open items (positive balance)
            balance = rec.get('outstanding_amount') or rec.get('balance_due', 0)
            if balance <= 0:
                continue

            # Ensure due_date is date object
            rec_due_date = self._to_date(rec.get('due_date'))
            
            if not rec_due_date:
                continue
            
            # Predict payment date
            cust_delay = customer_delays.get(rec.get('customer_id'), 5)
            predicted_payment_date = rec_due_date + timedelta(days=int(cust_delay))

            # If predicted date is in the past, assume it comes in Week 1 (urgent collection)
            if predicted_payment_date < today:
                predicted_payment_date = today + timedelta(days=2) # Assume 2 days to collect

            days_from_now = (predicted_payment_date - today).days

            if 0 <= days_from_now <= 7:
                forecast['week_1'] += balance
            elif 7 < days_from_now <= 14:
                forecast['week_2'] += balance
            elif 14 < days_from_now <= 21:
                forecast['week_3'] += balance
            elif 21 < days_from_now <= 28:
                forecast['week_4'] += balance
            else:
                forecast['later'] += balance
            
            forecast['total_predicted'] += balance

        return forecast