"""Add demo dashboards/NLP/compliance rows on top of the real financial seed data."""
import os
import sys
import uuid
from datetime import datetime, timedelta
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent / "backend"
os.chdir(BACKEND)
sys.path.insert(0, str(BACKEND))

from database.session import SessionLocal
import database.registry  # noqa: F401
from auth.models import User
from core_data_transformation.models import DataIngestionLog, DataSource, IngestionTask, IngestionTaskStatus
from interactive_dashboard.models import (
    Dashboard, DashboardComponent, DashboardRecommendation, DashboardCreationTask,
    DashboardTaskStatus, DashboardSnapshot,
)
from pdpl_compliance.models import DataConsent, DataRetention, PDPLComplianceLog, DataMaskingLog
from security_audit.models import SecurityEvent, AccessLog, ThreatIntelligence
from predictive_analytics.models import ForecastModel, Prediction, ModelPerformance
from ethical_ai.models import BiasTest, ModelAudit, EthicsCompliance
from nlp_interface.models import ConversationSession, ChatMessage, NLPQueryLog, NLPQueryTask, NLPQueryTaskStatus

NOW = datetime(2026, 6, 30, 10, 0, 0)
db = SessionLocal()
admin = db.query(User).filter(User.email == "demo@neuralledger.co").first()
UID = admin.id


def add_if_empty(model, objects):
    if db.query(model).count() == 0:
        db.add_all(objects)


# Ingestion log + source + tasks
log = None
if db.query(DataIngestionLog).count() == 0:
    log = DataIngestionLog(user_id=UID, file_name="seed_financials.xlsx", source_type="excel",
                           source_system="ERP", business_unit="Finance", status="completed",
                           rows_processed=120, rows_inserted=120, quality_score=0.97,
                           anomalies_detected=1, started_at=NOW - timedelta(hours=2),
                           completed_at=NOW - timedelta(hours=1))
    db.add(log)
    db.flush()
else:
    log = db.query(DataIngestionLog).first()
add_if_empty(DataSource, [DataSource(name="Local ERP", source_type="database",
                                      connection_string="sqlite:///./finance_ai.db",
                                      sync_frequency="daily", is_active=True,
                                      last_sync=NOW - timedelta(days=1))])
if db.query(IngestionTask).count() == 0:
    db.add_all([
        IngestionTask(task_id=str(uuid.uuid4()), celery_task_id=str(uuid.uuid4()),
                      file_name="seed_done.csv", source_type="csv", source_system="ERP",
                      business_unit="Finance", status=IngestionTaskStatus.COMPLETED,
                      progress_percentage=100.0, current_step="done", rows_processed=50,
                      rows_succeeded=50, rows_failed=0, created_at=NOW - timedelta(hours=3),
                      queued_at=NOW - timedelta(hours=3), started_at=NOW - timedelta(hours=3),
                      completed_at=NOW - timedelta(hours=2, minutes=50), user_id=UID,
                      ingestion_log_id=log.id, task_metadata={"seed": True},
                      result_summary={"rows_inserted": 50}),
        IngestionTask(task_id=str(uuid.uuid4()), celery_task_id=str(uuid.uuid4()),
                      file_name="seed_failed.csv", source_type="csv", source_system="ERP",
                      business_unit="Finance", status=IngestionTaskStatus.FAILED,
                      progress_percentage=40.0, current_step="mapping", rows_processed=10,
                      rows_succeeded=4, rows_failed=6, error_message="Schema mapping failed",
                      retry_count=0, max_retries=3, created_at=NOW - timedelta(hours=5),
                      user_id=UID, task_metadata={"seed": True}),
        IngestionTask(task_id=str(uuid.uuid4()), file_name="seed_queued.csv", source_type="csv",
                      source_system="ERP", business_unit="Finance",
                      status=IngestionTaskStatus.QUEUED, progress_percentage=0.0,
                      current_step="queued", created_at=NOW - timedelta(minutes=30),
                      user_id=UID, task_metadata={"seed": True}),
    ])

