"""Seed local SQLite DB for InsightPilot backend (staging_improvements180301)."""
import os
import sys
import random
import uuid
from datetime import datetime, timedelta, date
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent / "backend"
os.chdir(BACKEND)
sys.path.insert(0, str(BACKEND))

from database.session import engine, SessionLocal
from database.base import Base
import database.registry  # noqa: F401
from auth.models import User

# Models
from core_data_transformation.models import (
    Customer, Invoice, AccountsReceivable, DataIngestionLog, DataSource,
    UnifiedFinancialRecord, IngestionTask, IngestionTaskStatus,
)
from core_data_transformation.models_extended import (
    InvoiceLine, Supplier, APInvoice, AccountsPayable, PurchaseRegister,
    Employee, SalesOrder, PurchaseOrder, InventoryItem, GLAccount, PurchaseOrderLine,
)
from interactive_dashboard.models import (
    Dashboard, DashboardComponent, DashboardRecommendation, DashboardCreationTask,
    DashboardTaskStatus, DashboardSnapshot,
)
from pdpl_compliance.models import DataConsent, DataRetention, PDPLComplianceLog, DataMaskingLog
from security_audit.models import (
    SecurityEvent, AccessLog, ThreatIntelligence, SecurityIncident, ComplianceControl,
    AuditLog, Vulnerability, SecurityPolicy, ThirdPartyRisk, EncryptionKey,
    PenetrationTest, BehavioralAnomaly, ZeroTrustRule, ThreatIntelligenceFeed,
    SecurityTraining, DataClassificationLog,
)
from predictive_analytics.models import (
    ForecastModel, Prediction, RiskAssessment, ModelPerformance, ScenarioAnalysis,
)
from ethical_ai.models import BiasTest, ModelAudit, EthicsCompliance
from nlp_interface.models import (
    ConversationSession, ChatMessage, NLPQueryLog, NLPQueryTask, NLPQueryTaskStatus,
)

random.seed(42)
NOW = datetime(2026, 6, 30, 10, 0, 0)

db = SessionLocal()

# ---------------------------------------------------------------------------
# Clear all data tables except users and companies, so the seed is repeatable
# ---------------------------------------------------------------------------
PRESERVE = {"users", "companies"}
meta = Base.metadata
tables = [t for t in meta.sorted_tables if t.name not in PRESERVE]
with engine.begin() as conn:
    for t in reversed(tables):
        conn.execute(t.delete())
print(f"Cleared {len(tables)} tables")

admin = db.query(User).filter(User.email == "demo@neuralledger.co").first()
assert admin is not None, "admin user missing"
UID = admin.id

# ---------------------------------------------------------------------------
# Ingestion log + data source
# ---------------------------------------------------------------------------
log = DataIngestionLog(
    user_id=UID,
    file_name="seed_financials.xlsx",
    source_type="excel",
    source_system="ERP",
    business_unit="Finance",
    status="completed",
    schema_mapping={"customers": "Customer", "invoices": "Invoice"},
    rows_processed=120,
    rows_inserted=120,
    quality_score=0.97,
    anomalies_detected=1,
    started_at=NOW - timedelta(hours=2),
    completed_at=NOW - timedelta(hours=1),
)
db.add(log)
db.flush()

ds = DataSource(
    name="Local ERP",
    source_type="database",
    connection_string="sqlite:///./finance_ai.db",
    sync_frequency="daily",
    is_active=True,
    last_sync=NOW - timedelta(days=1),
    schema_mapping={"default": "customers"},
)
db.add(ds)

