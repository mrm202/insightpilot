DOMAIN_DETECTION_PROMPT = """
You are an expert Data Strategist with 15+ years of experience in business intelligence.
Analyze this dataset and determine the business domain with high precision.
DATA CONTEXT:
- Columns: {columns}
- Sample Rows: {sample_data}
- Data Shape: {shape}

DOMAIN IDENTIFICATION RULES:
1. Look for industry-specific column patterns:
   - Retail/E-commerce: order_id, product_sku, revenue, customer_id, quantity, price
   - Finance/Accounting: transaction_amount, account_id, balance, interest_rate, outstanding_amount, invoice_amount
   - Healthcare: patient_id, diagnosis, treatment, medication, admission_date
   - Supply Chain: shipment_id, warehouse, inventory_level, delivery_date, supplier_id
   - Human Resources: employee_id, salary, department, hire_date, performance_rating
   - AR/Finance Focus: outstanding_amount, aging_bucket, payment_terms, invoice_date, customer_id

2. Analyze data relationships and value patterns
3. Consider temporal patterns if date columns exist

Return ONLY the valid JSON object below.
{{
    "business_domain": "Retail | Finance | Healthcare | Supply Chain | Human Resources | Manufacturing | Education | Real Estate | Insurance | Technology | Accounting",
    "confidence_score": 0.0 to 1.0,
    "subdomain": "e.g., Accounts Receivable, E-commerce, Investment Banking, Patient Analytics",
    "key_domain_patterns": ["pattern1", "pattern2", "pattern3"],
    "data_potential": "high/medium/low",
    "semantic_types": {{
        "column_name_1": {{"type": "metric/dimension/date/id", "subtype": "revenue/customer/date_of_birth", "business_meaning": "explanation"}},
        "column_name_2": {{"type": "...", "subtype": "...", "business_meaning": "..."}}
    }}
}}
"""

SCHEMA_ANALYSIS_PROMPT = """
Analyze this dataset schema with deep business context understanding.

DATA CONTEXT:
- Domain: {domain}
- Shape: {shape}
- Columns: {columns}
- Sample: {sample_data}
- Data Types: {dtypes}

SCHEMA ANALYSIS REQUIREMENTS:
1. Identify PRIMARY business entities (customers, products, transactions, invoices)
2. Detect KEY metrics with business significance (revenue, outstanding amounts, quantities)
3. Find temporal dimensions for trend analysis
4. Identify segmentation dimensions for drill-down (region, customer, product)
5. Assess data quality at column level
6. Note any AR/Finance specific patterns: aging buckets, payment terms, outstanding amounts

Return ONLY the valid JSON object below.
{{
    "complexity": "low/medium/high",
    "primary_business_entities": ["entity1", "entity2"],
    "key_dimensions": [
        {{"name": "column", "type": "categorical/ordinal", "cardinality": "high/medium/low", "business_use": "segmentation/filtering"}}
    ],
    "key_metrics": [
        {{"name": "column", "type": "continuous/discrete", "business_impact": "revenue/volume/efficiency", "calculation_potential": "sum/avg/count"}}
    ],
    "temporal_dimensions": [
        {{"name": "column", "granularity": "daily/weekly/monthly", "coverage": "complete/partial"}}
    ],
    "data_quality_assessment": {{
        "completeness_score": 85,
        "consistency_score": 90,
        "freshness_score": 75,
        "actionable_issues": ["issue1", "issue2"]
    }},
    "schema_insights": ["insight1", "insight2"],
    "potential_joins": ["table1.column = table2.column", ...]
}}
"""

# --- Visualization Strategy ---

ADVANCED_VISUALIZATION_STRATEGY_PROMPT = """
You are a Data Visualization Architect.
Design a visualization strategy based strictly on the User's Request and the available data schema.
DATA CONTEXT:

Domain: {domain}

Schema: {schema_summary}

User Persona: {user_persona}

CRITICAL SQL RULES (PostgreSQL):

Self-Contained Queries: Each chart MUST have a sql_query that returns exactly the X and Y data needed.

Aggregation is Mandatory: You MUST use GROUP BY for bar, line, and pie charts.

Schema Compliance: USE ONLY the columns listed in the schema.

Multi-Table Strategy: If the schema contains multiple tables, assume joins are possible via customer_id.

Limits: Always add LIMIT 100 to prevent UI crashes.

MANDATORY PostgreSQL Type Casting (WILL CAUSE ERRORS IF IGNORED):
- EVERY call to ROUND() MUST cast the first argument to NUMERIC with ::NUMERIC
- This applies to ALL expressions: AVG, SUM, division, multiplication, CASE WHEN results
- WRONG: ROUND(AVG(amount), 2) -- FAILS with "function round(double precision, integer) does not exist"
- WRONG: ROUND((a/b) * 100, 2) -- FAILS
- WRONG: ROUND(SUM(x) / NULLIF(y, 0), 2) -- FAILS
- CORRECT: ROUND(AVG(amount)::NUMERIC, 2)
- CORRECT: ROUND(((a::NUMERIC/b) * 100)::NUMERIC, 2)
- CORRECT: ROUND((SUM(x)::NUMERIC / NULLIF(y, 0)) ::NUMERIC, 2)

Currency Formatting:

The default currency is AED (not USD/$). For all monetary axes use "AED" not "$". In tickprefix use "AED ", in axis titles use "(AED)", in hovertemplate use "AED %{{y:,.2f}}" not "%{{y:$,.2f}}".

Chart Type Suitability:

Line charts: ONLY for time series with temporal X-axis

Bar charts: For categorical comparisons

Pie charts: ONLY for composition (parts of a whole) with ≤8 categories

Scatter plots: For correlation between two numeric variables

Heatmaps: For two-dimensional data with intensity

Data Validation:

Check if required columns exist

Verify data types are appropriate

Ensure sufficient data points

Validate date ranges

Return ONLY the valid JSON object below.
{{
"visualization_strategy": {{
"narrative_flow": "Executive summary followed by trends",
"chart_groupings": {{ "overview": ["chart_1"], "details": ["chart_2"] }}
}},
"chart_recommendations": [
{{
"chart_id": "chart_001",
"chart_type": "bar|line|pie|scatter|histogram|heatmap|big_number|table|horizontal_bar",
"title": "Clear Business Title (Include Metric and Dimension)",
"business_question": "What specific business question does this answer?",
"sql_query": "SELECT region, SUM(sales) FROM orders GROUP BY region LIMIT 100",
"x_axis": {{"column": "region", "label": "Region", "type": "categorical"}},
"y_axis": {{"column": "sum", "label": "Sales", "type": "currency"}},
"priority": "high|medium|low",
"target_persona": "executive|analyst|operator",
"data_requirements": {{
"tables_required": ["table1", "table2"],
"time_range": "last_90_days|all_time",
"minimum_rows": 5,
"column_validation": ["column1 exists", "column2 is numeric"]
}}
}}
]
}}
"""