# Dashboards
if db.query(Dashboard).count() == 0:
    analysis_results = {
        "enhanced_metrics": {"kpis": [{"name": "Total Revenue", "value": 325000, "unit": "AED"}]},
        "advanced_visualizations": {"chart_recommendations": [{"chart_type": "bar", "title": "Revenue by Region"}]},
        "comprehensive_data_quality": {"overall_score": 0.96},
        "strategic_business_insights": {"key_insights": ["Revenue is steady."]},
    }
    dash = Dashboard(name="Sales Overview", description="Seeded sales dashboard",
                     layout_config={"layout": "grid", "columns": 12},
                     data_filters={"dashboard_type": "financial", "analysis_depth": "standard", "data_source": "database"},
                     analysis_results=analysis_results, is_public=False, created_by=str(UID),
                     created_at=NOW - timedelta(days=2), updated_at=NOW - timedelta(days=1))
    db.add(dash)
    db.flush()
    db.add_all([
        DashboardComponent(dashboard_id=dash.id, component_type="advanced_kpi", title="Total Revenue",
                           data_source={"sql": "SELECT SUM(total_amount) FROM invoices",
                                        "kpi_data": {"calculated_value": 325000, "value_formatted": "AED 325,000",
                                                     "visualization_type": "number", "unit": "AED"}},
                           visualization_config={"type": "kpi", "unit": "AED"},
                           position={"x": 0, "y": 0, "w": 3, "h": 2}, created_by=str(UID)),
        DashboardComponent(dashboard_id=dash.id, component_type="bar", title="Revenue by Region",
                           data_source={"sql": "SELECT region, SUM(total_amount) AS revenue FROM invoices GROUP BY region",
                                        "x_column": "region", "y_column": "revenue"},
                           visualization_config={"x_column": "region", "y_column": "revenue", "title": "Revenue by Region"},
                           position={"x": 3, "y": 0, "w": 6, "h": 4}, created_by=str(UID)),
        DashboardCreationTask(id=str(uuid.uuid4()), user_id=UID, dashboard_id=dash.id,
                              status=DashboardTaskStatus.SUCCESS, progress=100, current_step="Completed",
                              total_steps=4, table_names=["invoices", "customers"], dashboard_name="Sales Overview",
                              sample_size=50000, result={"dashboard_id": dash.id},
                              created_at=NOW - timedelta(days=2), started_at=NOW - timedelta(days=2),
                              completed_at=NOW - timedelta(days=2, hours=-1)),
        DashboardSnapshot(dashboard_id=dash.id, name="Initial snapshot", description="Seeded snapshot",
                          snapshot_data=analysis_results, version=1, created_by=str(UID)),
    ])
add_if_empty(DashboardRecommendation, [
    DashboardRecommendation(user_id=UID, recommendation="Customer Profitability Dashboard",
                            description="Margin by customer and segment",
                            tables=["customers", "invoices", "invoice_lines"], kpis=["Gross Margin", "Revenue"],
                            complexity="medium", business_value="profitability", created_at=NOW - timedelta(days=1)),
    DashboardRecommendation(user_id=UID, recommendation="Accounts Receivable Aging",
                            description="Track overdue receivables by aging bucket",
                            tables=["accounts_receivable", "customers"], kpis=["DSO", "Overdue %"],
                            complexity="low", business_value="cash_flow", created_at=NOW - timedelta(hours=12)),
])

# PDPL
if db.query(DataConsent).count() == 0:
    consent = DataConsent(user_id=str(UID), consent_type="marketing", consent_given=True,
                          consent_date=NOW - timedelta(days=30), expiration_date=NOW + timedelta(days=330),
                          purpose="Marketing communications", data_categories=["email", "name"],
                          version="1.0", created_by="system", created_at=NOW - timedelta(days=30),
                          updated_at=NOW - timedelta(days=30))
    db.add(consent)
    db.flush()
    db.add(DataRetention(consent_id=consent.id, data_type="customer_data", retention_period_days=365,
                         anonymization_required=True, deletion_date=NOW + timedelta(days=365),
                         status="active", created_by="system", created_at=NOW - timedelta(days=30),
                         updated_at=NOW - timedelta(days=30)))
