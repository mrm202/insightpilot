# core_data_transformation/constants.py
from typing import Dict, List, Set, Any
import re

# =============================================================================
# SYSTEM CONSTANTS & CONFIGURATION
# =============================================================================

SYSTEM_CONFIG: Dict[str, Any] = {
    "debug_mode": False,
    "log_level": "INFO",
    "enable_ai_mapping": True,
    "enable_auto_schema": True,
    "enable_validation": True,
    "enable_data_cleaning": True,
    "default_timezone": "UTC",
    "default_currency": "AED",
    "default_date_format": "%Y-%m-%d",
    "default_datetime_format": "%Y-%m-%d %H:%M:%S",
    "max_entities_per_ingestion": 2,  # Strict constraint: Max 2 tables per file
    "sample_size_for_ai": 20,
    "max_retries_for_ai": 3
}

QUALITY_THRESHOLDS: Dict[str, float] = {
    "min_completeness": 0.95,
    "max_null_percentage": 0.05,
    "min_unique_percentage": 0.01,
    "max_duplicate_percentage": 0.01,
    "data_type_consistency": 0.99,
    "schema_adherence": 0.90
}

# =============================================================================
# DATABASE & SCHEMA EXCLUSIONS
# =============================================================================

AI_TABLE_BLACKLIST: Set[str] = {
    'unified_financial_records',
    'ingestion_logs',
    'data_quality_reports',
    # --- Infrastructure & Migrations ---
    "alembic_version",
    "sqlite_sequence",
    "sqlite_stat1",
    "spatial_ref_sys",
    "pg_stat_statements",
    
    # --- Authentication & Users (Security Risk) ---
    "users",
    "roles",
    "permissions",
    "user_preferences",
    "user_sessions",
    "password_resets",
    "api_keys",

    # --- Data Pipeline Internals (The engine itself) ---
    "data_ingestion_logs",
    "ingestion_tasks",
    "schema_mappings_db",
    "data_sources",
    "data_transformations",
    "transformation_rules",
    "failed_jobs",
    "job_history",

    # --- Task Queue / Async Workers ---
    "celery_taskmeta",
    "celery_tasksetmeta",
    "background_tasks",
    "worker_status",

    # --- Logging & Auditing ---
    "audit_logs",
    "access_logs",
    "error_logs",
    "system_events",
    "api_request_logs",

    # --- Dashboard & UI Metadata ---
    "dashboards",
    "dashboard_components",
    "dashboard_layouts",
    "dashboard_snapshots",
    "saved_reports",
    "ui_settings",

    # --- AI & ML Artifacts ---
    "model_registry",
    "ai_prompts",
    "vector_store",
    "embeddings_cache",
    "conversation_sessions",
    "ai_feedback_loops"
}

# =============================================================================
# FIELD MAPPINGS & ALIASES
# =============================================================================