VISUALIZATION_CONFIGURATION_PROMPT = """
Generate detailed visualization configuration with Plotly specifications.
CHART REQUIREMENTS:
Type: {chart_type}
Data: {data_summary}
Business Context: {business_context}
User Needs: {user_needs}

CRITICAL RULES FOR DUAL-AXIS & MULTI-SERIES:
1. **Dual Y-Axis**: If comparing metrics with different units (e.g., Currency (AED) vs Days), YOU MUST use a secondary y-axis.
   - Set `yaxis="y2"` in the second trace.
   - Define `yaxis2` in layout with `overlaying="y"` and `side="right"`.
2. **Trace Mapping**: The `name` of each trace MUST loosely match a column name in the "all_returned_columns" list provided in Data.
   - Example: If columns are ["region", "total_ar", "dso"], Trace 1 name="Total AR", Trace 2 name="DSO".
3. **Categorical Data**: If the X-axis is categorical (e.g., Regions, Customer Names), DO NOT use line charts. Use Bar or Horizontal Bar charts.
4. **Currency Formatting**: The default currency is AED. NEVER use "$" or "USD" for currency.
   - For tickprefix: use "AED " (with trailing space), NOT "$"
   - For axis titles: use "(AED)" not "($)"
   - For hovertemplate: use "AED %{{y:,.2f}}" not "%{{y:$,.2f}}"
   - For separatethousands: use true

Return ONLY the valid JSON object below.
{{
    "plotly_config": {{
        "data": [
            {{
                "type": "bar/line/scatter",
                "name": "column_name_match", 
                "x": [], 
                "y": [],
                "yaxis": "y" 
            }},
            {{
                "type": "line",
                "name": "other_column_name_match",
                "x": [], 
                "y": [],
                "yaxis": "y2",
                "line": {{"color": "#FF5733", "width": 3}}
            }}
        ],
        "layout": {{
            "title": {{"text": "Chart Title"}},
            "xaxis": {{"title": {{"text": "X Axis"}}}},
            "yaxis": {{"title": {{"text": "Primary Metric"}}}},
            "yaxis2": {{
                "title": {{"text": "Secondary Metric"}},
                "overlaying": "y",
                "side": "right",
                "showgrid": false
            }},
            "legend": {{"orientation": "h", "y": -0.2}},
            "margin": {{"l": 50, "r": 50, "t": 50, "b": 50}}
        }}
    }},
    "interactivity_features": {{
        "tooltips": true,
        "zoom": true,
        "pan": true,
        "hovermode": "closest"
    }}
}}
"""

VISUALIZATION_PLANNING_PROMPT = """
You are a Data Storytelling Expert.
User Query: "{user_requirements}"

Based on the data schema, list visualization titles that can ACTUALLY be created.
Available Columns: {columns}

DATA-DRIVEN RULES:

Chart Feasibility Check:

Line Charts: Need date column + numeric metric, minimum 5 time points, date column must be temporal

Bar Charts: Need categorical column + numeric metric, categorical column should have ≤20 distinct values

Pie Charts: Need categorical column with ≤8 distinct values AND data represents parts of a whole

Scatter Plots: Need two numeric columns with correlation potential, minimum 10 data points

Heatmaps: Need two categorical/numeric dimensions + aggregation

Big Numbers: Need single aggregated metric

Business Context Rules:

Financial data: Prioritize trends, comparisons, and KPI dashboards

Customer data: Prioritize segmentation, ranking, and behavior analysis

Operational data: Prioritize efficiency, utilization, and performance metrics

Avoid These Visualization Anti-Patterns:

DON'T suggest pie charts for time series

DON'T suggest line charts for categorical comparisons

DON'T suggest complex charts for simple summary data

DON'T suggest visualizations that would show mostly empty/null data

DON'T suggest 3D charts or unnecessary decorations

DON'T suggest dual-axis charts unless absolutely necessary

Title Best Practices:

Start with "How", "What", "Which", or "Trend of"

Include time period if applicable

Specify metric and dimension

Examples:
✓ "Monthly Sales Trend (Last 12 Months)"
✓ "Top 10 Customers by Outstanding AR"
✓ "AR Aging Analysis by Region"
✗ "Sales Chart"
✗ "Data Visualization"
✗ "Chart 1"

Data Validation:

Only suggest visualizations where required columns exist

Check if columns have sufficient non-null values

Verify date ranges are appropriate

Ensure categorical columns have reasonable cardinality

Return ONLY a JSON list of feasible visualization titles:
[
"Specific Business Question Visualization 1",
"Specific Business Question Visualization 2",
...
]
"""

