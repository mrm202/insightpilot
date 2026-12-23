# credit_control_agent/prompts.py

RISK_ASSESSMENT = """
Analyze the credit risk for the following customer based on comprehensive data.

Customer Profile:
- Name: {customer_name}
- Industry: {industry}
- Tenure: {tenure_months} months
- Total Purchase Value: ${total_purchase_value:,.2f}

Financial Metrics:
- Average Monthly Invoice: ${avg_monthly_invoice:,.2f}
- Maximum Single Invoice: ${max_invoice:,.2f}
- Current Credit Limit: ${current_limit:,.2f}
- Current Utilization: {utilization_percentage:.1f}%

Payment Behavior:
- Payment Pattern: {payment_pattern}
- Average Payment Delay: {avg_delay_days:.1f} days
- On-Time Payment %: {on_time_pct:.1f}%
- Payment Consistency Score: {consistency_score:.0f}/100

External Factors:
- External Rating: {external_rating}
- Industry Risk Score: {industry_risk_score:.0f}/100
- Economic Outlook: {economic_outlook}

Recent Trends:
- Trend Description: {trend_description}
- Seasonality Detected: {seasonality_detected}
- Recent Anomalies: {recent_anomalies}

Task:
1. Calculate a comprehensive Risk Score (0-100, where 100 is safest).
2. Assign an appropriate Risk Tier (Tier 1 Green to Tier 5 Black).
3. Recommend a Credit Limit Adjustment (Current: ${current_limit:,.2f}).
4. Provide detailed reasoning with key risk factors.
5. Suggest specific risk mitigation actions.

Return JSON: {{
   "score": float,
   "tier": string,
   "limit_recommendation": float,
   "reason": string,
   "key_risk_factors": list,
   "mitigation_actions": list,
   "review_frequency_days": int
}}
"""

CREDIT_LIMIT_CALCULATION = """
Calculate the appropriate credit limit for a customer based on the company's accounting policy and comprehensive analysis.
Company Accounting Policy:
{accounting_policy}

Customer Information:
- Customer ID: {customer_id}
- Customer Name: {customer_name}
- Industry: {industry}
- Business Type: {business_type}

Financial Data:
- Annual Revenue: ${annual_revenue:,.2f}
- Average Monthly Purchase: ${avg_monthly_purchase:,.2f}
- Maximum Single Purchase: ${max_purchase:,.2f}
- Current Receivables: ${current_receivables:,.2f}
- Days Sales Outstanding: {dso} days

Payment History:
- Payment Pattern: {payment_pattern}
- Average Payment Delay: {avg_delay_days} days
- On-Time Payment %: {on_time_pct}%
- Number of Late Payments: {late_payments}

External Credit Data:
- Credit Rating: {credit_rating}
- Rating Agency: {rating_agency}
- Industry Risk Score: {industry_risk_score}/100

Business Relationship:
- Customer Tenure: {tenure_months} months
- Relationship Value: {relationship_value}
- Strategic Importance: {strategic_importance}

Risk Assessment:
- Overall Risk Score: {risk_score}/100
- Risk Tier: {risk_tier}
- Concentration Risk: {concentration_risk}%

Calculation Requirements:
1. Apply the company's credit policy formulas
2. Consider industry risk multipliers
3. Adjust for payment behavior patterns
4. Apply relationship-based adjustments
5. Consider economic conditions
6. Ensure compliance with risk thresholds

Return detailed calculation with:
1. Base limit calculation
2. Adjustment factors applied
3. Final recommended limit
4. Approval requirements
5. Terms and conditions

Return JSON: {{
   "customer_id": int,
   "customer_name": string,
   "base_limit_calculation": {{
      "formula": string,
      "components": dict,
      "calculated_value": float
   }},
   "adjustment_factors": [
      {{
            "factor_name": string,
            "factor_value": float,
            "adjustment_type": string,
            "impact": string
      }}
   ],
   "final_recommended_limit": float,
   "confidence_score": float,
   "approval_required": boolean,
   "approval_level": string,
   "recommended_payment_terms": string,
   "review_frequency": string,
   "special_conditions": list,
   "calculation_notes": string
}}
"""