FIELD_ALIASES: Dict[str, List[str]] = {
    "id_external": [
        "id", "customer_id", "supplier_id", "item_id", "product_id", "external_id", 
        "code", "number", "account_code", "employee_id", "reference", "customerid", 
        "customer_code", "cust_id", "customer #", "product_code", "sku", "item_code", 
        "material_code", "part_number", "identifier", "key", "ref", "uid", "uuid",
        "entity_id", "record_id", "sys_id"
    ],
    "name": [
        "customer_name", "supplier_name", "item_name", "product_name", "description", 
        "title", "account_name", "employee_name", "full_name", "cust_name", "customer",
        "productname", "item", "product", "material_description", "label", "company_name",
        "vendor_name", "client_name", "display_name"
    ],
    "number": [
        "invoice_number", "invoice_no", "inv_no", "invoicenum", "invoicenumber", "invoice #",
        "order_number", "po_number", "so_number", "reference_no", "doc_num"
    ],
    "date": [
        "invoice_date", "issue_date", "trans_date", "invoicedate", "inv date", "txn_date", 
        "posting_date", "document_date", "created_at", "timestamp", "order_date", 
        "payment_date", "shipping_date", "receipt_date", "snapshot_date", "report_date"
    ],
    "total_amount": [
        "total_invoice_amount_aed", "totalinvoiceamountaed", "amount", "grand_total", 
        "invoice amount", "original_invoice_amount", "total_value", "value", "total", 
        "price", "cost", "balance", "net_amount", "gross_amount", "invoice_amount", "sum",
        "total_cost", "final_amount", "transaction_amount"
    ],
    "vat_rate": [
        "vat_rate_percent", "vatratepercent", "tax_rate", "vat_percent", "vat %", "tax_pct",
        "gst_rate", "sales_tax_rate"
    ],
    "tax_amount": [
        "vat_amount_aed", "vatamountaed", "tax_amount", "vat_amount", "vat", "total tax", 
        "vatamount", "gst_amount", "sales_tax"
    ],
    "customer_id": [
        "customerid", "customer_code", "cust_id", "customer id", "customer #", "client_id", 
        "buyer_id"
    ],
    "salesperson_name": [
        "salespersonname", "sales_person", "sales_rep", "salesperson", "sales rep", 
        "assigned_salesperson", "account_manager", "rep_name", "agent_name"
    ],
    "sales_channel": [
        "saleschannel", "channel", "source", "sales channel", "medium", "platform"
    ],
    "region": [
        "region", "zone", "territory", "location", "area", "market", "geo", "country"
    ],
    "currency": [
        "currency", "curr", "currency_code", "iso_code", "denomination", "fx_code"
    ],
    "transaction_id": [
        "transaction_id", "transactionid", "txn_id", "transaction_ref", "journal_id", "entry_id"
    ],
    "subtotal": [
        "line_amount_aed", "lineamountaed", "sub_total", "net_amount", "amount_before_tax", "taxable_amount"
    ],
    "due_date": [
        "payment_due", "due", "duedate", "maturity_date", "expected_payment_date"
    ],
    "invoice_id": [
        "invoice_number", "invoicenumber", "invoice_no", "doc_number", "invoice #", "ref_invoice", "ar_id"
    ],
    "billing_date": [
        "invoice_date", "date", "billing_date", "issue_date", "doc_date", "statement_date"
    ],
    "invoice_description": [
        "description", "desc", "details", "narrative", "invoice_desc", "memo", "notes", "comment", "remarks"
    ],
    "business_unit": [
        "business_unit", "bu", "division", "segment", "department", "cost_center", "profit_center"
    ],
    "aging_bucket": [
        "aging_bucket", "bucket", "aging", "age_group", "days_overdue_bucket", "arrears_bucket"
    ],
    "days_past_due": [
        "days_past_due", "dayspastdue", "dpd", "days_overdue", "overdue_days", "arrears_days"
    ],
    "open_amount": [
        "outstanding_amount", "outstandingamountaed", "balance_due", "balance", 
        "outstandingamount", "amount_due", "open balance", "remaining_amount"
    ],
    "paid_amount": [
        "amount_paid", "amountpaidtodateaed", "paid", "received", "settled_amount", "collections"
    ],
    "snapshot_date": [
        "snapshot_date", "report_date", "as_of_date", "run_date", "extract_date", "capture_date"
    ],
    "payment_terms_days": [
        "payment_terms_days", "paymenttermsdays", "terms_days", "pay_days", "days", "credit_period"
    ],
    "contact_details": [
        "contact", "phone", "email", "address", "contact_info", "phone_number", "mobile", "details"
    ],
    "credit_limit": [
        "credit_limit_aed", "limit", "credit_amount", "credit_limit_amount", "max_credit"
    ],
    "payment_terms": [
        "payment_terms", "terms", "pay_terms", "payment_terms_code", "term_code"
    ],
    "industry": [
        "industry_type", "sector", "vertical", "market_segment"
    ],
    "is_active": [
        "status", "active", "is_enabled", "customer_status", "state", "condition", 
        "payment_status", "order_status", "approval_status", "is_deleted"
    ],
    "city": [
        "city", "town", "location", "municipality"
    ],
    "email": [
        "e-mail", "mail", "contact_email", "email_address", "work_email"
    ],
    "phone": [
        "tel", "telephone", "mobile", "cell", "contact_number", "phone_number", "office_phone"
    ],
    "address": [
        "addr", "billing_address", "shipping_address", "location", "street", "full_address"
    ],
    "quantity": [
        "qty", "quantity", "units", "count", "volume", "amount_qty"
    ],
    "unit_price": [
        "unit_price_aed", "unitpriceaed", "unitprice", "price", "rate", "cost_per_unit"
    ],
    "line_amount": [
        "line_amount_aed", "lineamountaed", "amount", "total", "line_total", "extended_price", "row_total"
    ],
    "product_category": [
        "productcategory", "category", "item_group", "family", "product_group", "class", "type"
    ],
    "vat_amount": [
        "vat_amount", "vatamount", "line_tax_amount", "tax_value"
    ],
    "quantity_on_hand": [
        "quantity", "qty", "stock", "stock_level", "inventory_level", "available_stock"
    ],
    "total_value": [
        "value", "inventory_value", "total_cost", "asset_value"
    ],
    "tax_id": [
        "vat_number", "trn", "tax_registration_number", "gstin", "tax_code"
    ]
}

# =============================================================================
# TABLE & ENTITY HELPERS
# =============================================================================

TABLE_NAME_MAP: Dict[str, str] = {
    "customer": "customers",
    "supplier": "suppliers", 
    "invoice": "invoices",
    "line_item": "invoice_lines",
    "inventory": "inventory_items",
    "inventory_item": "inventory_items",
    "unified": "unified_financial_records",
    "unified_financial_record": "unified_financial_records",
    "accounts_receivable": "accounts_receivable",
    "accounts_payable": "accounts_payables",
    "purchase_order": "purchase_orders",
    "ap_invoice": "ap_invoices",
    "gl_account": "gl_accounts",
    "journal_header": "journal_headers",
    "journal_line": "journal_lines",
    "fixed_asset": "fixed_assets",
    "goods_receipt": "goods_receipt_notes",
    "hr_cost": "human_resources_costs",
    "employee": "employees",
    "expense": "expenses",
    "sales_order": "sales_orders",
    "invoice_line": "invoice_lines",
    "payment": "payments",
    "transaction": "transactions"
}