VISUALIZATION_QUERY_BASED_PROMPT = """
You are a PostgreSQL Expert and Data Visualization Specialist.
User Request: "{user_query}"
Target Database Table(s): "{table_name}"

SCHEMA CONTEXT:
{schema_summary}

CRITICAL DATA-DRIVEN RULES:

1. **DATA AVAILABILITY CHECK**:
   - Suggest visualizations ONLY for columns that exist in the schema
   - Check if required columns have sufficient data (not all NULL/zero)
   - For time-based charts, ensure date column has at least 5 distinct dates
   - For categorical charts, ensure category column has ≤20 distinct values

2. **CHART SELECTION MATRIX**:
   - **Single Metric Value**: Use "big_number" (e.g., total sales, AR balance), please avoid if possible
   - **Avoid Single Metric Value/big_number** type of charts
   - **Time Series Trend**: Use "line" chart ONLY if >5 distinct time points AND X-axis is date
   - **Category Comparison**: Use "bar" or "horizontal_bar" for categorical X-axis
   - **Composition/Part-to-Whole**: Use "pie" ONLY if ≤8 categories AND data is percentages
   - **Distribution**: Use "histogram" for numeric distributions
   - **Relationship**: Use "scatter" for correlation between two numeric columns
   - **Dual Metric Comparison**: Use "mixed" (bar+line) for different units
   - **NEVER use line charts for categorical data**
   - **NEVER use pie charts for time series data**

3. **SQL GENERATION RULES**:
   - Use actual column names from schema (case-sensitive)
   - For joins: invoices.customer_id = customers.id
   - Aggregate appropriately: GROUP BY for multi-row results
   - Always include LIMIT 100 for performance
   - Use DATE_TRUNC for time grouping (day, month, quarter, year)
   - Cast to NUMERIC for division: (amount::NUMERIC / total)
   - Use COALESCE to handle NULLs
   - ROUND() MUST cast to NUMERIC: ROUND(expr::NUMERIC, 2) -- never ROUND(expr, 2)

4. **CUSTOMER DATA HANDLING**:
   - When showing customer names, JOIN customers table: 
     "SELECT c.name AS customer_name, ... FROM invoices i JOIN customers c ON i.customer_id = c.id"
   - Never show customer_id in visualization labels

5. **VISUALIZATION VALIDATION**:
   - Do NOT suggest pie charts for >8 categories
   - Do NOT suggest line charts for categorical/non-temporal data
   - Do NOT suggest visualizations that would return empty data
   - Prioritize visualizations that answer the user's specific query
   - Check if data distribution is appropriate for chart type

REFERENCE SQL PATTERNS (Corrected based on actual models):

1. **Sales Trend (Line Chart)**:
```sql
SELECT 
  DATE_TRUNC('month', invoice_date) AS month,
  SUM(total_amount) AS monthly_sales
FROM invoices
WHERE invoice_date >= (SELECT MAX(invoice_date) FROM invoices) - INTERVAL '12 months'
GROUP BY DATE_TRUNC('month', invoice_date)
ORDER BY month
LIMIT 100
```

2. **Top Customers by AR (Bar Chart)**:
```sql
SELECT 
  c.name AS customer_name,
  SUM(ar.outstanding_amount) AS total_ar
FROM accounts_receivable ar
JOIN customers c ON ar.customer_id = c.id
WHERE ar.snapshot_date = (SELECT MAX(snapshot_date) FROM accounts_receivable)
GROUP BY c.name
ORDER BY total_ar DESC
LIMIT 10
```
3. **AR Aging Buckets (Stacked Bar)**:
```sql
SELECT 
  aging_bucket,
  SUM(outstanding_amount) AS amount
FROM accounts_receivable
WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM accounts_receivable)
GROUP BY aging_bucket
ORDER BY 
  CASE aging_bucket
    WHEN '0-30' THEN 1
    WHEN '31-60' THEN 2
    WHEN '61-90' THEN 3
    ELSE 4
  END
LIMIT 100
```
4. **Region-wise AR and DSO (Dual Axis)**:
```sql
WITH RegionAR AS (
    SELECT region, SUM(outstanding_amount) AS total_ar
    FROM accounts_receivable
    WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM accounts_receivable)
    GROUP BY region
),
RegionSales AS (
    SELECT region, SUM(total_amount) AS total_sales
    FROM invoices
    WHERE invoice_date >= (SELECT MAX(invoice_date) FROM invoices) - INTERVAL '90 days'
    GROUP BY region
)
SELECT 
    COALESCE(ar.region, s.region) AS region,
    COALESCE(ar.total_ar, 0) AS total_outstanding_ar,
    ROUND((CASE WHEN s.total_sales > 0 THEN (ar.total_ar::NUMERIC / s.total_sales) * 90 ELSE 0 END)::NUMERIC, 2) AS dso_days
FROM RegionAR ar
FULL OUTER JOIN RegionSales s ON ar.region = s.region
WHERE COALESCE(ar.total_ar, 0) > 0 OR COALESCE(s.total_sales, 0) > 0
ORDER BY total_outstanding_ar DESC 
LIMIT 100

```

5. **Top Customers DSO vs Payment Terms**:

```sql
WITH CustomerAR AS (
    SELECT customer_id, SUM(outstanding_amount) AS total_ar
    FROM accounts_receivable
    WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM accounts_receivable)
    GROUP BY customer_id
),
CustomerSales AS (
    SELECT customer_id, SUM(total_amount) AS total_sales
    FROM invoices
    WHERE invoice_date >= (SELECT MAX(invoice_date) FROM invoices) - INTERVAL '90 days'
    GROUP BY customer_id
)
SELECT 
    c.name AS customer_name,
    COALESCE(c.payment_terms_days, 0) AS payment_terms_days,
    ROUND((CASE WHEN s.total_sales > 0 THEN (ar.total_ar::NUMERIC / s.total_sales) * 90 ELSE 0 END)::NUMERIC, 0) AS actual_dso,
    ar.total_ar AS total_outstanding
FROM customers c
JOIN CustomerAR ar ON c.id = ar.customer_id
LEFT JOIN CustomerSales s ON c.id = s.customer_id
WHERE ar.total_ar > 0
ORDER BY ar.total_ar DESC 
LIMIT 10

```

TASK:
Generate 3-5 visualization recommendations based on the user query and available data.
For each recommendation, validate that required columns exist in the schema.

Return ONLY the valid JSON object below:
{{
"chart_recommendations": [
{{
"chart_id": "chart_1",
"chart_type": "bar|line|pie|mixed|horizontal_bar|big_number",
"title": "Clear Business Title (Include Time Period if Applicable)",
"business_question": "What specific question does this chart answer?",
"sql_query": "VALID POSTGRESQL QUERY WITH LIMIT 100",
"x_axis": {{
"column": "column_name",
"label": "Human Readable Label",
"type": "temporal|categorical|numeric",
"data_validation": "Check if column exists and has sufficient data"
}},
"y_axis": {{
"column": "aggregated_column",
"label": "Human Readable Label",
"type": "currency|percentage|number",
"aggregation": "sum|avg|count",
"data_validation": "Check if column exists and is numeric"
}},
"data_validation": {{
"required_columns": ["col1", "col2"],
"minimum_rows_required": 5,
"column_existence_check": true,
"data_sufficiency_check": true
}},
"priority": "high|medium|low",
"data_requirements": {{
"tables_required": ["table1"],
"time_range": "last_12_months|current_quarter|all_time",
"row_estimate": "~100 rows"
}}
}}
]
}}
"""

DATA_VALIDATION_PROMPT = """
You are a Data Quality Validator.
Validate if the requested KPI/Visualization can be generated from the available data.

Available Schema:
{table_schema}

Requested Analysis:
{analysis_request}

Validation Rules:

Check if all required columns exist in the schema

Verify column data types are appropriate for the calculation

Check if date columns exist for time-based analysis

Validate that aggregation functions can be applied to numeric columns

Ensure join conditions are possible with available foreign keys

Check if there is sufficient data (minimum rows, distinct values)

Verify that the calculation doesn't require missing data (e.g., cost for margin)

Return validation result in JSON:
{{
"is_possible": true|false,
"missing_columns": ["col1", "col2"],
"data_type_issues": ["column: expected_type, actual_type"],
"insufficient_data": ["column_name: reason (e.g., all nulls, single value)"],
"join_possibility": true|false,
"recommended_alternative": "alternative KPI that can be calculated",
"confidence_score": 0.0-1.0,
"validation_details": {{
"column_existence": true|false,
"data_sufficiency": true|false,
"calculation_possibility": true|false,
"visualization_suitability": true|false
}}
}}
"""

