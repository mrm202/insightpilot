## services/payment_pattern_analyzer.py
"""
Payment Pattern Analysis Engine
"""
import numpy as np
from typing import List, Dict, Any, Optional, Tuple, Counter
from datetime import datetime, timedelta, date
import statistics
from scipy import stats
import pandas as pd
import math

class PaymentPatternAnalyzer:
    """
    Advanced payment pattern analysis engine
    """
    
    def __init__(self):
        self.pattern_definitions = {
            'excellent': {
                'avg_delay_max': 7,
                'on_time_min': 90,
                'consistency_min': 80,
                'volatility_max': 20
            },
            'good': {
                'avg_delay_max': 15,
                'on_time_min': 75,
                'consistency_min': 70,
                'volatility_max': 30
            },
            'fair': {
                'avg_delay_max': 30,
                'on_time_min': 60,
                'consistency_min': 60,
                'volatility_max': 40
            },
            'poor': {
                'avg_delay_max': float('inf'),
                'on_time_min': 0,
                'consistency_min': 0,
                'volatility_max': float('inf')
            }
        }
    
    def analyze_pattern(self, invoices: List[Dict[str, Any]], 
                        period_days: int = 90) -> Dict[str, Any]:
        """
        Analyze payment pattern from invoice data
        """
        # Calculate basic metrics
        metrics = self._calculate_basic_metrics(invoices, period_days)
        
        # Analyze trends
        trends = self._analyze_trends(invoices)
        
        # Detect seasonality
        seasonality = self._detect_seasonality(invoices)
        
        # Calculate volatility
        volatility = self._calculate_volatility(invoices)

        # NEW: Analyze Timing Preferences (Day of Week / Day of Month)
        timing_preferences = self._analyze_timing_preferences(invoices)
        
        # Categorize pattern
        category = self._categorize_pattern(metrics, trends, volatility)
        
        # Generate insights
        insights = self._generate_insights(metrics, trends, seasonality, category)
        
        # Create forecast
        forecast = self._create_forecast(invoices, metrics, trends, timing_preferences)
        
        return {
            'category': category,
            'metrics': metrics,
            'trends': trends,
            'seasonality': seasonality,
            'volatility': volatility,
            'timing_preferences': timing_preferences,
            'insights': insights,
            'forecast': forecast,
            'recommendations': self._generate_recommendations(category, insights)
        }
    
    def _calculate_basic_metrics(self, invoices: List[Dict[str, Any]], 
                           period_days: int) -> Dict[str, Any]:
        """Calculate basic payment metrics"""
        paid_invoices = [inv for inv in invoices if inv.get('status') == 'Paid']
        overdue_invoices = [inv for inv in invoices if inv.get('days_overdue', 0) > 0]
        
        # Calculate payment delays
        payment_delays = []
        for inv in paid_invoices:
            if inv.get('payment_date') and inv.get('due_date'):
                try:
                    if isinstance(inv['payment_date'], str):
                        payment_date = datetime.fromisoformat(inv['payment_date'].replace('Z', '+00:00')).date()
                    else:
                        payment_date = inv['payment_date']
                    
                    if isinstance(inv['due_date'], str):
                        due_date = datetime.fromisoformat(inv['due_date'].replace('Z', '+00:00')).date()
                    else:
                        due_date = inv['due_date']
                    
                    delay = (payment_date - due_date).days
                    payment_delays.append(max(0, delay))
                except:
                    continue
        
        # Basic counts
        metrics = {
            'period_days': period_days,
            'total_invoices': len(invoices),
            'total_amount': sum(inv.get('amount', 0) for inv in invoices),
            'paid_invoices': len(paid_invoices),
            'paid_amount': sum(inv.get('amount', 0) for inv in paid_invoices),
            'overdue_invoices': len(overdue_invoices),
            'overdue_amount': sum(inv.get('balance_due', 0) for inv in overdue_invoices)
        }
        
        # Advanced metrics
        if payment_delays:
            metrics.update({
                'avg_payment_delay': statistics.mean(payment_delays),
                'median_payment_delay': statistics.median(payment_delays),
                'std_payment_delay': statistics.stdev(payment_delays) if len(payment_delays) > 1 else 0,
                'min_payment_delay': min(payment_delays),
                'max_payment_delay': max(payment_delays),
                'on_time_percentage': (sum(1 for d in payment_delays if d <= 7) / len(payment_delays)) * 100,
                'consistency_score': self._calculate_consistency_score(payment_delays)
            })
        else:
            metrics.update({
                'avg_payment_delay': 0,
                'median_payment_delay': 0,
                'std_payment_delay': 0,
                'min_payment_delay': 0,
                'max_payment_delay': 0,
                'on_time_percentage': 0,
                'consistency_score': 50
            })
        
        # Calculate additional ratios
        if metrics['total_invoices'] > 0:
            metrics['paid_percentage'] = (metrics['paid_invoices'] / metrics['total_invoices']) * 100
            metrics['overdue_percentage'] = (metrics['overdue_invoices'] / metrics['total_invoices']) * 100
        
        if metrics['total_amount'] > 0:
            metrics['paid_amount_percentage'] = (metrics['paid_amount'] / metrics['total_amount']) * 100
            metrics['overdue_amount_percentage'] = (metrics['overdue_amount'] / metrics['total_amount']) * 100
        
        return metrics
    
    def _calculate_consistency_score(self, delays: List[int]) -> float:
        """Calculate payment consistency score (0-100)"""
        if len(delays) < 2:
            return 50.0
        
        cv = statistics.stdev(delays) / statistics.mean(delays) if statistics.mean(delays) > 0 else 1
        
        # Convert coefficient of variation to 0-100 score
        # Lower CV = higher consistency
        if cv == 0:
            return 100.0
        elif cv <= 0.2:
            return 90.0
        elif cv <= 0.4:
            return 75.0
        elif cv <= 0.6:
            return 60.0
        elif cv <= 0.8:
            return 45.0
        elif cv <= 1.0:
            return 30.0
        else:
            return 15.0
    
    def _analyze_trends(self, invoices: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze payment trend over time"""
        if len(invoices) < 3:
            return {'trend': 'insufficient_data', 'slope': 0, 'r_squared': 0}
        
        # Sort by date
        sorted_invoices = sorted(invoices, key=lambda x: x.get('invoice_date', datetime.min))
        
        # Calculate monthly averages
        monthly_data = {}
        for inv in sorted_invoices:
            date_key = inv.get('invoice_date')
            if isinstance(date_key, str):
                date_key = datetime.fromisoformat(date_key.replace('Z', '+00:00'))
            
            month_key = date_key.strftime('%Y-%m')
            delay = self._calculate_delay_for_invoice(inv)
            
            if month_key not in monthly_data:
                monthly_data[month_key] = []
            monthly_data[month_key].append(delay)
        
        # Calculate monthly averages
        months = sorted(monthly_data.keys())
        if len(months) < 2:
            return {'trend': 'insufficient_data', 'slope': 0, 'r_squared': 0}
        
        monthly_avgs = [statistics.mean(monthly_data[m]) for m in months]
        
        # Calculate linear trend
        x = np.arange(len(months))
        y = np.array(monthly_avgs)
        
        if len(y) > 1:
            slope, intercept, r_value, p_value, std_err = stats.linregress(x, y)
            r_squared = r_value ** 2
            
            # Determine trend direction
            if slope < -1:
                trend = 'improving_rapidly'
            elif slope < -0.5:
                trend = 'improving'
            elif slope < 0:
                trend = 'slightly_improving'
            elif slope == 0:
                trend = 'stable'
            elif slope <= 0.5:
                trend = 'slightly_deteriorating'
            elif slope <= 1:
                trend = 'deteriorating'
            else:
                trend = 'deteriorating_rapidly'
        else:
            slope = 0
            r_squared = 0
            trend = 'insufficient_data'
        
        return {
            'trend': trend,
            'slope': float(slope),
            'r_squared': float(r_squared),
            'monthly_averages': {m: float(avg) for m, avg in zip(months, monthly_avgs)},
            'data_points': len(months)
        }
    
    def _calculate_delay_for_invoice(self, invoice: Dict[str, Any]) -> int:
        """Calculate delay for a single invoice"""
        if invoice.get('status') != 'Paid':
            return 0
        
        try:
            if invoice.get('payment_date') and invoice.get('due_date'):
                if isinstance(invoice['payment_date'], str):
                    payment_date = datetime.fromisoformat(invoice['payment_date'].replace('Z', '+00:00')).date()
                else:
                    payment_date = invoice['payment_date']
                
                if isinstance(invoice['due_date'], str):
                    due_date = datetime.fromisoformat(invoice['due_date'].replace('Z', '+00:00')).date()
                else:
                    due_date = invoice['due_date']
                
                return max(0, (payment_date - due_date).days)
        except:
            pass
        
        return 0

    def _analyze_timing_preferences(self, invoices: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Identify specific days of week or days of month when customer prefers to pay.
        Useful for forecasting exact cash landing dates.
        """
        paid_invoices = [inv for inv in invoices if inv.get('status') == 'Paid' and inv.get('payment_date')]
        
        if not paid_invoices:
            return {"day_of_week": {}, "day_of_month": {}, "batching_detected": False}

        days_of_week = [] # 0=Monday, 6=Sunday
        days_of_month = []

        for inv in paid_invoices:
            pd = inv['payment_date']
            if isinstance(pd, str):
                pd = datetime.fromisoformat(pd.replace('Z', '+00:00')).date()
            
            days_of_week.append(pd.weekday())
            days_of_month.append(pd.day)

        # 1. Day of Week Analysis
        dow_counts = Counter(days_of_week)
        total_inv = len(days_of_week)
        dow_preference = {k: v/total_inv for k, v in dow_counts.items()}
        preferred_dow = max(dow_preference, key=dow_preference.get) if dow_preference else None
        
        # 2. Day of Month Analysis
        dom_counts = Counter(days_of_month)
        dom_preference = {k: v/total_inv for k, v in dom_counts.items()}
        preferred_dom = max(dom_preference, key=dom_preference.get) if dom_preference else None

        # 3. Batching Detection (Do they pay multiple invoices on the same day?)
        payment_dates = [
            datetime.fromisoformat(inv['payment_date'].replace('Z', '+00:00')).date() 
            if isinstance(inv['payment_date'], str) else inv['payment_date'] 
            for inv in paid_invoices
        ]
        unique_dates = len(set(payment_dates))
        batching_ratio = total_inv / unique_dates if unique_dates > 0 else 1.0
        is_batching = batching_ratio > 1.5

        # Calculate next likely batch date
        next_likely_date = None
        if preferred_dow is not None:
             today = date.today()
             days_ahead = (preferred_dow - today.weekday() + 7) % 7
             if days_ahead == 0: days_ahead = 7
             next_likely_date = (today + timedelta(days=days_ahead)).isoformat()

        return {
            "day_of_week_probs": dow_preference,
            "preferred_day_of_week": preferred_dow, # 0-6
            "day_of_month_probs": dom_preference,
            "preferred_day_of_month": preferred_dom,
            "batching_detected": is_batching,
            "avg_invoices_per_batch": float(batching_ratio),
            "next_likely_payment_date": next_likely_date
        }
    
    def _detect_seasonality(self, invoices: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Detect seasonal patterns in payments"""
        if len(invoices) < 12:  # Need at least 12 months of data
            return {'detected': False, 'pattern': None, 'strength': 0}
        
        # Group by month
        monthly_delays = {month: [] for month in range(1, 13)}
        
        for inv in invoices:
            try:
                if inv.get('payment_date'):
                    if isinstance(inv['payment_date'], str):
                        payment_date = datetime.fromisoformat(inv['payment_date'].replace('Z', '+00:00'))
                    else:
                        payment_date = inv['payment_date']
                    
                    month = payment_date.month
                    delay = self._calculate_delay_for_invoice(inv)
                    monthly_delays[month].append(delay)
            except:
                continue
        
        # Calculate monthly averages
        monthly_avgs = {}
        for month in range(1, 13):
            delays = monthly_delays[month]
            if delays:
                monthly_avgs[month] = statistics.mean(delays)
        
        if len(monthly_avgs) < 6:
            return {'detected': False, 'pattern': None, 'strength': 0}
        
        # Calculate seasonality strength (coefficient of variation of monthly averages)
        avg_values = list(monthly_avgs.values())
        overall_avg = statistics.mean(avg_values)
        
        if overall_avg > 0:
            cv = statistics.stdev(avg_values) / overall_avg
            strength = min(1.0, cv * 2)  # Scale to 0-1
        else:
            strength = 0
        
        # Identify pattern
        pattern = None
        if strength > 0.3:  # Strong seasonality
            # Find months with highest/lowest delays
            sorted_months = sorted(monthly_avgs.items(), key=lambda x: x[1])
            worst_months = [m for m, _ in sorted_months[-3:]]
            best_months = [m for m, _ in sorted_months[:3]]
            
            pattern = {
                'worst_months': worst_months,
                'best_months': best_months,
                'seasonal_variation': (max(avg_values) - min(avg_values)) / overall_avg if overall_avg > 0 else 0
            }
        
        return {
            'detected': strength > 0.3,
            'strength': float(strength),
            'pattern': pattern,
            'monthly_averages': monthly_avgs
        }
    
    def _calculate_volatility(self, invoices: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Calculate payment volatility"""
        paid_invoices = [inv for inv in invoices if inv.get('status') == 'Paid']
        
        if len(paid_invoices) < 3:
            return {'score': 50, 'level': 'insufficient_data', 'factors': []}
        
        # Calculate delays
        delays = []
        for inv in paid_invoices:
            delay = self._calculate_delay_for_invoice(inv)
            delays.append(delay)
        
        # Calculate volatility metrics
        cv = statistics.stdev(delays) / statistics.mean(delays) if statistics.mean(delays) > 0 else 1
        
        # Calculate run test for randomness
        try:
            median_delay = statistics.median(delays)
            runs = []
            current_run = delays[0] > median_delay
            
            for delay in delays[1:]:
                above_median = delay > median_delay
                if above_median != current_run:
                    runs.append(1)
                    current_run = above_median
                else:
                    runs.append(0)
            
            total_runs = sum(runs) + 1
            expected_runs = (2 * len(delays) - 1) / 3
            run_volatility = abs(total_runs - expected_runs) / expected_runs
        except:
            run_volatility = 0.5
        
        # Combined volatility score (0-100, higher = more volatile)
        volatility_score = (cv * 0.7 + run_volatility * 0.3) * 100
        
        # Determine volatility level
        if volatility_score < 20:
            level = 'very_low'
        elif volatility_score < 40:
            level = 'low'
        elif volatility_score < 60:
            level = 'moderate'
        elif volatility_score < 80:
            level = 'high'
        else:
            level = 'very_high'
        
        return {
            'score': float(volatility_score),
            'level': level,
            'coefficient_of_variation': float(cv),
            'run_volatility': float(run_volatility),
            'factors': self._identify_volatility_factors(delays)
        }
    
    def _identify_volatility_factors(self, delays: List[int]) -> List[str]:
        """Identify factors contributing to volatility"""
        factors = []
        
        if len(delays) < 3:
            return ['insufficient_data']
        
        # Check for outliers
        q1 = np.percentile(delays, 25)
        q3 = np.percentile(delays, 75)
        iqr = q3 - q1
        
        outliers = [d for d in delays if d < (q1 - 1.5 * iqr) or d > (q3 + 1.5 * iqr)]
        if outliers:
            factors.append(f'{len(outliers)} outlier(s) detected')
        
        # Check for bimodal distribution
        hist, bins = np.histogram(delays, bins='auto')
        peaks = np.where(hist == hist.max())[0]
        if len(peaks) > 1:
            factors.append('bimodal distribution suggests mixed payment behavior')
        
        # Check for trend in volatility
        if len(delays) >= 6:
            first_half = delays[:len(delays)//2]
            second_half = delays[len(delays)//2:]
            
            cv_first = statistics.stdev(first_half) / statistics.mean(first_half) if statistics.mean(first_half) > 0 else 0
            cv_second = statistics.stdev(second_half) / statistics.mean(second_half) if statistics.mean(second_half) > 0 else 0
            
            if abs(cv_second - cv_first) > 0.2:
                direction = 'increasing' if cv_second > cv_first else 'decreasing'
                factors.append(f'volatility {direction} over time')
        
        return factors
    
    def _categorize_pattern(self, metrics: Dict[str, Any], 
                          trends: Dict[str, Any],
                          volatility: Dict[str, Any]) -> str:
        """Categorize payment pattern"""
        # Get metric values
        avg_delay = metrics.get('avg_payment_delay', 0)
        on_time = metrics.get('on_time_percentage', 0)
        consistency = metrics.get('consistency_score', 50)
        volatility_score = volatility.get('score', 50)
        
        # Check each category
        for category, thresholds in self.pattern_definitions.items():
            if (avg_delay <= thresholds['avg_delay_max'] and
                on_time >= thresholds['on_time_min'] and
                consistency >= thresholds['consistency_min'] and
                volatility_score <= thresholds['volatility_max']):
                
                # Adjust based on trend
                trend = trends.get('trend', 'stable')
                if trend in ['deteriorating', 'deteriorating_rapidly']:
                    # Downgrade one level if deteriorating
                    categories = ['excellent', 'good', 'fair', 'poor']
                    current_idx = categories.index(category)
                    if current_idx < len(categories) - 1:
                        return categories[current_idx + 1]
                
                return category
        
        # Default to poor if no category matches
        return 'poor'
    
    def _generate_insights(self, metrics: Dict[str, Any], 
                         trends: Dict[str, Any],
                         seasonality: Dict[str, Any],
                         category: str) -> List[Dict[str, Any]]:
        """Generate insights from analysis"""
        insights = []
        
        # Category insight
        category_insight = {
            'type': 'classification',
            'title': f'Payment Pattern: {category.title()}',
            'description': self._get_category_description(category),
            'priority': 'high' if category in ['poor', 'fair'] else 'medium'
        }
        insights.append(category_insight)
        
        # Trend insight
        trend = trends.get('trend')
        if trend not in ['stable', 'insufficient_data']:
            trend_insight = {
                'type': 'trend',
                'title': f'Trend: {trend.replace("_", " ").title()}',
                'description': self._get_trend_description(trend, trends.get('slope', 0)),
                'priority': 'high' if 'deteriorating' in trend else 'medium'
            }
            insights.append(trend_insight)
        
        # Volatility insight
        volatility_level = metrics.get('std_payment_delay', 0)
        if volatility_level > 10:
            volatility_insight = {
                'type': 'volatility',
                'title': 'High Payment Volatility',
                'description': f'Standard deviation of {volatility_level:.1f} days indicates inconsistent payment behavior',
                'priority': 'medium'
            }
            insights.append(volatility_insight)
        
        # Seasonality insight
        if seasonality.get('detected'):
            seasonality_insight = {
                'type': 'seasonality',
                'title': 'Seasonal Payment Pattern Detected',
                'description': 'Payments show consistent seasonal variation',
                'priority': 'low'
            }
            insights.append(seasonality_insight)
        
        # On-time payment insight
        on_time = metrics.get('on_time_percentage', 0)
        if on_time < 60:
            on_time_insight = {
                'type': 'performance',
                'title': 'Low On-Time Payment Rate',
                'description': f'Only {on_time:.1f}% of payments are on time (within 7 days of due date)',
                'priority': 'high'
            }
            insights.append(on_time_insight)
        
        return insights
    
    def _get_category_description(self, category: str) -> str:
        """Get description for pattern category"""
        descriptions = {
            'excellent': 'Consistent on-time payments with low volatility',
            'good': 'Generally reliable payments with minor delays',
            'fair': 'Moderate payment delays with some inconsistency',
            'poor': 'Frequent late payments with high volatility'
        }
        return descriptions.get(category, 'Unknown pattern')
    
    def _get_trend_description(self, trend: str, slope: float) -> str:
        """Get description for trend"""
        descriptions = {
            'improving_rapidly': f'Payments improving rapidly (slope: {slope:.2f} days/month)',
            'improving': f'Payments showing improvement (slope: {slope:.2f} days/month)',
            'slightly_improving': f'Payments slightly improving (slope: {slope:.2f} days/month)',
            'slightly_deteriorating': f'Payments slightly deteriorating (slope: {slope:.2f} days/month)',
            'deteriorating': f'Payments deteriorating (slope: {slope:.2f} days/month)',
            'deteriorating_rapidly': f'Payments deteriorating rapidly (slope: {slope:.2f} days/month)'
        }
        return descriptions.get(trend, f'Trend: {trend}')
    
    def _create_forecast(self, invoices: List[Dict[str, Any]], 
                        metrics: Dict[str, Any],
                        trends: Dict[str, Any],
                        timing_preferences: Dict[str, Any] = None) -> Dict[str, Any]:
        """Create payment forecast"""
        if len(invoices) < 6:
            return {'available': False, 'reason': 'insufficient_data'}
        
        # Simple linear forecast based on trend
        slope = trends.get('slope', 0)
        current_avg = metrics.get('avg_payment_delay', 0)
        
        forecast_periods = [1, 3, 6]  # 1, 3, 6 months ahead
        
        forecast = {}
        for periods in forecast_periods:
            forecast_delay = max(0, current_avg + (slope * periods))
            
            # Refine using timing preferences if available (e.g. adjust to nearest preferred DoW)
            if timing_preferences and timing_preferences.get('batching_detected'):
                # Simple logic: If they pay on Fridays, move forecast to nearest Friday
                # (Placeholder logic for future enhancement)
                pass 
            
            forecast[f'{periods}_month'] = {
                'predicted_avg_delay': float(forecast_delay),
                'confidence_interval': {
                    'lower': float(max(0, forecast_delay * 0.8)),
                    'upper': float(forecast_delay * 1.2)
                },
                'risk_level': self._assess_forecast_risk(forecast_delay)
            }
        
        return {
            'available': True,
            'current_avg_delay': current_avg,
            'trend_slope': slope,
            'forecast_periods': forecast,
            'methodology': 'linear_regression',
            'assumptions': ['Current trend continues', 'No external shocks']
        }
    
    def _assess_forecast_risk(self, forecast_delay: float) -> str:
        """Assess risk level for forecast"""
        if forecast_delay <= 7:
            return 'low'
        elif forecast_delay <= 15:
            return 'medium_low'
        elif forecast_delay <= 30:
            return 'medium'
        elif forecast_delay <= 45:
            return 'medium_high'
        else:
            return 'high'
    
    def _generate_recommendations(self, category: str, 
                                insights: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Generate recommendations based on analysis"""
        recommendations = []
        
        # Category-based recommendations
        category_recommendations = {
            'excellent': [
                'Maintain current payment terms',
                'Consider offering early payment discounts for cash flow optimization',
                'Regular monitoring sufficient'
            ],
            'good': [
                'Continue current terms with monthly review',
                'Consider gentle payment reminders for delayed invoices',
                'Monitor for any deterioration'
            ],
            'fair': [
                'Review credit terms quarterly',
                'Implement structured payment reminders',
                'Consider reducing credit limit if pattern continues',
                'Schedule payment review meetings'
            ],
            'poor': [
                'Immediate credit review required',
                'Consider reducing or suspending credit facility',
                'Implement strict payment terms',
                'Escalate to collections for overdue invoices',
                'Require prepayment or security for future orders'
            ]
        }
        
        base_recs = category_recommendations.get(category, [])
        for rec in base_recs:
            recommendations.append({
                'type': 'category_based',
                'recommendation': rec,
                'priority': 'high' if category in ['poor', 'fair'] else 'medium'
            })
        
        # Insight-based recommendations
        for insight in insights:
            if insight['type'] == 'trend' and 'deteriorating' in insight['title'].lower():
                recommendations.append({
                    'type': 'trend_based',
                    'recommendation': 'Accelerate review schedule due to deteriorating trend',
                    'priority': 'high'
                })
            
            if insight['type'] == 'volatility':
                recommendations.append({
                    'type': 'volatility_based',
                    'recommendation': 'Implement more frequent payment follow-ups',
                    'priority': 'medium'
                })
        
        return recommendations