add_if_empty(PDPLComplianceLog, [
    PDPLComplianceLog(action_type="access", user_id=str(UID), data_subject="data-subject-1",
                      request_details={"scope": "all"}, response_details={"rows": 3}, status="completed",
                      completion_date=NOW - timedelta(days=2), compliance_score=0.98, created_by="system",
                      created_at=NOW - timedelta(days=3), updated_at=NOW - timedelta(days=2)),
    PDPLComplianceLog(action_type="deletion", user_id=str(UID), data_subject="data-subject-2",
                      request_details={"scope": "marketing"}, response_details={}, status="processing",
                      compliance_score=0.75, created_by="system", created_at=NOW - timedelta(days=1),
                      updated_at=NOW - timedelta(days=1)),
])
add_if_empty(DataMaskingLog, [DataMaskingLog(original_data_ref="customers.email",
                                             masked_data_ref="masked_customers.email", masking_type="anonymize",
                                             masking_algorithm="sha256", compliance_level="high",
                                             created_by="system", created_at=NOW - timedelta(days=2))])

# Security
if db.query(SecurityEvent).count() <= 1:
    db.add_all([
        SecurityEvent(user_id=UID, event_type="user_login", severity="low", description="Seed login event",
                      ip_address="127.0.0.1", user_agent="seed", resolved=True, created_by="system"),
        SecurityEvent(user_id=UID, event_type="failed_login", severity="high", description="Seed failed login",
                      ip_address="10.0.0.5", user_agent="seed", resolved=False, created_by="system"),
        SecurityEvent(user_id=UID, event_type="permission_change", severity="critical",
                      description="Seed permission change", ip_address="10.0.0.6", user_agent="seed",
                      resolved=False, created_by="system"),
    ])
add_if_empty(AccessLog, [
    AccessLog(user_id=UID, resource_type="dashboard", resource_id="1", action="read",
              ip_address="127.0.0.1", user_agent="seed", success=True, details={}, created_by="system"),
    AccessLog(user_id=UID, resource_type="invoice", resource_id="1", action="read",
              ip_address="127.0.0.1", user_agent="seed", success=False, details={}, created_by="system"),
])
add_if_empty(ThreatIntelligence, [
    ThreatIntelligence(threat_type="phishing", source="feed-a", indicator="bad.example",
                       severity="high", confidence_score=0.9, is_active=True,
                       threat_metadata={"seed": True}, created_by="system"),
])

# Analytics
if db.query(ForecastModel).count() == 0:
    fm = ForecastModel(name="Cash Flow Prophet", model_type="prophet", parameters={"seasonality": "monthly"},
                       training_data_range={"start": "2025-01-01", "end": "2026-05-31"},
                       performance_metrics={"mae": 120.5, "rmse": 180.2, "r2": 0.92}, is_active=True,
                       version="1.0", drift_detected=False, last_training_date=NOW - timedelta(days=10),
                       feature_importance={"month": 0.4}, created_by="system")
    db.add(fm)
    db.flush()
    pred = Prediction(model_id=fm.id, prediction_type="cash_flow", forecast_date=NOW + timedelta(days=30),
                      prediction_data={"values": [10000, 12000]},
                      confidence_interval={"lower": 9000, "upper": 16000}, accuracy_score=0.92,
                      scenario_variables={"growth": 0.1},
                      explainability_data={"feature_importance": {"month": 0.4}}, created_by="system")
    db.add(pred)
    db.flush()
    db.add_all([
        ModelPerformance(model_id=fm.id, mae=120.5, mse=14520.0, rmse=180.2, r_squared=0.92,
                         drift_detected=False, training_date=NOW - timedelta(days=10), created_by="system"),
        ModelPerformance(model_id=fm.id, mae=100.0, mse=12000.0, rmse=150.0, r_squared=0.94,
                         drift_detected=False, training_date=NOW - timedelta(days=40), created_by="system"),
    ])