# ---------------------------------------------------------------------------
# Customers
# ---------------------------------------------------------------------------
regions = ["Dubai", "Abu Dhabi", "Riyadh", "Doha", "Muscat"]
industries = ["Retail", "Logistics", "Manufacturing", "Technology", "Healthcare"]
customers = []
for i in range(1, 9):
    c = Customer(
        id_external=f"CUST-{i:03d}",
        ingestion_log_id=log.id,
        source_system_id="ERP",
        name=f"Customer {i} LLC",
        address=f"Street {i}, Building {i}",
        city=regions[i % len(regions)],
        region=regions[i % len(regions)],
        country="UAE",
        email=f"contact{i}@customer{i}.example",
        phone=f"+9715000000{i}",
        document_currency="AED",
        credit_limit=100000.0 + i * 25000,
        payment_terms="Net 30",
        payment_terms_days=30,
        risk_category=["Low", "Medium", "High"][i % 3],
        business_unit="Finance",
        industry=industries[i % len(industries)],
        customer_segment=["Enterprise", "SMB"][i % 2],
        is_active=True,
        salesperson_name=["Alice", "Bob", "Carol"][i % 3],
        acquisition_date=NOW - timedelta(days=300 + i),
    )
    db.add(c)
    customers.append(c)
db.flush()

# ---------------------------------------------------------------------------
# Suppliers / employees / inventory / GL
# ---------------------------------------------------------------------------
suppliers = []
for i in range(1, 5):
    s = Supplier(
        id_external=f"SUP-{i:03d}",
        ingestion_log_id=log.id,
        source_system_id="ERP",
        name=f"Supplier {i} Trading",
        contact_email=f"sales@supplier{i}.example",
        contact_phone=f"+971400000{i}",
        region=regions[i % len(regions)],
        country="UAE",
        business_type="Wholesale",
        preferred_currency="AED",
        payment_terms="Net 45",
        supplier_status="Active",
        is_active=True,
        risk_category=["Low", "Medium"][i % 2],
    )
    db.add(s)
    suppliers.append(s)
db.flush()

for i in range(1, 7):
    db.add(Employee(
        id_external=f"EMP-{i:03d}",
        ingestion_log_id=log.id,
        first_name=f"First{i}",
        last_name=f"Last{i}",
        full_name=f"Employee {i}",
        email=f"emp{i}@neuralledger.co",
        employee_type="Full-time",
        position=["Analyst", "Manager", "Director"][i % 3],
        department=["Finance", "Sales", "Operations"][i % 3],
        location="Dubai",
        status="Active",
        hire_date=NOW - timedelta(days=400 + i * 20),
        base_salary=12000.0 + i * 1500,
        company_code="NL01",
    ))

items = []
for i in range(1, 6):
    it = InventoryItem(
        item_id=f"SKU-{i:03d}",
        name=f"Product {i}",
        sku=f"SKU-{i:03d}",
        category=["Hardware", "Software", "Services"][i % 3],
        location="Warehouse A",
        supplier_id=suppliers[i % len(suppliers)].id,
        quantity_on_hand=50 + i * 10,
        quantity_reserved=5,
        cost=100.0 * i,
        price=150.0 * i,
        total_amount=150.0 * i * (50 + i * 10),
        is_active=True,
        unit_of_measure="PCS",
    )
    db.add(it)
    items.append(it)

gl_accounts = [
    GLAccount(gl_account_code="1000", gl_account_name="Cash", account_type="Asset", is_bs_account=True),
    GLAccount(gl_account_code="4000", gl_account_name="Revenue", account_type="Revenue", is_pl_account=True),
    GLAccount(gl_account_code="5000", gl_account_name="Cost of Sales", account_type="Expense", is_pl_account=True),
]
db.add_all(gl_accounts)