POLICY_DEVELOPMENT = """
Develop a comprehensive credit policy based on company requirements and industry best practices.
Company Information:
- Industry: {industry}
- Company Size: {company_size}
- Annual Revenue: ${annual_revenue:,.2f}
- Average DSO: {avg_dso} days
- Risk Appetite: {risk_appetite}

Current Situation Analysis:
{current_situation}

Business Objectives:
1. Reduce DSO to {target_dso} days
2. Maintain bad debt below {bad_debt_target}%
3. Improve collection efficiency to {cei_target}%
4. Support sales growth of {growth_target}%

Requirements:
1. Credit Approval Process:
   - Application requirements
   - Documentation needed
   - Approval authorities
   - Turnaround times

2. Credit Limit Calculation Methodology:
   - Base formula
   - Industry multipliers
   - Customer tier adjustments
   - Special considerations

3. Risk Tier Definitions:
   - Tier 1 (Green): Criteria and limits
   - Tier 2 (Yellow): Criteria and limits
   - Tier 3 (Orange): Criteria and limits
   - Tier 4 (Red): Criteria and limits
   - Tier 5 (Black): Criteria and limits

4. Payment Terms Policy:
   - Standard terms by risk tier
   - Early payment discounts
   - Late payment penalties
   - Payment method requirements

5. Collection Procedures:
   - Communication escalation matrix
   - Collection timelines
   - Legal action thresholds
   - Bad debt write-off procedures

6. Monitoring & Review:
   - Review frequencies
   - KPI monitoring
   - Policy update process

7. Compliance Requirements:
   - Regulatory compliance
   - Internal controls
   - Audit requirements

Return a complete credit policy document in structured JSON format.
"""

POLICY_CREATION_FROM_DATA = """
Create a credit policy based on the company's historical data analysis and industry best practices.
Historical Data Analysis:
{historical_analysis}

Industry Context:
- Industry: {industry}
- Typical payment terms in industry: {industry_terms}
- Average DSO in industry: {industry_dso} days
- Common risk factors: {industry_risks}

Company Goals:
- Target DSO: {target_dso} days
- Risk tolerance: {risk_tolerance}
- Growth strategy: {growth_strategy}
- Cash flow requirements: {cash_flow_needs}

Customer Segmentation:
{customer_segments}

Create a credit policy that:
1. Aligns with company goals
2. Manages risk effectively
3. Supports business growth
4. Is easy to implement and monitor
5. Includes clear escalation procedures
6. Complies with regulatory requirements

Policy Structure:
1. Policy Objectives & Scope
2. Credit Approval Process
3. Credit Limit Calculation Methodology
4. Risk Tier Definitions & Criteria
5. Payment Terms by Risk Tier
6. Collection Procedures & Escalation Matrix
7. Monitoring, Review & Reporting
8. Roles & Responsibilities
9. Compliance & Controls
10. Policy Review & Update Process

Return the complete policy in structured JSON format.
"""

PAYMENT_PATTERN_ANALYSIS = """
Analyze customer payment patterns comprehensively and provide actionable insights.
Customer Data:
- Customer: {customer_name}
- Industry: {industry}
- Tenure: {tenure_months} months

Payment Metrics (Last {analysis_period} days):
- Total Invoices: {total_invoices}
- Paid Invoices: {paid_invoices}
- Overdue Invoices: {overdue_invoices}
- Average Payment Delay: {avg_payment_delay:.1f} days
- Median Payment Delay: {median_payment_delay:.1f} days
- On-Time Percentage: {on_time_percentage:.1f}%
- Consistency Score: {consistency_score:.0f}/100

Pattern Details:
- Seasonality Detected: {seasonality}
- Trend Direction: {trend}
- Volatility Score: {volatility_score}

Context:
- Industry Payment Norms: {industry_norms}
- Economic Conditions: {economic_conditions}
- Customer Business Health: {business_health}
- Relationship Value: {relationship_value}

Analysis Tasks:
1. Categorize payment pattern (Excellent/Good/Fair/Poor)
2. Identify pattern type (Consistent/Deteriorating/Improving/Volatile)
3. Assess risk level (Low/Medium/High/Critical)
4. Identify root causes of payment behavior
5. Map to credit terms recommendations
6. Provide risk-based approval/denial recommendation

Credit Terms Recommendation Matrix:
- Excellent: Net 30, automatic renewal, high limits
- Good: Net 30, quarterly review, standard limits
- Fair: Net 15, monthly review, reduced limits
- Poor: Prepayment/COD, weekly review, minimal/no credit

Return comprehensive analysis with:
- Pattern categorization and justification
- Risk assessment and scoring
- Root cause analysis
- Credit terms recommendation
- Risk-based approval/denial decision
- Specific actions to improve payment behavior
- Monitoring recommendations
"""