# Ethical AI
add_if_empty(BiasTest, [BiasTest(model_id="cash-flow-1", test_date=NOW - timedelta(days=5),
                                 protected_attributes=["gender"], fairness_threshold=0.8,
                                 overall_fairness_score=0.88, attribute_scores={"gender": 0.88},
                                 bias_detected=False, recommendations=["No action"],
                                 test_data_summary={"n": 100}, created_by="system",
                                 created_at=NOW - timedelta(days=5))])
add_if_empty(ModelAudit, [ModelAudit(model_id="cash-flow-1", audit_date=NOW - timedelta(days=5),
                                     audit_scope=["accuracy", "fairness"], regulatory_frameworks=["EU AI Act"],
                                     component_scores={"accuracy": 0.9}, overall_compliance_score=0.89,
                                     compliance_status="compliant", recommendations=["Keep monitoring"],
                                     auditor="seed", created_by="system", created_at=NOW - timedelta(days=5))])
add_if_empty(EthicsCompliance, [EthicsCompliance(model_id="cash-flow-1", assessment_date=NOW - timedelta(days=5),
                                                 fairness_score=0.88, transparency_score=0.9,
                                                 accountability_score=0.85, privacy_score=0.92,
                                                 overall_score=0.89, compliance_status="compliant",
                                                 last_audit_date=NOW - timedelta(days=5),
                                                 next_audit_date=NOW + timedelta(days=175), created_by="system",
                                                 created_at=NOW - timedelta(days=5),
                                                 updated_at=NOW - timedelta(days=5))])

# NLP
if db.query(ConversationSession).count() == 0:
    s1 = ConversationSession(id=str(uuid.uuid4()), user_id=str(UID), session_title="Revenue question",
                             turn_count=1, is_active=True, created_by=str(UID),
                             created_at=NOW - timedelta(days=1), updated_at=NOW - timedelta(days=1))
    s2 = ConversationSession(id=str(uuid.uuid4()), user_id=str(UID), session_title="Archived chat",
                             turn_count=0, is_active=False, created_by=str(UID),
                             created_at=NOW - timedelta(days=5), updated_at=NOW - timedelta(days=5))
    db.add_all([s1, s2])
    db.flush()
    db.add_all([
        ChatMessage(session_id=s1.id, role="user", content="What is total revenue?", message_order=0,
                    message_uuid=str(uuid.uuid4()), created_at=NOW - timedelta(days=1)),
        ChatMessage(session_id=s1.id, role="assistant", content="Total revenue is AED 325,000.",
                    message_order=1, message_uuid=str(uuid.uuid4()), routed_to="sql",
                    chat_metadata={"table_data": {"columns": ["revenue"], "rows": [[325000]]}},
                    created_at=NOW - timedelta(days=1)),
        NLPQueryLog(user_id=str(UID), query_text="What is total revenue?", intent="revenue",
                    confidence_score=0.95, response_text="Total revenue is AED 325,000.",
                    entities_detected={"metric": "revenue"},
                    sql_generated="SELECT SUM(total_amount) FROM invoices", processing_time_ms=420,
                    conversation_id=s1.id, created_by=str(UID), created_at=NOW - timedelta(days=1)),
        NLPQueryTask(id=str(uuid.uuid4()), user_id=str(UID), session_id=s1.id,
                     query_text="What is total revenue?", status=NLPQueryTaskStatus.COMPLETED,
                     progress=100, current_step="Completed", result={"answer": "AED 325,000"},
                     created_at=NOW - timedelta(days=1), started_at=NOW - timedelta(days=1),
                     completed_at=NOW - timedelta(days=1)),
    ])

db.commit()
from sqlalchemy import inspect
insp = inspect(db.bind)
for t in ("customers", "invoices", "accounts_receivable", "suppliers", "accounts_payable",
          "purchase_registers", "dashboards", "dashboard_components", "dashboard_recommendations",
          "conversation_sessions", "data_consents", "forecast_models", "nlp_query_tasks"):
    print(t, db.execute(__import__("sqlalchemy").text(f"select count(*) from {t}")).scalar())
db.close()