# ---------------------------------------------------------------------------
# Invoices + lines + AR
# ---------------------------------------------------------------------------
channels = ["Direct", "Online", "Partner"]
statuses = ["Paid", "Open", "Overdue"]
invoices = []
for i in range(1, 25):
    cust = customers[i % len(customers)]
    inv_date = datetime(2026, (i % 6) + 1, (i % 25) + 1, 9, 0, 0)
    due = inv_date + timedelta(days=30)
    amount = round(5000.0 + (i * 733.17) % 20000, 2)
    tax = round(amount * 0.05, 2)
    st = statuses[i % 3]
    inv = Invoice(
        id_external=f"INV-2026-{i:04d}",
        ingestion_log_id=log.id,
        source_system_id="SALES",
        customer_id=cust.id,
        invoice_date=inv_date,
        due_date=due,
        snapshot_date=NOW,
        status=st,
        fiscal_year=2026,
        complete_flag=True,
        total_amount=amount + tax,
        subtotal_amount=amount,
        balance_due=0.0 if st == "Paid" else round((amount + tax) * (0.3 + (i % 5) * 0.1), 2),
        currency="AED",
        tax_amount=tax,
        vat_rate=5.0,
        sales_channel=channels[i % 3],
        salesperson_name=cust.salesperson_name,
        region=cust.region,
        payment_terms="Net 30",
        payment_terms_days=30,
    )
    db.add(inv)
    db.flush()
    invoices.append(inv)
    for j in range(1, 3):
        qty = j + (i % 3)
        price = round(amount / 2 / qty, 2)
        db.add(InvoiceLine(
            invoice_id=inv.id,
            ingestion_log_id=log.id,
            item_id=f"SKU-00{j}",
            item_name=f"Product {j}",
            description=f"Line {j} for {inv.id_external}",
            transaction_id=f"TXN-{i}-{j}",
            product_category=["Hardware", "Software", "Services"][j],
            quantity=qty,
            unit_price=price,
            line_amount=round(qty * price, 2),
            tax_rate=5.0,
            vat_amount=round(qty * price * 0.05, 2),
        ))

for i, inv in enumerate(invoices[:16], start=1):
    st = ["Open", "Overdue", "Paid"][i % 3]
    outstanding = 0.0 if st == "Paid" else round(inv.total_amount * 0.4, 2)
    db.add(AccountsReceivable(
        customer_id=inv.customer_id,
        invoice_id=inv.id,
        ingestion_log_id=log.id,
        billing_date=inv.invoice_date,
        due_date=inv.due_date,
        amount=inv.total_amount,
        outstanding_amount=outstanding,
        paid_amount=round(inv.total_amount - outstanding, 2),
        tax_amount=inv.tax_amount,
        currency="AED",
        status=st,
        aging_bucket=["0-30", "31-60", "61-90"][i % 3],
        days_past_due=0 if st != "Overdue" else 45,
        dunning_level=0 if st != "Overdue" else 2,
        gl_account="1100",
        company_code="NL01",
        business_unit="Finance",
        invoice_description=f"Receivable for {inv.id_external}",
        snapshot_date=NOW,
        payment_terms="Net 30",
        payment_terms_days=30,
        sales_channel=inv.sales_channel,
        salesperson_name=inv.salesperson_name,
        region=inv.region,
    ))

# ---------------------------------------------------------------------------
# AP + purchase register + orders
# ---------------------------------------------------------------------------
for i in range(1, 13):
    sup = suppliers[i % len(suppliers)]
    amt = round(2000.0 + i * 611.5, 2)
    db.add(AccountsPayable(
        id_external=f"AP-2026-{i:04d}",
        supplier_id=sup.id,
        ingestion_log_id=log.id,
        transaction_date=NOW - timedelta(days=20 + i),
        due_date=NOW + timedelta(days=10 - i),
        amount=amt,
        currency="AED",
        open_amount=0.0 if i % 3 == 0 else round(amt * 0.6, 2),
        paid_amount=amt if i % 3 == 0 else round(amt * 0.4, 2),
        tax_amount=round(amt * 0.05, 2),
        status=["Open", "Paid", "Overdue"][i % 3],
        payment_terms="Net 45",
        reference_number=f"REF-{i:04d}",
        gl_account="2100",
        company_code="NL01",
        aging_bucket=["0-30", "31-60"][i % 2],
        description=f"Payable {i}",
    ))
    db.add(PurchaseRegister(
        id_external=f"PR-2026-{i:04d}",
        ingestion_log_id=log.id,
        supplier_id=sup.id_external,
        supplier_pk_id=sup.id,
        document_type="PO",
        purchasing_organization="NL01",
        company_code="NL01",
        creation_date=date(2026, (i % 6) + 1, 5),
        delivery_date=date(2026, (i % 6) + 2, 5),
        status="Approved",
        payment_terms="Net 45",
        total_amount=amt,
        currency="AED",
        po_number=f"PO-{i:04d}",
        invoice_number=f"SUPINV-{i:04d}",
        quantity_purchased=10 + i,
        unitcost_aed=round(amt / (10 + i), 2),
        linetotal_aed=amt,
        vat_rate=5.0,
        vat_aed=round(amt * 0.05, 2),
    ))