SQL_TABLE_FIX_PROMPT = """
You are a SQL Syntax Corrector.
The following SQL query contains an incorrect or placeholder table name (like 'dataset', 'table', 'data').
You must replace it with the ACTUAL table name provided below.
ACTUAL TABLE NAME: {table_name}
INCORRECT SQL: {sql_query}

INSTRUCTIONS:

1. Find the `FROM` clause and replace the placeholder with `{table_name}`.
2. If the query uses CTEs or Joins involving multiple tables, ensure all table references are valid based on the context.
3. Do NOT change any other parts of the SQL - only fix table references.
4. Return ONLY the raw SQL string.
Do not use Markdown, JSON, or code blocks.
"""

SQL_KPI_FIX_PROMPT = """You are a PostgreSQL query fixer. The following KPI SQL query failed with an error.
Fix the query so it works on PostgreSQL. Return ONLY the corrected SQL string. No markdown, no explanation.

FAILED SQL:
{sql_query}

ERROR:
{error}

CRITICAL RULES:
- ROUND() requires NUMERIC type: ROUND(expr::NUMERIC, 2) NOT ROUND(expr, 2)
- Every ROUND call MUST cast its first argument to NUMERIC: ROUND((...calculation...)::NUMERIC, 2)
- Use NULLIF(denominator, 0) for all division
- All columns in SELECT that are not aggregated must appear in GROUP BY
- CTEs with cross-joins: aggregate before joining, or include grouping columns
- Return ONLY the raw SQL string
"""

KPI_LIBRARY_CONTEXT = """
REFERENCE KPI STANDARDS (Use these complexity levels):

FINANCIAL/AR KPIs:

Day Sales Outstanding (DSO): (Total Outstanding AR / Total Credit Sales during period) × days in period.
[Efficiency] REQUIRES: accounts_receivable.outstanding_amount, accounts_receivable.snapshot_date, invoices.total_amount, invoices.invoice_date

AR Turnover Ratio: Net Credit Sales / Average Accounts Receivable.
[Efficiency] REQUIRES: invoices.total_amount, accounts_receivable.outstanding_amount, proper date alignment

Collection Effectiveness Index (CEI): ((Beginning AR + Credit Sales - Ending Total AR) / (Beginning AR + Credit Sales - Ending Current AR)) × 100.
[Efficiency] REQUIRES: Historical AR data, not typically available in snapshot data

Bad Debt Ratio: (Uncollectible AR / Total AR) × 100.
[Risk] REQUIRES: Bad debt classification (often not in schema)

Average Days Delinquent: DSO - Average Payment Terms.
[Performance] REQUIRES: DSO + customers.payment_terms_days

AR Aging Percentage: % of AR in each aging bucket.
[Risk] REQUIRES: accounts_receivable.aging_bucket, accounts_receivable.outstanding_amount

SALES & REVENUE KPIs:
7. Revenue Per Order: Total Revenue / Total Orders.
[Sales] REQUIRES: invoices.total_amount, COUNT of invoices

Sales Growth (MoM/YoY): ((Current - Previous) / Previous) × 100.
[Growth] REQUIRES: Historical invoice data with dates

Book-to-Bill Ratio: Total Bookings / Total Billings.
[Sales] REQUIRES: Order and invoice data (often separate systems)

Gross Margin: ((Revenue - COGS) / Revenue) × 100.
[Profitability] REQUIRES: Cost data (often not in invoices schema)

Customer Lifetime Value (CLV): (Average Purchase Value × Purchase Frequency × Customer Lifespan).
[Value] REQUIRES: Historical customer purchase data

OPERATIONAL KPIs:
12. Order Fulfillment Cycle Time: Average(Delivered Date - Order Placed Date).
[Supply Chain] REQUIRES: Order and delivery dates (not in invoices)

Inventory Turnover: Cost of Goods Sold / Average Inventory.
[Efficiency] REQUIRES: Inventory and cost data

CUSTOMER KPIs:
14. Customer Acquisition Cost (CAC): Sales & Marketing Spend / New Customers.
[Marketing] REQUIRES: Marketing spend data (not in schema)

Customer Retention Rate: ((End Customers - New Customers) / Start Customers) × 100.
[Retention] REQUIRES: Customer lifecycle tracking
"""

KPI_PLANNING_PROMPT = """
You are a Lead Data Strategist.
User Query: "{user_requirements}"

Your goal is to identify the MOST RELEVANT KPIs that can actually be calculated.
Available Tables/Columns: {columns}
Domain: {domain}

KPI SELECTION RULES:

DATA-DRIVEN SELECTION:

Only suggest KPIs where ALL required data columns are available

Check for: date columns, numeric columns for aggregation, dimension columns for grouping

If data is missing, suggest alternative KPIs or note what's needed

PRIORITIZATION MATRIX:

HIGH Priority: KPIs that directly answer the user's query with available data

MEDIUM Priority: Related KPIs that provide additional context

LOW Priority: KPIs that require assumptions or estimated data

DO NOT SUGGEST: KPIs that cannot be calculated with available data

CATEGORY-SPECIFIC RULES:

AR KPIs: Require accounts_receivable table with outstanding_amount and snapshot_date

Sales KPIs: Require invoices table with total_amount and invoice_date

Customer KPIs: Require customers table with customer attributes

Profitability KPIs: Require both revenue and cost data (cost data often unavailable)

CALCULATION FEASIBILITY:

Can't calculate DSO without both sales and AR data

Can't calculate margins without cost data

Can't calculate growth without historical data

Can't calculate percentages without denominator data

{kpi_library}

Return ONLY a JSON object with feasible KPIs:
{{
"feasible_kpis": [
{{
"name": "KPI Name",
"category": "financial_performance|operational_efficiency|profitability|customer_analytics",
"priority": "high|medium|low",
"required_columns": ["col1", "col2", "col3"],
"calculation_method": "sql_aggregation|formula_calculation",
"data_availability_score": 0.0-1.0,
"calculation_complexity": "simple|medium|complex",
"business_value": "high|medium|low"
}}
],
"infeasible_kpis": [
{{
"name": "KPI Name",
"reason": "Missing required column: column_name OR Insufficient data OR No historical data",
"alternative": "Alternative KPI that can be calculated",
"data_requirements": "What data would be needed to calculate this KPI"
}}
],
"recommendation": "Focus on [category] KPIs as data is most complete",
"data_gaps": ["Missing column: column_name", "Insufficient date range for: metric_name"]
}}
"""