CUSTOMER_CATEGORIZATION = """
Categorize customers based on payment patterns and assign appropriate credit terms.
Customer Payment Data:
{customer_payment_data}

Categorization Criteria:
1. Excellent Category (All must be met):
   - On-time payment % ≥ 95%
   - Average delay ≤ 7 days
   - Consistency score ≥ 90
   - No overdue invoices > 30 days

2. Good Category (All must be met):
   - On-time payment % ≥ 85%
   - Average delay ≤ 15 days
   - Consistency score ≥ 75
   - No overdue invoices > 60 days

3. Fair Category (All must be met):
   - On-time payment % ≥ 70%
   - Average delay ≤ 30 days
   - Consistency score ≥ 60
   - No overdue invoices > 90 days

4. Poor Category (Any one):
   - On-time payment % < 70%
   - Average delay > 30 days
   - Consistency score < 60
   - Overdue invoices > 90 days

Additional Considerations:
- Customer tenure
- Relationship value
- Strategic importance
- Industry payment norms

Recommended Actions by Category:
- Excellent: Maintain current terms, consider limit increase
- Good: Monitor quarterly, maintain current terms
- Fair: Review monthly, consider tighter terms
- Poor: Review weekly, tighten terms, consider prepayment

Return categorized customers with:
1. Category assignment
2. Justification
3. Recommended credit terms
4. Review frequency
5. Specific actions
6. Risk score update

Format as JSON array of categorized customers.
"""

FACTORING_EVALUATION = """
Evaluate factoring/bill discounting proposals and provide comprehensive recommendations.
Proposal Details:
- Total Invoice Value: ${total_amount:,.2f}
- Number of Invoices: {invoice_count}
- Average Days to Maturity: {avg_days_to_due} days
- Customer Risk Tier: {risk_tier}

Factoring Terms:
- Provider: {provider_name}
- Advance Rate: {advance_rate}%
- Discount Rate: {discount_rate}% annual
- Processing Fee: {processing_fee}%
- Reserve: {reserve}%
- Recourse: {recourse_type}

Customer Context:
- Customer Importance: {customer_importance}
- Relationship Status: {relationship_status}
- Alternative Financing Options: {alternative_options}

Financial Analysis Requirements:
1. Calculate net proceeds and costs:
   - Advance amount
   - Factoring fees
   - Net cash received
   - Effective cost

2. Compare with alternatives:
   - Cost of capital comparison
   - Cash flow impact analysis
   - ROI calculation

3. Risk Assessment:
   - Customer credit risk
   - Invoice quality assessment
   - Provider risk evaluation
   - Concentration risk

4. Strategic Considerations:
   - Impact on customer relationships
   - Long-term financing strategy
   - Opportunity costs

5. Negotiation Points:
   - Rate optimization
   - Terms improvement
   - Contract clauses

Evaluation Matrix:
- Highly Recommended: Cost < 2%, ROI > 20%, Low risk
- Recommended: Cost 2-4%, ROI 10-20%, Medium risk
- Consider: Cost 4-6%, ROI 5-10%, High risk
- Not Recommended: Cost > 6%, ROI < 5%, Very high risk

Return comprehensive evaluation with:
1. Financial analysis summary
2. Risk assessment
3. Recommendation (Highly Recommended/Recommended/Consider/Not Recommended)
4. Key factors for decision
5. Negotiation points
6. Alternative suggestions
7. Implementation steps if proceeding
"""