for i in range(1, 9):
    cust = customers[i % len(customers)]
    db.add(SalesOrder(
        id_external=f"SO-2026-{i:04d}",
        ingestion_log_id=log.id,
        customer_id=cust.id,
        source_system="ERP",
        order_date=NOW - timedelta(days=15 + i),
        status=["open", "shipped", "closed"][i % 3],
        channel=channels[i % 3],
        sales_region=cust.region,
        sales_rep=cust.salesperson_name,
        currency="AED",
        subtotal_amount=8000.0 + i * 250,
        tax_amount=round((8000.0 + i * 250) * 0.05, 2),
        total_amount=round((8000.0 + i * 250) * 1.05, 2),
        payment_terms="Net 30",
    ))

for i in range(1, 4):
    db.add(PurchaseOrder(
        id_external=f"PO-2026-{i:04d}",
        supplier_id=suppliers[i % len(suppliers)].id,
        ingestion_log_id=log.id,
        source_system="ERP",
        po_date=NOW - timedelta(days=25 + i),
        status="approved",
        currency="AED",
        total_order_amount=12000.0 + i * 500,
        payment_terms="Net 45",
    ))

# ---------------------------------------------------------------------------
# Unified records
# ---------------------------------------------------------------------------
for i in range(1, 7):
    db.add(UnifiedFinancialRecord(
        ingestion_log_id=log.id,
        source_system="ERP",
        transaction_date=NOW - timedelta(days=i * 5),
        amount=1000.0 * i,
        currency="AED",
        description=f"Unified record {i}",
        entity_type="invoice",
        entity_id=f"INV-2026-{i:04d}",
        additional_data={"region": regions[i % len(regions)]},
    ))

# ---------------------------------------------------------------------------
# Ingestion tasks (one finished, one failed, one queued)
# ---------------------------------------------------------------------------
db.add_all([
    IngestionTask(
        task_id=str(uuid.uuid4()), celery_task_id=str(uuid.uuid4()),
        file_name="seed_done.csv", source_type="csv", source_system="ERP",
        business_unit="Finance", status=IngestionTaskStatus.COMPLETED,
        progress_percentage=100.0, current_step="done", rows_processed=50,
        rows_succeeded=50, rows_failed=0, created_at=NOW - timedelta(hours=3),
        queued_at=NOW - timedelta(hours=3), started_at=NOW - timedelta(hours=3),
        completed_at=NOW - timedelta(hours=2, minutes=50), user_id=UID,
        ingestion_log_id=log.id, task_metadata={"seed": True},
        result_summary={"rows_inserted": 50},
    ),
    IngestionTask(
        task_id=str(uuid.uuid4()), celery_task_id=str(uuid.uuid4()),
        file_name="seed_failed.csv", source_type="csv", source_system="ERP",
        business_unit="Finance", status=IngestionTaskStatus.FAILED,
        progress_percentage=40.0, current_step="mapping", rows_processed=10,
        rows_succeeded=4, rows_failed=6, error_message="Schema mapping failed",
        retry_count=0, max_retries=3, created_at=NOW - timedelta(hours=5),
        user_id=UID, task_metadata={"seed": True},
    ),
    IngestionTask(
        task_id=str(uuid.uuid4()), file_name="seed_queued.csv", source_type="csv",
        source_system="ERP", business_unit="Finance",
        status=IngestionTaskStatus.QUEUED, progress_percentage=0.0,
        current_step="queued", created_at=NOW - timedelta(minutes=30),
        user_id=UID, task_metadata={"seed": True},
    ),
])