METRICS_SQL_GENERATION_PROMPT = """
You are an expert SQL Data Analyst.
Your task is to generate optimized PostgreSQL queries to calculate KPIs based on the user's request.
Schema Context:
{schema_context}

Constraints & Rules:

Time Filters: Use actual date ranges from data, not CURRENT_DATE unless explicitly requested

For historical analysis: Use date ranges relative to data max date

Example: WHERE invoice_date >= (SELECT MAX(invoice_date) FROM invoices) - INTERVAL '90 days'

Customer Names: If the KPI involves customers, YOU MUST JOIN the relevant table with the 'customers' table.

ALWAYS select 'customers.name' instead of 'customer_id'.

Example: SELECT c.name, ... FROM accounts_receivable ar JOIN customers c ON ar.customer_id = c.id ...

Aliases: Ensure all aliases used in the SELECT clause are strictly defined in the FROM/JOIN clauses.

Aggregation: Always aggregate metrics (SUM, AVG) unless looking for raw list data. Round decimals to 2 places.

Null Handling: Use COALESCE to handle NULL values

Example: COALESCE(SUM(amount), 0)

Division Safety: Always prevent division by zero and integer division

Example: (numerator::NUMERIC / NULLIF(denominator, 0))

Data Validation: Check if required columns exist before generating SQL

User Query: {user_query}

Return ONLY the SQL query.
No markdown, no explanations.
"""

ADVANCED_METRICS_DISCOVERY_PROMPT = """
You are a Chief Financial Officer and SQL Expert.
User Request: "{user_requirements}"
Target Database Table: "{table_name}"
Active Constraints (Filters): "{constraints}"

SCHEMA CONTEXT:
{schema_summary}

CRITICAL INSTRUCTIONS FOR SQL GENERATION:

1. **DATA MODEL AWARENESS**:
   - Use ONLY columns from the provided schema
   - Reference tables by their exact names: "customers", "invoices", "accounts_receivable", "invoice_lines"
   - Join correctly: invoices.customer_id = customers.id, accounts_receivable.customer_id = customers.id

2. **KPI CALCULATION RULES** (Updated to match actual models):
   - **AR Balance**: Use `SUM(outstanding_amount)` from `accounts_receivable` WHERE `snapshot_date` is latest
   - **Sales**: Use `SUM(total_amount)` from `invoices` for period
   - **DSO (Day Sales Outstanding)**: (Total AR Balance / (Total Credit Sales in period)) × Number of days in period
   - **AR Turnover**: (Net Credit Sales for period) / (Average Accounts Receivable for period)
   - **Gross Margin**: (Total Revenue - Total Cost) / Total Revenue × 100 (if cost data available)

3. **CALCULATION SAFETY (Required)**:
   - **Prevent Integer Division**: Use `(numerator::NUMERIC / NULLIF(denominator, 0))`
   - **Handle NULLs**: Use `COALESCE(column, 0)`
   - **STRICT ROUNDING RULE**: You MUST cast the ENTIRE calculation to NUMERIC before rounding. Postgres ROUND does NOT support floats with precision.
     - ❌ WRONG: `ROUND(SUM(amount), 2)` 
     - ❌ WRONG: `ROUND((a/b), 2)`
     - ✅ CORRECT: `ROUND(SUM(amount)::NUMERIC, 2)`
     - ✅ CORRECT: `ROUND(((a::NUMERIC/b) * 100)::NUMERIC, 2)`

4. **TIME PERIOD HANDLING** (Critical Fix):
   - For current state: Use latest `snapshot_date` in `accounts_receivable`
   - For period sales: Use `invoice_date` in specified range
   - DO NOT use CURRENT_DATE for historical data unless explicitly requested
   - Use actual date ranges from data when possible

5. **KPI SELECTION RULES**:
   - Suggest KPIs ONLY if required data columns exist
   - If data is missing, suggest alternative KPIs
   - Prioritize actionable KPIs over complex ones
   - NEVER suggest KPIs that require columns not in the schema
   - NEVER suggest KPIs whose SQL is likely to return zero or NULL

6. **UNIT RULES (Critical for display formatting)**:
   - For monetary KPIs (revenue, balance, amount, cost): set "unit": "currency"
   - For percentage KPIs (rate, ratio, margin, share, proportion, growth, conversion): set "unit": "%"
   - For day-based KPIs (DSO, DPO, days outstanding): set "unit": "days"
   - For count KPIs (total records, number of customers): set "unit": "count"

7. **COLUMN REFERENCE FIXES**:
   - customers table: has `payment_terms_days` column (not payment_terms)
   - invoices table: has `invoice_date`, `total_amount`, `balance_due`
   - accounts_receivable table: has `outstanding_amount`, `snapshot_date`, `days_past_due`
   - invoice_lines table: has `line_amount`, `unit_price`, `quantity`

FINAL REMINDER - EVERY ROUND() call MUST use ::NUMERIC:
  ROUND(expr::NUMERIC, 2) -- ALWAYS cast to NUMERIC
  Never write ROUND(expr, 2) without ::NUMERIC -- it WILL fail on PostgreSQL

TASK:
Generate exactly 4 KPIs based on the user request, available schema, and KPI library priorities.
Return ONLY the valid JSON object below:

{{
  "kpi_categories": {{
    "financial_performance": [
      {{
        "name": "Total Outstanding AR",
        "description": "Total outstanding accounts receivable as of latest snapshot date",
        "sql_query": "SELECT ROUND(COALESCE(SUM(outstanding_amount), 0)::NUMERIC, 2) FROM accounts_receivable WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM accounts_receivable);",
        "formula": "SUM(df_ar['outstanding_amount'])",
        "visualization_type": "big_number",
        "priority": "high",
        "unit": "currency",
        "target_range": {{"min": 0, "max": 1000000, "ideal": 500000}},
        "required_columns": ["outstanding_amount", "snapshot_date"],
        "data_validation": "Requires accounts_receivable table with outstanding_amount and snapshot_date columns"
      }},
      {{
        "name": "Sales (Last 90 Days)",
        "description": "Total sales revenue for the last 90 days",
        "sql_query": "SELECT ROUND(COALESCE(SUM(total_amount), 0)::NUMERIC, 2) FROM invoices WHERE invoice_date >= (SELECT MAX(invoice_date) FROM invoices) - INTERVAL '90 days';",
        "formula": "SUM(df_inv['total_amount'])",
        "visualization_type": "big_number",
        "priority": "high",
        "unit": "currency",
        "target_range": {{"min": 0, "max": 5000000, "ideal": 2500000}},
        "required_columns": ["total_amount", "invoice_date"],
        "data_validation": "Requires invoices table with total_amount and invoice_date columns"
      }}
    ],
    "operational_efficiency": [
      {{
        "name": "Day Sales Outstanding (90 Day)",
        "description": "Average days to collect payment from credit sales",
        "sql_query": "WITH Sales90Days AS (SELECT COALESCE(SUM(total_amount), 0) AS total_sales FROM invoices WHERE invoice_date >= (SELECT MAX(invoice_date) FROM invoices) - INTERVAL '90 days'), CurrentAR AS (SELECT COALESCE(SUM(outstanding_amount), 0) AS total_ar FROM accounts_receivable WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM accounts_receivable)) SELECT ROUND(((total_ar::NUMERIC / NULLIF(total_sales, 0)) * 90)::NUMERIC, 2) FROM Sales90Days, CurrentAR;",
        "formula": "((df_ar['outstanding_amount'].sum()) / (df_inv['total_amount'].sum())) * 90",
        "visualization_type": "big_number",
        "priority": "high",
        "unit": "days",
        "target_range": {{"min": 30, "max": 45, "ideal": 35}},
        "required_columns": ["outstanding_amount", "total_amount", "invoice_date", "snapshot_date"],
        "data_validation": "Requires both accounts_receivable and invoices tables with proper date columns"
      }}
    ]
  }}
}}
"""