HEADER_KEYWORDS: List[str] = [
    'id', 'name', 'date', 'amount', 'total', 'customer', 'invoice', 
    'price', 'quantity', 'description', 'email', 'phone', 'address',
    'number', 'code', 'type', 'status', 'category', 'currency', 
    'created', 'updated', 'value', 'balance', 'reference', 'rate',
    'percent', 'cost', 'qty', 'tax', 'vat', 'discount', 'region',
    'channel', 'salesperson', 'due', 'paid', 'outstanding', 'credit'
]

ENTITY_PATTERN_KEYWORDS: Dict[str, List[str]] = {
    "customer": ["customer", "client", "buyer", "contact", "account", "payer"],
    "invoice": ["invoice", "bill", "inv_no", "due_date", "receipt", "document"],
    "product": ["product", "item", "sku", "material", "part", "good", "service"],
    "employee": ["employee", "staff", "associate", "payroll", "salesperson", "rep"],
    "supplier": ["supplier", "vendor", "provider", "seller", "contractor"],
    "order": ["order", "purchase", "sales", "po", "so", "requisition"],
    "transaction": ["transaction", "payment", "journal", "entry", "ledger", "posting"],
    "inventory": ["stock", "inventory", "warehouse", "quantity", "bin", "location"]
}

TYPE_INFERENCE_PATTERNS: Dict[str, List[str]] = {
    "DECIMAL(15,2)": ['amount', 'price', 'cost', 'total', 'value', 'balance', 'gross', 'net', 'sum', 'limit', 'credit'],
    "DECIMAL(10,4)": ['rate', 'percentage', 'percent', 'ratio', 'margin', 'factor', 'multiplier', 'fx'],
    "INTEGER": ['quantity', 'qty', 'count', 'number', 'limit', 'days', 'age', 'year', 'month', 'week', 'id', 'rank'],
    "BIGINT": ['id', 'serial', 'reference', 'code', 'barcode', 'upc', 'ean'],
    "BOOLEAN": ['is_', 'has_', 'flag', 'status_bool', 'active', 'enabled', 'valid', 'approved', 'verified'],
    "TIMESTAMP": ['date', 'time', 'timestamp', 'created', 'updated', 'at', 'dob', 'modified', 'snapshot', 'posted', 'due'],
    "DATE": ['date_', '_date', 'dob', 'birthdate', 'deadline'],
    "VARCHAR(100)": ['code', 'type', 'status', 'category', 'currency', 'zone', 'region', 'country', 'city', 'state'],
    "TEXT": ['description', 'note', 'comment', 'details', 'remarks', 'narrative', 'explanation', 'memo']
}

VALIDATION_PATTERNS: Dict[str, str] = {
    'email': r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$',
    'phone': r'^[\+]?[\s\-\(\.)0-9]{7,20}$',
    'date_iso': r'^\d{4}-\d{2}-\d{2}(T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})?)?$',
    'date_us': r'^\d{2}/\d{2}/\d{4}$',
    'date_eu': r'^\d{2}\.\d{2}\.\d{4}$',
    'numeric': r'^-?\d+(,\d{3})*(\.\d+)?$',
    'currency': r'^[$€£¥]?-?\d+(,\d{3})*(\.\d{2})?$',
    'percentage': r'^\d+(\.\d+)?%$',
    'boolean': r'^(true|false|yes|no|1|0|t|f|y|n)$'
}

# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def get_table_name(entity_name: str) -> str:
    """
    Standardizes entity name to database table name.
    Example: 'Invoice Line' -> 'invoice_lines'
    """
    entity_name_lower = entity_name.lower().strip()
    
    if entity_name_lower in TABLE_NAME_MAP:
        return TABLE_NAME_MAP[entity_name_lower]
    
    # Heuristic pluralization
    s1 = re.sub('(.)([A-Z][a-z]+)', r'\1_\2', entity_name)
    s2 = re.sub('([a-z0-9])([A-Z])', r'\1_\2', s1).lower()
    s3 = re.sub(r'[^a-z0-9_]', '_', s2)
    s3 = re.sub(r'_+', '_', s3)
    
    if s3.endswith('y') and not s3.endswith(('ay', 'ey', 'iy', 'oy', 'uy')):
        s3 = s3[:-1] + 'ies'
    elif s3.endswith(('s', 'x', 'z', 'ch', 'sh')):
        s3 += 'es'
    elif not s3.endswith('s'):
        s3 += 's'
    
    return s3

def get_required_fields(entity_type: str) -> List[str]:
    """Returns mandatory fields for a given entity type."""
    # This can be expanded to look up definition dictionaries
    return ["id_external", "ingestion_log_id"]