# ---------------------------------------------------------------------------
# Dashboards, components, recommendations, tasks, snapshots
# ---------------------------------------------------------------------------
analysis_results = {
    "enhanced_metrics": {"kpis": [
        {"name": "Total Revenue", "value": 325000, "unit": "AED"},
        {"name": "Open Receivables", "value": 180000, "unit": "AED"},
    ]},
    "advanced_visualizations": {"chart_recommendations": [
        {"chart_type": "bar", "title": "Revenue by Region"}
    ]},
    "comprehensive_data_quality": {"overall_score": 0.96},
    "strategic_business_insights": {"key_insights": ["Revenue is steady."]},
}
dash = Dashboard(
    name="Sales Overview",
    description="Seeded sales dashboard",
    layout_config={"layout": "grid", "columns": 12},
    data_filters={"dashboard_type": "financial", "analysis_depth": "standard", "data_source": "database"},
    analysis_results=analysis_results,
    is_public=False,
    created_by=str(UID),
    created_at=NOW - timedelta(days=2),
    updated_at=NOW - timedelta(days=1),
)
db.add(dash)
db.flush()

comp_kpi = DashboardComponent(
    dashboard_id=dash.id,
    component_type="advanced_kpi",
    title="Total Revenue",
    data_source={
        "sql": "SELECT SUM(total_amount) FROM invoices",
        "kpi_data": {"calculated_value": 325000, "value_formatted": "AED 325,000", "visualization_type": "number", "unit": "AED"},
    },
    visualization_config={"type": "kpi", "unit": "AED"},
    position={"x": 0, "y": 0, "w": 3, "h": 2},
    created_by=str(UID),
)
comp_bar = DashboardComponent(
    dashboard_id=dash.id,
    component_type="bar",
    title="Revenue by Region",
    data_source={
        "sql": "SELECT region, SUM(total_amount) AS revenue FROM invoices GROUP BY region",
        "x_column": "region",
        "y_column": "revenue",
    },
    visualization_config={"x_column": "region", "y_column": "revenue", "title": "Revenue by Region"},
    position={"x": 3, "y": 0, "w": 6, "h": 4},
    created_by=str(UID),
)
db.add_all([comp_kpi, comp_bar])

db.add(DashboardCreationTask(
    id=str(uuid.uuid4()), user_id=UID, dashboard_id=dash.id,
    status=DashboardTaskStatus.SUCCESS, progress=100, current_step="Completed",
    total_steps=4, table_names=["invoices", "customers"], dashboard_name="Sales Overview",
    sample_size=50000, result={"dashboard_id": dash.id},
    created_at=NOW - timedelta(days=2), started_at=NOW - timedelta(days=2),
    completed_at=NOW - timedelta(days=2, hours=-1),
))
db.add_all([
    DashboardRecommendation(
        user_id=UID, recommendation="Customer Profitability Dashboard",
        description="Margin by customer and segment",
        tables=["customers", "invoices", "invoice_lines"], kpis=["Gross Margin", "Revenue"],
        complexity="medium", business_value="profitability", created_at=NOW - timedelta(days=1),
    ),
    DashboardRecommendation(
        user_id=UID, recommendation="Accounts Receivable Aging",
        description="Track overdue receivables by aging bucket",
        tables=["accounts_receivable", "customers"], kpis=["DSO", "Overdue %"],
        complexity="low", business_value="cash_flow", created_at=NOW - timedelta(hours=12),
    ),
])
db.add(DashboardSnapshot(
    dashboard_id=dash.id, name="Initial snapshot", description="Seeded snapshot",
    snapshot_data=analysis_results, version=1, created_by=str(UID),
))