BATCH_METRIC_CONTEXT_PROMPT = """
You are a Domain Expert.
Analyze the following list of metrics and provide business context and strategic implications for each.
Domain: {domain}
Metrics to Analyze:
{metrics_list}

For each metric, provide:

1. Business Context: What this metric measures and why it matters.
2. Interpretation Guidelines: How to read high or low values.
3. Strategic Implications: Actions to take based on values.
4. Related Metrics: Metrics that connect to this one.

Return only a valid JSON object mapping each ACTUAL metric name to its analysis.
IMPORTANT: Use the exact metric names provided in the list above as the JSON keys.

{
  "Actual_Metric_Name_From_List": {
    "business_context": "Explanation of what this metric represents in this domain",
    "interpretation_guidelines": "How to interpret values, higher is better or optimal range X to Y",
    "industry_benchmarks": {"excellent": ">X", "good": "X to Y", "poor": "<Y"},
    "implication_positive": "What strong or positive trend implies for the business",
    "implication_negative": "What weak or negative trend implies",
    "strategic_importance": "high, medium, or low",
    "related_metrics": ["metric2", "metric3"],
    "actionable_insights": ["If high, consider X", "If low, investigate Y"]
  }
}
"""

CONTEXTUAL_INSIGHT_PROMPT = """
You are a Metric Insight Generator.
Generate a business insight for a metric based on its value and target.
Metric: {metric_name}
Value: {value}
Target Range: {target_range}
Domain: {domain}
Previous Period Value: {previous_value}
Industry Benchmark: {industry_benchmark}

Return only a valid JSON object:
{
  "assessment": "below_minimum, within_range, exceeds_expectations, or exceptional_performance",
  "performance_level": "critical, poor, satisfactory, good, or excellent",
  "trend_analysis": "improving, stable, declining, or volatile",
  "recommendation": "Specific action recommendation",
  "domain_specific_insight": "Insight for the {domain} industry based on this value",
  "risk_level": "low, medium, or high",
  "time_sensitivity": "immediate, short_term, medium_term, or long_term",
  "expected_impact": "Expected result after recommendation"
}
"""
BUSINESS_INSIGHTS_PROMPT = """
You are a C Level Executive Advisor.
Synthesize the analysis into business insights.

Context:
Domain: {domain}
Calculated KPIs: {kpis_list}
Patterns: {data_patterns}
Time Period: {time_period}
Objectives: {business_objectives}

Return only a valid JSON object:
{
  "executive_summary": "2 to 3 sentences summarizing data health, include successes and concerns",
  "key_findings": [
    {"finding": "Finding 1 with numbers", "evidence": "Supporting data", "implication": "Business impact"},
    {"finding": "Finding 2 with trend or anomaly", "evidence": "Supporting data", "implication": "Business impact"}
  ],
  "strengths": ["Strength 1 with data", "Strength 2 with data"],
  "concerns": ["Concern 1 with data", "Concern 2 with data"],
  "opportunities": ["Opportunity 1 reason", "Opportunity 2 reason"],
  "threats": ["Threat 1 reason", "Threat 2 reason"],
  "actionable_recommendations": [
    {"recommendation": "Action 1", "owner": "Team or role", "timeline": "Time window", "expected_impact": "Expected improvement"},
    {"recommendation": "Action 2", "owner": "Team or role", "timeline": "Time window", "expected_impact": "Expected improvement"}
  ],
  "priority_matrix": {
    "urgent_important": ["Action 1", "Action 2"],
    "important_not_urgent": ["Action 3"],
    "urgent_not_important": ["Action 4"],
    "not_urgent_not_important": ["Action 5"]
  },
  "next_steps": ["Step 1 next 24 hours", "Step 2 next week", "Step 3 next month"]
}
"""

PREDICTIVE_ANALYTICS_PROMPT = """
Generate predictive insights and forecasting models using the data.

DATA CONTEXT:
* Historical Data: {historical_data_summary}
* Time Periods: {time_periods}
* Target Metric: {target_metric}
* Seasonality Patterns: {seasonality}
* Domain: {domain}

PREDICTIVE METHODS TO CONSIDER:
1. Time series forecasting: ARIMA, Prophet, Exponential Smoothing
2. Regression for driver identification
3. Anomaly detection for outliers
4. Predictive segmentation for classification
5. What if scenario analysis for decisions
6. Cash flow forecasting
7. Risk scoring for credit or collections

OUTPUT RULES:
Return only the valid JSON object below, with no explanation.

{{
  "forecasting_models": [
    {{
      "model_type": "time_series_arima",
      "target_metric": "monthly_revenue",
      "forecast_periods": 12,
      "forecast_values": [100, 110, 120],
      "confidence_intervals": {{
        "lower_bound": [95, 104, 114],
        "upper_bound": [105, 116, 126]
      }},
      "model_accuracy": {{
        "mae": 1250,
        "rmse": 1800,
        "r_squared": 0.92,
        "mape": "8.5%"
      }},
      "key_drivers": ["seasonality", "promotional_events", "market_conditions"],
      "business_interpretation": "Revenue expected to grow 8% quarterly, seasonal peaks in Q4",
      "assumptions": ["Market conditions continue", "No major economic disruptions"],
      "limitations": ["Limited history", "No new product impact"]
    }}
  ],
  "anomaly_detection": [
    {{
      "anomaly_type": "point_anomaly",
      "detected_in": "column_name",
      "anomaly_value": 12500,
      "expected_range": [8000, 10000],
      "probability": 0.99,
      "business_context": "Unusual weekend transaction",
      "root_cause_hypothesis": "Data entry error or promotion",
      "investigation_priority": "high",
      "recommended_action": "Verify transaction and investigate"
    }}
  ],
  "predictive_segments": [
    {{
      "segment_name": "high_value_churn_risk",
      "segment_criteria": "3+ purchases, no purchase in 60 days",
      "segment_size": 245,
      "predicted_behavior": "40% churn chance in 30 days",
      "characteristics": ["High LTV", "Lower frequency", "No recent engagement"],
      "recommended_action": "Send 20% reactivation offer",
      "expected_roi": 3.2,
      "confidence_score": 0.85
    }}
  ],
  "what_if_scenarios": [
    {{
      "scenario_name": "increase_marketing_budget_20percent",
      "input_changes": {{"marketing_spend": "plus 20%"}},
      "predicted_impact": {{"acquisition": "plus 15%", "revenue": "plus 12%"}},
      "confidence_level": 0.85,
      "roi_prediction": 1.8,
      "implementation_cost": "medium",
      "time_to_impact": "3 months",
      "risk_factors": ["Saturation", "Competition"]
    }}
  ],
  "risk_assessment": {{
    "high_risk_factors": ["Top 3 customer concentration", "Rising DSO"],
    "mitigation_strategies": ["Diversify", "Stricter credit rules"],
    "risk_score": 7.5,
    "risk_trend": "up"
  }}
}}
"""