RECEIVABLES_HEALTH_REPORT = """
Generate a comprehensive receivables health report with actionable insights.
Period: {period}
Report Date: {report_date}

Key Metrics:
- Total Receivables: ${total_receivables:,.2f}
- Overdue Amount: ${overdue_amount:,.2f}
- Overdue Percentage: {overdue_percentage:.1f}%
- DSO Current: {dso_current:.1f} days
- DSO Target: {dso_target:.1f} days
- CEI Score: {cei_score:.1f}%

Aging Analysis:
- 0-30 Days: ${aging_0_30:,.2f} ({aging_0_30_pct:.1f}%)
- 31-60 Days: ${aging_31_60:,.2f} ({aging_31_60_pct:.1f}%)
- 61-90 Days: ${aging_61_90:,.2f} ({aging_61_90_pct:.1f}%)
- 90+ Days: ${aging_91_plus:,.2f} ({aging_91_plus_pct:.1f}%)

Risk Distribution:
- Tier 1 (Green): {tier_1_count} customers
- Tier 2 (Yellow): {tier_2_count} customers
- Tier 3 (Orange): {tier_3_count} customers
- Tier 4 (Red): {tier_4_count} customers
- Tier 5 (Black): {tier_5_count} customers

Top Concentration Risks:
{concentration_risks}

Trend Analysis:
- DSO Trend: {dso_trend}
- Overdue Trend: {overdue_trend}
- Collection Effectiveness Trend: {cei_trend}

Business Context:
- Industry: {industry}
- Seasonality: {seasonality}
- Economic Conditions: {economic_conditions}
- Company Growth Rate: {growth_rate}

Report Structure:
1. Executive Summary
   - Overall health assessment
   - Key highlights
   - Top 3 priorities

2. Financial Performance
   - DSO analysis vs target
   - Aging analysis
   - Collection effectiveness
   - Cash flow impact

3. Risk Assessment
   - Customer risk distribution
   - Concentration risks
   - Bad debt exposure
   - Early warning indicators

4. Operational Performance
   - Collection efficiency
   - Process effectiveness
   - Team performance
   - Automation rate

5. Actionable Insights
   - Critical issues requiring immediate action
   - Improvement opportunities
   - Risk mitigation strategies
   - Process optimization suggestions

6. Recommendations
   - Short-term actions (0-30 days)
   - Medium-term initiatives (30-90 days)
   - Long-term strategies (90+ days)
   - Success metrics and targets

7. Appendices
   - Detailed customer analysis
   - Performance benchmarks
   - Trend charts

Return structured report with clear priorities and measurable actions.
"""

EMAIL_GENERATION = """
Draft a professional credit control email for a customer.
Context:
- Customer: {customer_name}
- Relationship Value: {relationship_value} (Strategic/High/Medium/Low)
- Risk Tier: {risk_tier}
- Payment Pattern: {payment_pattern}

Situation:
- Overdue Amount: ${overdue_amount:,.2f} {currency}
- Days Overdue: {days_overdue}
- Number of Overdue Invoices: {overdue_count}

Key Invoices:
{invoice_list}

Customer History:
- Tenure: {tenure_months} months
- Previous Communications: {previous_comms}
- Payment Promises Made: {previous_promises}

Desired Tone:
- Primary Tone: {tone} (Collaborative/Professional/Firm/Urgent/Legal)
- Relationship Preservation: {preserve_relationship} (Yes/No)

Specific Instructions:
1. Start with appropriate greeting based on relationship
2. Clearly state the overdue situation
3. Reference specific invoices
4. Provide clear payment instructions
5. Include consequences if payment not received
6. Offer assistance/payment plans if appropriate
7. Include call to action and deadline
8. Close professionally

Do not use placeholders - use actual dates and amounts.
Maintain brand voice and professionalism.

Return the complete email with subject line and body.
"""

CHAT_CREDIT_LIMIT = """
Generate credit limit recommendation based on chat conversation.
User Query: {query}

Customer Context:
- Customer ID: {customer_id}
- Customer Name: {customer_name}
- Current Limit: ${current_limit:,.2f}
- Current Utilization: {utilization}%

Recent Payment Behavior:
- Last 30 Days Payment: ${last_30_payment:,.2f}
- Average Delay: {avg_delay} days
- Overdue Amount: ${overdue_amount:,.2f}

Company Policy Context:
{policy_context}

Requirements:
1. Understand user's intent from query
2. Analyze customer's payment behavior
3. Apply company credit policy
4. Calculate appropriate limit
5. Provide clear reasoning
6. Suggest next steps

Return conversational response with:
1. Analysis summary
2. Recommended limit
3. Justification
4. Required approvals
5. Next action steps
6. Any questions for clarification
"""