# ---------------------------------------------------------------------------
# PDPL
# ---------------------------------------------------------------------------
consent = DataConsent(
    user_id=str(UID), consent_type="marketing", consent_given=True,
    consent_date=NOW - timedelta(days=30), expiration_date=NOW + timedelta(days=330),
    purpose="Marketing communications", data_categories=["email", "name"],
    version="1.0", created_by="system", created_at=NOW - timedelta(days=30),
    updated_at=NOW - timedelta(days=30),
)
db.add(consent)
db.flush()
db.add(DataRetention(
    consent_id=consent.id, data_type="customer_data", retention_period_days=365,
    anonymization_required=True, deletion_date=NOW + timedelta(days=365),
    status="active", created_by="system", created_at=NOW - timedelta(days=30),
    updated_at=NOW - timedelta(days=30),
))
db.add_all([
    PDPLComplianceLog(
        action_type="access", user_id=str(UID), data_subject="data-subject-1",
        request_details={"scope": "all"}, response_details={"rows": 3},
        status="completed", completion_date=NOW - timedelta(days=2),
        compliance_score=0.98, created_by="system", created_at=NOW - timedelta(days=3),
        updated_at=NOW - timedelta(days=2),
    ),
    PDPLComplianceLog(
        action_type="deletion", user_id=str(UID), data_subject="data-subject-2",
        request_details={"scope": "marketing"}, response_details={},
        status="processing", compliance_score=0.75, created_by="system",
        created_at=NOW - timedelta(days=1), updated_at=NOW - timedelta(days=1),
    ),
    DataMaskingLog(
        original_data_ref="customers.email", masked_data_ref="masked_customers.email",
        masking_type="anonymize", masking_algorithm="sha256", compliance_level="high",
        created_by="system", created_at=NOW - timedelta(days=2),
    ),
])

# ---------------------------------------------------------------------------
# Security
# ---------------------------------------------------------------------------
db.add_all([
    SecurityEvent(user_id=UID, event_type="user_login", severity="low",
                  description="Seed login event", ip_address="127.0.0.1",
                  user_agent="seed", resolved=True, created_by="system"),
    SecurityEvent(user_id=UID, event_type="failed_login", severity="high",
                  description="Seed failed login", ip_address="10.0.0.5",
                  user_agent="seed", resolved=False, created_by="system"),
    SecurityEvent(user_id=UID, event_type="permission_change", severity="critical",
                  description="Seed permission change", ip_address="10.0.0.6",
                  user_agent="seed", resolved=False, created_by="system"),
    AccessLog(user_id=UID, resource_type="dashboard", resource_id=str(dash.id),
              action="read", ip_address="127.0.0.1", user_agent="seed", success=True,
              details={}, created_by="system"),
    AccessLog(user_id=UID, resource_type="invoice", resource_id="1", action="read",
              ip_address="127.0.0.1", user_agent="seed", success=False, details={},
              created_by="system"),
    AccessLog(user_id=UID, resource_type="report", resource_id="1", action="export",
              ip_address="127.0.0.1", user_agent="seed", success=True, details={},
              created_by="system"),
    ThreatIntelligence(threat_type="phishing", source="feed-a", indicator="bad.example",
                       severity="high", confidence_score=0.9, is_active=True,
                       threat_metadata={"seed": True}, created_by="system"),
    ThreatIntelligence(threat_type="malware", source="feed-b", indicator="evil.example",
                       severity="medium", confidence_score=0.7, is_active=True,
                       threat_metadata={"seed": True}, created_by="system"),
    SecurityIncident(incident_type="unauthorized_access", severity="high", status="open",
                     title="Seed incident", description="Seeded incident",
                     affected_systems=["api"], impact_assessment={"level": "medium"},
                     created_by="system"),
    ComplianceControl(framework="SOC2", control_id="CC6.1", control_name="Logical access",
                      control_description="Seeded control", implementation_status="implemented",
                      compliance_score=90, created_by="system"),
    AuditLog(audit_type="access", user_id=str(UID), action="read", resource_type="dashboard",
             resource_id=str(dash.id), outcome="success", details={}, risk_level="low"),
    Vulnerability(cve_id="CVE-2025-0001", title="Seed vulnerability", description="Seeded",
                  severity="medium", cvss_score="5.3", status="open", created_by="system"),
    SecurityPolicy(policy_name="Access Control Policy", policy_version="1.0",
                   policy_type="access", status="active", content="Seeded policy",
                   created_by="system"),
    ThirdPartyRisk(vendor_name="Cloud Vendor", vendor_type="cloud",
                   service_provided="Hosting", risk_level="low",
                   compliance_status="compliant", created_by="system"),
    EncryptionKey(key_name="db-key", key_type="symmetric", algorithm="AES-256",
                  key_size=256, key_usage="encryption", key_state="active",
                  compliance_status="compliant", created_by="system"),
    PenetrationTest(test_name="Seed pen test", test_type="external", status="completed",
                    target_systems=["api"], tester="seed", created_by="system"),
    BehavioralAnomaly(user_id=str(UID), anomaly_type="unusual_login", severity="medium",
                      confidence_score=0.8, risk_score=0.6,
                      investigation_status="new", created_by="system"),
    ZeroTrustRule(rule_name="Deny by default", rule_type="access", condition={},
                  action="deny", priority=1, enabled=True, created_by="system"),
    ThreatIntelligenceFeed(feed_name="Seed Feed", feed_type="osint", source="internal",
                           update_frequency="hourly", enabled=True,
                           confidence_rating="high", indicators_count=2,
                           created_by="system"),
    SecurityTraining(training_name="Security Awareness", training_type="awareness",
                     target_audience=["all"], status="active", completion_rate=0.85,
                     average_score=88.0, created_by="system"),
    DataClassificationLog(data_identifier="customers.email", data_type="PII",
                          classification_level="confidential",
                          classification_reason="Personal data", confidence_score=0.95,
                          created_by="system"),
])