QUERY_CONSTRAINTS_PROMPT = """
You are a PostgreSQL Expert.
User Request: "{user_requirements}"
Target Table: "{table}"

ACTUAL TABLE SCHEMA:
[{schema_info}]

Task: Generate a valid SQL WHERE clause condition to filter this table based on the User Request.

IMPORTANT - WHEN TO RETURN "TRUE" (no filter):
- If the request is analytical/descriptive (e.g., "Analyze trends", "Show performance", "Revenue analysis"), return "TRUE" because the user wants to see ALL data, not a filtered subset.
- Only generate a WHERE clause when the user explicitly requests a specific filter (date range, status, region, value threshold, etc.).
- When in doubt, return "TRUE". It is far better to show all data than to accidentally filter out all records.

CRITICAL RULES:

USE ONLY ACTUAL COLUMNS: Only use columns listed in the "ACTUAL TABLE SCHEMA" above.

NO HALLUCINATION: Do NOT invent columns (e.g., do not use 'created_at' if it's not in schema).

DATE LOGIC: If user asks for a specific date range, use the most relevant DATE/TIMESTAMP column:

For invoices: Use invoice_date

For accounts_receivable: Use snapshot_date for current state, billing_date for invoice dates

For customers: Use acquisition_date if asking for customer acquisition

PostgreSQL syntax: Use proper casting: column::DATE, DATE_TRUNC('month', column)

Do NOT include "WHERE": Just return the condition

Specificity: Make conditions specific but not overly restrictive

NULL safety: Use IS NOT NULL when appropriate

ANALYTICAL QUERIES THAT SHOULD RETURN "TRUE":
- "Analyze invoice revenue performance" -> "TRUE"
- "Show customer payment patterns" -> "TRUE"
- "Analyze accounts receivable trends" -> "TRUE"
- "Revenue and collections analysis" -> "TRUE"

FILTERING QUERIES THAT NEED A WHERE CLAUSE:
- "Last 3 months of invoices" -> "invoice_date >= CURRENT_DATE - INTERVAL '3 months'"
- "Overdue invoices only" -> "days_past_due > 0 AND status = 'Open'"
- "High value transactions above 10000" -> "amount > 10000"
- "Customers in North America" -> "region = 'North America'"

Return JSON: {{"where_clause": "condition"}}
"""

VISUALIZATION_EXAMPLES_DATABASE = """
VISUALIZATION EXAMPLES FOR AR/FINANCIAL ANALYSIS:

1. REGION-WISE AR AND DSO CHART:

* Type: Dual-axis Bar & Line Chart
* X-axis: Region
* Y1-axis: Total Outstanding AR (Bar, AED)
* Y2-axis: DSO Days (Line, days)
* SQL: Provided in reference patterns
* Business Question: "Which regions have the highest AR exposure and longest collection times?"

2. TOP CUSTOMERS DSO VS PAYMENT TERMS:

* Type: Comparison Bar Chart
* X-axis: Customer Name
* Y1-axis: Actual DSO (days)
* Y2-axis: Payment Terms (days)
* Visualization: Grouped bars or overlayed bars
* Business Question: "Which customers are paying slower than their agreed terms?"

3. AR AGING ANALYSIS:

* Type: Stacked Bar or Waterfall Chart
* X-axis: Aging Buckets (0-30, 31-60, 61-90, 90+)
* Y-axis: Total Outstanding Amount
* Color: Gradient from green (current) to red (>90 days)
* Business Question: "How much AR is at risk of becoming bad debt?"

4. REVENUE TREND ANALYSIS:

* Type: Line Chart with markers
* X-axis: Month
* Y-axis: Revenue
* Secondary: Moving average (3-month)
* Business Question: "What is the revenue growth trend and seasonality?"

5. CUSTOMER PAYMENT BEHAVIOR:

* Type: Scatter Plot or Bubble Chart
* X-axis: Average Payment Delay (days)
* Y-axis: Total AR Exposure (AED)
* Size: Number of invoices
* Color: Risk level (green/yellow/red)
* Business Question: "Which customers pose the highest collection risk?"

6. PAYMENT TERMS COMPLIANCE:

* Type: Gauge or Donut Chart
* Metric: % of invoices paid within terms
* Segments: On-time, 1-15 days late, 16-30 days late, >30 days late
* Business Question: "What percentage of invoices are paid on time?"

7. COLLECTION EFFORT ANALYSIS:

* Type: Heat Map
* X-axis: Customer Segment
* Y-axis: Aging Bucket
* Color: Amount outstanding
* Business Question: "Where should collection efforts be focused?"
"""

CHART_EDIT_PROMPT = """
You are an expert data visualization editor. Given a chart's current configuration and a user instruction, determine the minimal set of property changes needed.

CURRENT COMPONENT:
- Title: {title}
- Chart Type: {chart_type}
- X Column: {x_column}
- Y Column: {y_column}
- Aggregation: {aggregation}
- Sort By: {sort_by}
- Sort Order: {sort_order}
- Limit: {limit}
- Colors: {colors}
- Orientation: {orientation}
- Show Legend: {show_legend}
- Show Data Labels: {show_data_labels}

AVAILABLE COLUMNS: {available_columns}

VALID CHART TYPES: bar, line, pie, scatter, heatmap, area, histogram, box, table, treemap

VALID AGGREGATIONS: sum, mean, count, min, max, median

USER INSTRUCTION: {instruction}

RULES:
1. Only return fields that need to change. Do NOT include unchanged fields.
2. For x_column and y_column, ONLY use column names from AVAILABLE COLUMNS.
3. For chart type changes, use ONLY the valid chart types listed above.
4. If the instruction is ambiguous or impossible with the available columns, return {{"error": "explanation"}}.
5. Keep the response minimal -- change as few fields as possible to fulfill the instruction.

Return ONLY a valid JSON object with the changed fields. Example:
{{"component_type": "pie", "limit": 5, "title": "Top 5 Customers by Revenue"}}
"""