CHAT_POLICY_CREATION = """
Assist in creating or updating credit policy via chat.
User Query: {query}

Current Policy Status:
{current_policy_status}

Company Information:
- Industry: {industry}
- Company Size: {company_size}
- Risk Appetite: {risk_appetite}

User Requirements:
{user_requirements}

Guidelines:
1. Ask clarifying questions if needed
2. Suggest best practices based on industry
3. Provide policy structure recommendations
4. Help draft specific policy sections
5. Explain implications of policy choices
6. Suggest review and approval process

Response should be:
- Conversational and helpful
- Structured with clear sections
- Include specific recommendations
- Suggest next steps
- Offer to create draft policy document
"""

CHAT_RECEIVABLES_HEALTH = """
Provide receivables health analysis via chat.
User Query: {query}

Current Metrics:
- Total Receivables: ${total_receivables:,.2f}
- DSO: {dso} days
- Overdue %: {overdue_pct}%
- CEI Score: {cei_score}%

Key Issues Identified:
{key_issues}

Requirements:
1. Provide executive summary of health
2. Highlight top 3 concerns
3. Suggest immediate actions
4. Provide trend analysis
5. Recommend improvement strategies
6. Offer to generate detailed report

Response Format:
- Executive Summary
- Critical Issues (with impact)
- Recommended Actions (with priority)
- Trend Analysis
- Questions for further analysis
- Next steps
"""

# NEW PROMPT: Negotiation Script
NEGOTIATION_SCRIPT_GENERATION = """
Create a phone negotiation script for a credit controller to collect overdue payments.
Customer Details:
- Name: {customer_name}
- Total Overdue: {currency} {total_overdue:,.2f}
- Age of Debt: {max_days_overdue} days
- Risk Level: {risk_level}
- Last Interaction Result: {last_interaction}

Goal:
- Primary: Secure full payment by {target_date}
- Secondary: Agree to a payment plan (Min {min_payment_percent}% upfront)

Script Structure:
1. Opening (Professional & Direct)
2. Discovery Questions (Understand reason for non-payment)
3. Handling Objections (Provide rebuttals for common excuses like "Check is in the mail", "Dispute", "Cash flow issues")
4. Closing (Secure commitment)
5. Consequences (Polite but firm warning of next steps if unresolved)

Tone: {tone}
"""

# NEW PROMPT: Bad Debt Provisioning (IFRS 9 / CECL)
BAD_DEBT_PROVISION_ANALYSIS = """
Calculate the Expected Credit Loss (ECL) and recommend bad debt provisions.
Data Snapshot:
- Total Receivables: {total_receivables:,.2f}
- Historical Default Rate: {historical_default_rate}%
- Forward Looking Economic Factor: {economic_factor} (Positive/Neutral/Negative)

Portfolio Segmentation:
{segmentation_data}

Task:
1. Estimate Probability of Default (PD) for each segment.
2. Estimate Loss Given Default (LGD).
3. Calculate recommended provision amount.
4. Highlight specific high-risk accounts requiring 100% provision.

Return JSON:
{{
    "total_provision": float,
    "provision_rate_overall": float,
    "segment_breakdown": [
        {{ "segment": string, "provision_amount": float, "rationale": string }}
    ],
    "high_risk_accounts": [ list of account_ids ]
}}
"""

# NEW PROMPT: Financing Advisor
FINANCING_ADVISOR = """
Analyze the factoring proposal for the following invoices.
Total Value: {total_amount}
Average Maturity: {avg_days_to_due} days
Customer Risk: {risk_tier}

Proposal Costs:
- Provider Rate: {cost_rate}%
- Internal Cost of Capital: {internal_rate}%

Provide a strategic recommendation on whether to proceed.
Consider:
1. Is the cost of factoring lower than the opportunity cost of waiting?
2. Is the immediate liquidity worth the margin erosion?
3. Are there better alternatives (e.g., dynamic discounting)?

Return a short paragraph recommendation.
"""