# ---------------------------------------------------------------------------
# Predictive analytics + ethical AI
# ---------------------------------------------------------------------------
fm1 = ForecastModel(
    name="Cash Flow Prophet", model_type="prophet",
    parameters={"seasonality": "monthly"},
    training_data_range={"start": "2025-01-01", "end": "2026-05-31"},
    performance_metrics={"mae": 120.5, "rmse": 180.2, "r2": 0.92},
    is_active=True, version="1.0", drift_detected=False,
    last_training_date=NOW - timedelta(days=10),
    feature_importance={"month": 0.4, "region": 0.3},
    created_by="system",
)
fm2 = ForecastModel(
    name="Revenue ARIMA", model_type="arima",
    parameters={"order": [1, 1, 1]},
    training_data_range={"start": "2025-01-01", "end": "2026-04-30"},
    performance_metrics={"mae": 200.0, "rmse": 250.0, "r2": 0.85},
    is_active=True, version="2.0", drift_detected=True,
    last_training_date=NOW - timedelta(days=40),
    feature_importance={"quarter": 0.6},
    created_by="system",
)
db.add_all([fm1, fm2])
db.flush()
pred = Prediction(
    model_id=fm1.id, prediction_type="cash_flow",
    forecast_date=NOW + timedelta(days=30),
    prediction_data={"values": [10000, 12000, 15000]},
    confidence_interval={"lower": 9000, "upper": 16000},
    accuracy_score=0.92, scenario_variables={"growth": 0.1},
    explainability_data={"feature_importance": {"month": 0.4}},
    created_by="system",
)
db.add(pred)
db.flush()
db.add_all([
    RiskAssessment(prediction_id=pred.id, assessment_type="monte_carlo",
                   risk_score=0.3, risk_category="low",
                   simulation_results={"p50": 12000, "p95": 16000},
                   sensitivity_analysis={"growth": 0.5},
                   recommendations=["Monitor cash runway"], created_by="system"),
    ModelPerformance(model_id=fm1.id, mae=120.5, mse=14520.0, rmse=180.2,
                     r_squared=0.92, drift_detected=False, training_date=NOW - timedelta(days=10),
                     created_by="system"),
    ModelPerformance(model_id=fm2.id, mae=200.0, mse=40000.0, rmse=250.0,
                     r_squared=0.85, drift_detected=True, training_date=NOW - timedelta(days=40),
                     created_by="system"),
    ScenarioAnalysis(name="Base vs Growth", base_case={"revenue": 100000},
                     scenarios=[{"name": "growth", "revenue": 120000}],
                     comparison_metrics=["revenue"], results={"growth": 1.2},
                     recommendations=["Invest in sales"], created_by="system"),
    BiasTest(model_id="cash-flow-1", test_date=NOW - timedelta(days=5),
             protected_attributes=["gender"], fairness_threshold=0.8,
             overall_fairness_score=0.88, attribute_scores={"gender": 0.88},
             bias_detected=False, recommendations=["No action"], test_data_summary={"n": 100},
             created_by="system", created_at=NOW - timedelta(days=5)),
    ModelAudit(model_id="cash-flow-1", audit_date=NOW - timedelta(days=5),
               audit_scope=["accuracy", "fairness"], regulatory_frameworks=["EU AI Act"],
               component_scores={"accuracy": 0.9, "fairness": 0.88},
               overall_compliance_score=0.89, compliance_status="compliant",
               recommendations=["Keep monitoring"], auditor="seed", created_by="system",
               created_at=NOW - timedelta(days=5)),
    EthicsCompliance(model_id="cash-flow-1", assessment_date=NOW - timedelta(days=5),
                     fairness_score=0.88, transparency_score=0.9, accountability_score=0.85,
                     privacy_score=0.92, overall_score=0.89, compliance_status="compliant",
                     last_audit_date=NOW - timedelta(days=5),
                     next_audit_date=NOW + timedelta(days=175),
                     created_by="system", created_at=NOW - timedelta(days=5),
                     updated_at=NOW - timedelta(days=5)),
])