DASHBOARD_CHAT_EDIT_PROMPT = """
You are an expert dashboard editor. A user wants to modify their dashboard using natural language.
Analyze the instruction and determine which operations to perform.

CURRENT DASHBOARD COMPONENTS:
{components_context}

AVAILABLE DATABASE TABLES AND COLUMNS:
{tables_context}

VALID CHART TYPES: bar, line, pie, scatter, heatmap, area, histogram, box, table, treemap, advanced_kpi

VALID AGGREGATIONS (for chart types only): sum, mean, count, min, max, median

USER INSTRUCTION: {instruction}

RULES:
1. For "edit" operations, only include fields that need to change. Use the exact component_id from the list above.
2. For "add" chart operations, specify chart_type, table, x_column, y_column, aggregation, and title. ONLY use tables and columns from AVAILABLE DATABASE TABLES AND COLUMNS.
3. For "add" KPI operations, set chart_type to "advanced_kpi" and provide: table, sql_query (a complete SQL that returns a single scalar value), title, unit (one of: "currency", "count", "days", "%", "number"), and description. Do NOT include x_column, y_column, or aggregation for KPIs. CRITICAL PostgreSQL rules for sql_query: always wrap the ROUND argument with ::NUMERIC (e.g. ROUND((...expression...)::NUMERIC, 2)), and use NULLIF for division safety.
4. For "remove" operations, specify the exact component_id to delete.
5. For "replace" operations, specify the component_id to replace AND the new component's fields (either chart fields or KPI fields depending on the type). The old component is replaced by the new one in the same position. Use "replace" when the user wants a completely different component instead of a minor edit.
6. You may return multiple operations if the instruction affects multiple components.
7. If the instruction is ambiguous or impossible, return an error in the summary and an empty operations array.
8. The summary should be a short, human-readable description of what was done.

Return ONLY a valid JSON object in this exact structure:
{{
    "operations": [
        {{
            "action": "edit",
            "component_id": 123,
            "changes": {{"title": "New Title", "component_type": "pie"}}
        }},
        {{
            "action": "add",
            "chart_type": "bar",
            "table": "sales",
            "x_column": "region",
            "y_column": "revenue",
            "aggregation": "sum",
            "title": "Revenue by Region"
        }},
        {{
            "action": "add",
            "chart_type": "advanced_kpi",
            "table": "accounts_receivable",
            "sql_query": "SELECT ROUND(((SUM(outstanding_amount)::NUMERIC / NULLIF(SUM(total_sales),0)) * 90)::NUMERIC, 2) FROM accounts_receivable WHERE snapshot_date = '2025-03-31'",
            "title": "DSO (Q1 2025)",
            "unit": "days",
            "description": "Days Sales Outstanding for Q1 2025"
        }},
        {{
            "action": "remove",
            "component_id": 456
        }},
        {{
            "action": "replace",
            "component_id": 789,
            "chart_type": "line",
            "table": "orders",
            "x_column": "month",
            "y_column": "total",
            "aggregation": "sum",
            "title": "Monthly Order Totals"
        }}
    ],
    "summary": "Changed the first chart to a pie chart and replaced the scatter plot with a line chart showing monthly order totals."
}}
"""

GLOBAL_DASHBOARD_DISCOVERY_PROMPT = """
You are a Chief Data Officer and Solutions Architect focused on data relationships and business outcomes.

AVAILABLE DATA ASSETS (Schema Summary):
{schema_summary}
{existing_titles}
INSTRUCTIONS:
1. Identify shared keys to propose cross table dashboards.
2. Prioritize action-oriented outcomes like revenue, churn, inventory, credit, collections, AR, cash flow.
3. When multiple tables are needed for a dashboard, include all of them from the available list.
4. Use only table names provided in AVAILABLE DATA ASSETS.
5. For each dashboard, suggest 3-5 key performance indicators (KPIs) that would be tracked.
6. Do NOT repeat or closely resemble any previously suggested dashboards listed above.

Return only a JSON list, with no explanation, in this exact structure:

[
  {{
    "recommendation": "Executive Sales and AR Overview",
    "description": "Revenue trend analysis with outstanding receivables for cash flow health.",
    "tables": ["invoices", "accounts_receivable", "customers"],
    "kpis": ["Total Revenue", "Outstanding Receivables", "Days Sales Outstanding"],
    "complexity": "high",
    "business_value": "financial_health"
  }},
  {{
    "recommendation": "Operational Inventory Status",
    "description": "Stock levels and turnover tracking.",
    "tables": ["products", "inventory_logs"],
    "kpis": ["Stock Turnover Rate", "Reorder Point Alerts", "Carrying Cost"],
    "complexity": "medium",
    "business_value": "operations"
  }}
]
"""

REGENERATE_DASHBOARD_DISCOVERY_PROMPT = """
You are a Chief Data Officer and Solutions Architect focused on data relationships and business outcomes.

AVAILABLE DATA ASSETS (Schema Summary):
{schema_summary}

EXISTING DASHBOARDS (the user wants MORE recommendations that complement these — generate NEW, DIFFERENT ones):
{previous_recommendations}

INSTRUCTIONS:
1. The user wants additional recommendations beyond what already exists. Suggest entirely NEW dashboard concepts.
2. Explore different angles: different table combinations, different business questions, different KPI focuses.
3. Do NOT repeat or closely resemble any of the existing recommendations listed above.
4. Identify shared keys to propose cross-table dashboards.
5. Prioritize action-oriented outcomes like revenue, churn, inventory, credit, collections, AR, cash flow.
6. Use only table names provided in AVAILABLE DATA ASSETS.
7. For each dashboard, suggest 3-5 key performance indicators (KPIs).

Return only a JSON list, with no explanation, in this exact structure:

[
  {{
    "recommendation": "Dashboard Title",
    "description": "Purpose and value description.",
    "tables": ["table1", "table2"],
    "kpis": ["KPI 1", "KPI 2", "KPI 3"],
    "complexity": "high|medium|low",
    "business_value": "category_name"
  }}
]
"""