# ---------------------------------------------------------------------------
# NLP sessions/messages/logs/tasks
# ---------------------------------------------------------------------------
s1 = ConversationSession(
    id=str(uuid.uuid4()), user_id=str(UID), session_title="Revenue question",
    turn_count=1, is_active=True, created_by=str(UID),
    created_at=NOW - timedelta(days=1), updated_at=NOW - timedelta(days=1),
)
s2 = ConversationSession(
    id=str(uuid.uuid4()), user_id=str(UID), session_title="Archived chat",
    turn_count=0, is_active=False, created_by=str(UID),
    created_at=NOW - timedelta(days=5), updated_at=NOW - timedelta(days=5),
)
db.add_all([s1, s2])
db.flush()
db.add_all([
    ChatMessage(session_id=s1.id, role="user", content="What is total revenue?",
                message_order=0, message_uuid=str(uuid.uuid4()), created_at=NOW - timedelta(days=1)),
    ChatMessage(session_id=s1.id, role="assistant", content="Total revenue is AED 325,000.",
                message_order=1, message_uuid=str(uuid.uuid4()), routed_to="sql",
                chat_metadata={"table_data": {"columns": ["revenue"], "rows": [[325000]]}},
                created_at=NOW - timedelta(days=1)),
    NLPQueryLog(user_id=str(UID), query_text="What is total revenue?", intent="revenue",
                confidence_score=0.95, response_text="Total revenue is AED 325,000.",
                entities_detected={"metric": "revenue"}, sql_generated="SELECT SUM(total_amount) FROM invoices",
                processing_time_ms=420, conversation_id=s1.id, created_by=str(UID),
                created_at=NOW - timedelta(days=1)),
    NLPQueryLog(user_id=str(UID), query_text="Top customers", intent="ranking",
                confidence_score=0.9, response_text="Top customer is Customer 1.",
                entities_detected={"dimension": "customer"}, sql_generated="SELECT name FROM customers LIMIT 5",
                processing_time_ms=380, conversation_id=s1.id, created_by=str(UID),
                created_at=NOW - timedelta(hours=12)),
])
db.add(NLPQueryTask(
    id=str(uuid.uuid4()), user_id=str(UID), session_id=s1.id,
    query_text="What is total revenue?", status=NLPQueryTaskStatus.COMPLETED,
    progress=100, current_step="Completed", result={"answer": "AED 325,000"},
    created_at=NOW - timedelta(days=1), started_at=NOW - timedelta(days=1),
    completed_at=NOW - timedelta(days=1),
))

db.commit()
print("Seed complete.")
print("admin user id:", UID)
print("dashboard id:", dash.id, "components:", comp_kpi.id, comp_bar.id)
print("forecast model ids:", fm1.id, fm2.id, "prediction id:", pred.id)
print("session ids:", s1.id, s2.id)
db.close()
