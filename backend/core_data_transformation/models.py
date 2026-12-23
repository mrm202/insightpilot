## models.py
from sqlalchemy import (
    Column, Integer, String, Float, DateTime, Text, ForeignKey, Boolean, JSON, Date, Enum as SQLEnum,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from enum import Enum
import uuid
from database.base import Base
from auth.models import User
from datetime import datetime, timezone
from .models_extended import *

class DataIngestionLog(Base):
    __tablename__ = "data_ingestion_logs"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    file_name = Column(String(255), nullable=True)
    source_type = Column(String(50))  # 'excel', 'csv', 'api'
    source_system = Column(String(100), nullable=True)
    business_unit = Column(String(100), nullable=True)
    status = Column(String(50), default="pending")
    schema_mapping = Column(JSON)
    rows_processed = Column(Integer, default=0)
    rows_inserted = Column(Integer, default=0)
    quality_score = Column(Float)
    anomalies_detected = Column(Integer, default=0)
    error_message = Column(Text)
    started_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime)
    # user = relationship(lambda: User, lazy='select', back_populates="ingestion_logs")
    customers = relationship("Customer", back_populates="ingestion_log", cascade="all, delete-orphan")
    invoices = relationship("Invoice", back_populates="ingestion_log", cascade="all, delete-orphan")
    inventory_items = relationship("InventoryItem", back_populates="ingestion_log", cascade="all, delete-orphan")
    suppliers = relationship("Supplier", back_populates="ingestion_log", cascade="all, delete-orphan")
    expenses = relationship("Expense", back_populates="ingestion_log", cascade="all, delete-orphan")
    receivables = relationship("AccountsReceivable", back_populates="ingestion_log", cascade="all, delete-orphan")
    payables = relationship("AccountsPayable", back_populates="ingestion_log", cascade="all, delete-orphan")
    purchase_registers = relationship("PurchaseRegister", back_populates="ingestion_log", cascade="all, delete-orphan")
    travel_expense_lines = relationship("TravelExpenseLine", back_populates="ingestion_log", cascade="all, delete-orphan")
    hr_costs = relationship("HumanResourcesCost", back_populates="ingestion_log", cascade="all, delete-orphan")
    employees = relationship("Employee", back_populates="ingestion_log", cascade="all, delete-orphan")
    trial_balances = relationship("TrialBalance", back_populates="ingestion_log", cascade="all, delete-orphan")
    gl_entries = relationship("GeneralLedger", back_populates="ingestion_log", cascade="all, delete-orphan")
    journal_headers = relationship("JournalHeader", back_populates="ingestion_log", cascade="all, delete-orphan")
    fixed_assets = relationship("FixedAsset", back_populates="ingestion_log", cascade="all, delete-orphan")
    cost_variances = relationship("StandardCostVariance", back_populates="ingestion_log", cascade="all, delete-orphan")
    sales_orders = relationship("SalesOrder", back_populates="ingestion_log", cascade="all, delete-orphan")
    ap_invoices = relationship("APInvoice", back_populates="ingestion_log", cascade="all, delete-orphan")
    purchase_orders = relationship("PurchaseOrder", back_populates="ingestion_log", cascade="all, delete-orphan")
    goods_receipts = relationship("GoodsReceiptNote", back_populates="ingestion_log", cascade="all, delete-orphan")
    inventory_movements = relationship("InventoryMovement", back_populates="ingestion_log", cascade="all, delete-orphan")
    accrual_entries = relationship("AccrualEntry", back_populates="ingestion_log", cascade="all, delete-orphan")
    budget_versions = relationship("BudgetVersion", back_populates="ingestion_log", cascade="all, delete-orphan")
    kpi_annotations = relationship("KPIAnnotation", back_populates="ingestion_log", cascade="all, delete-orphan")
    trial_balance_snapshots = relationship("TrialBalanceSnapshot", back_populates="ingestion_log", cascade="all, delete-orphan")
    invoice_lines = relationship("InvoiceLine", back_populates="ingestion_log", cascade="all, delete-orphan")
    financial_records = relationship("UnifiedFinancialRecord", back_populates="ingestion_log")

    @property
    def log_id(self):
        return self.id


class DataSource(Base):
    __tablename__ = "data_sources"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=True)
    source_type = Column(String(100), nullable=True)
    connection_string = Column(Text)
    api_endpoint = Column(String(500))
    api_key = Column(String(500))
    schema_mapping = Column(JSON)
    is_active = Column(Boolean, default=True)
    last_sync = Column(DateTime)
    sync_frequency = Column(String(50))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class DataTransformation(Base):
    __tablename__ = "data_transformations"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=True)
    description = Column(Text)
    source_query = Column(Text)
    transformation_rules = Column(JSON)
    target_schema = Column(JSON)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class SchemaMapping(Base):
    __tablename__ = "schema_mappings_db"

    id = Column(Integer, primary_key=True, index=True)
    source_type = Column(String(50), nullable=True)
    source_field = Column(String(255), nullable=True)
    target_entity = Column(String(100), nullable=True)
    target_field = Column(String(255), nullable=True)
    transformation_rule = Column(JSON, nullable=True)
    confidence_score = Column(Float, default=1.0)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class Customer(Base):
    """
    Python class definition for the Customer Master Data entity.
    """
    __tablename__ = "customers"
    __table_args__ = {
        "comment": (
            "Master Data entity representing customers. This table serves as the central "
            "source of truth for Sales, Accounts Receivable (AR), Credit Management, and "
            "customer segmentation analytics across the financial platform."
        )}

    id = Column(Integer, primary_key=True, index=True, comment="System-generated internal primary key.")
    id_external = Column(String(100), unique=True, index=True, comment="The unique identifier from the source ERP or CRM system.") 
    ingestion_log_id = Column(Integer, ForeignKey("data_ingestion_logs.id"), comment="Link to ingestion job.")
    source_system_id = Column(String(50), nullable=True, index=True, comment="Identifier for the originating ERP system.") 
    source_primary_key = Column(String(100), nullable=True, comment="Source system technical key.")
    parent_customer_id = Column(Integer, ForeignKey("customers.id"), nullable=True, comment="Self-referencing foreign key.")
    name = Column(String(255), nullable=True, comment="The customer's legal or registered business name.")
    address = Column(Text, comment="Primary address.")
    city = Column(String(100), comment="Geographic location field (City).")
    region = Column(String(100), comment="Geographic or internal regional classification.")
    country = Column(String(100), nullable=True, comment="Geographic location field.")
    email = Column(String(255), comment="Primary contact email.")
    phone = Column(String(50), comment="Primary contact phone number.")
    contact_details = Column(JSON, comment="Semi-structured data field for storing miscellaneous contact info.")
    language_preference = Column(String(50), nullable=True, comment="Preferred language.")

    # === Financial Controls & Risk ===
    document_currency = Column(String(3), default="AED", nullable=True, comment="Standard currency.")
    credit_limit = Column(Float, comment="Maximum credit allowed.")
    credit_control_area = Column(String(20), nullable=True, comment="ERP grouping for credit risk.")
    is_credit_blocked = Column(Boolean, default=False, comment="Flag to prevent new orders.")
    payment_terms = Column(String(100), comment="Textual terms (e.g., 'Net 30').")
    payment_terms_days = Column(Integer, comment="Numeric payment terms.")
    risk_category = Column(String(50), nullable=True, comment="Categorical risk rating.")
    dunning_procedure = Column(String(50), nullable=True, comment="Collection procedure code.")
    business_unit = Column(String(100), comment="Internal organizational business unit.")
    industry = Column(String(100), comment="Descriptive industry classification.")
    industry_code = Column(String(50), nullable=True, comment="Standardized industry code.") 
    customer_category = Column(String(100), nullable=True, comment="High-level business classification.")
    customer_group = Column(String(100), nullable=True, comment="Marketing/sales classification.")
    customer_segment = Column(String(100), comment="Detailed marketing/sales classification.")
    customer_type = Column(String(50), nullable=True, comment="Operational classification.")
    tax_id = Column(String(50), nullable=True, comment="Government tax ID.")
    vat_registration_number = Column(String(50), nullable=True, comment="VAT/TRN number.")
    is_active = Column(Boolean, default=True, comment="Operational flag.")

    salesperson_name = Column(String(255), comment="Primary sales contact.")
    acquisition_date = Column(DateTime, nullable=True, comment="Date relationship established.")
    created_at = Column(DateTime, default=datetime.utcnow, comment="Creation timestamp.")
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, comment="Last modification.")
    ingestion_log = relationship("DataIngestionLog", back_populates="customers")
    invoices = relationship("Invoice", back_populates="customer", foreign_keys="Invoice.customer_id")
    supplied_items = relationship("InventoryItem", back_populates="customer_supplier", foreign_keys="InventoryItem.customer_supplier_id")
    children = relationship("Customer", backref="parent", remote_side=[id])
    receivables = relationship("AccountsReceivable", back_populates="customer")
    sales_orders = relationship("SalesOrder", back_populates="customer")
    kpi_annotations = relationship("KPIAnnotation", back_populates="customer")

class Invoice(Base):
    """
    Represents the complete set of customer invoice records within the system. 
    """
    __tablename__ = "invoices"
    __table_args__ = {
        "comment": "Stores the full population of customer invoice records."
    }
    id = Column(Integer, primary_key=True, index=True, comment="System-generated internal primary key.")
    id_external = Column(String(100), unique=True, nullable=True, comment="The unique, sequential invoice number (external/legal identifier).")
    ingestion_log_id = Column(Integer, ForeignKey("data_ingestion_logs.id"), comment="Foreign key linking to data ingestion job.")
    source_system_id = Column(String(50), nullable=True, index=True, comment="Identifier for the originating ERP system.")
    source_primary_key = Column(String(100), nullable=True, comment="Source system technical internal ID.")
    customer_id = Column(Integer, ForeignKey("customers.id"), comment="Foreign key to Payer Customer.")
    bill_to_customer_id = Column(Integer, ForeignKey("customers.id"), nullable=True, comment="Foreign key for Bill-To party.")
    ship_to_customer_id = Column(Integer, ForeignKey("customers.id"), nullable=True, comment="Foreign key for Ship-To party.")
    sales_order_id = Column(Integer, ForeignKey("sales_orders.id"), nullable=True, comment="Link to source Sales Order.")
    original_invoice_id = Column(Integer, ForeignKey("invoices.id"), nullable=True, comment="Link to original invoice for reversals.")
    invoice_date = Column(DateTime, comment="Date the invoice was legally issued.")
    due_date = Column(DateTime, comment="Date payment is due.")
    accounting_date = Column(DateTime, nullable=True, comment="GL posting date.")
    snapshot_date = Column(DateTime, comment="Date record was pulled.")
    status = Column(String(50), comment="Current status (e.g., 'Open', 'Paid').")
    invoice_type = Column(String(50), nullable=True, comment="Document type (e.g., 'Credit Memo').")
    fiscal_year = Column(Integer, nullable=True, comment="Fiscal year.")
    complete_flag = Column(Boolean, default=False, comment="Completeness flag.")
    is_reversed = Column(Boolean, default=False, comment="Reversal flag.")
    total_amount = Column(Float, comment="Grand total amount.")
    subtotal_amount = Column(Float, comment="Amount before tax/freight.")
    balance_due = Column(Float, comment="Outstanding balance.")
    currency = Column(String(3), default="AED", comment="Transaction currency.")
    exchange_rate = Column(Float, nullable=True, comment="Exchange rate to local currency.")
    local_currency_amount = Column(Float, nullable=True, comment="Amount in local currency.")
    tax_amount = Column(Float, comment="Total tax amount.")
    vat_rate = Column(Float, comment="Standard tax rate.")
    tax_code = Column(String(50), nullable=True, comment="Tax code applied.")
    discount_amount = Column(Float, default=0.0, nullable=True, comment="Total discounts.")
    freight_amount = Column(Float, default=0.0, nullable=True, comment="Shipping cost.")
    company_code = Column(String(50), nullable=True, comment="Legal entity.")
    business_unit = Column(String(100), nullable=True, comment="Internal business unit.")
    sales_organization = Column(String(50), nullable=True, comment="Sales Org.")
    distribution_channel = Column(String(50), nullable=True, comment="Dist. Channel.")
    division = Column(String(50), nullable=True, comment="Division.")
    profit_center = Column(String(50), nullable=True, comment="Profit center.")
    sales_channel = Column(String(100), comment="Sales channel.")
    salesperson_name = Column(String(255), comment="Salesperson.")
    region = Column(String(100), comment="Geographic region.")
    payment_terms = Column(String(100), comment="Payment terms text.")
    payment_terms_days = Column(Integer, comment="Payment terms days.")
    gl_document_number = Column(String(100), nullable=True, index=True, comment="GL Document Number.")
    customer = relationship("Customer", back_populates="invoices", foreign_keys=[customer_id])
    ingestion_log = relationship("DataIngestionLog", back_populates="invoices")
    invoice_lines = relationship("InvoiceLine", back_populates="invoice", cascade="all, delete-orphan")
    bill_to_customer = relationship("Customer", foreign_keys=[bill_to_customer_id], backref="bill_to_invoices")
    ship_to_customer = relationship("Customer", foreign_keys=[ship_to_customer_id], backref="ship_to_invoices")
    receivables = relationship("AccountsReceivable", back_populates="invoice")
    sales_orders = relationship("SalesOrderInvoiceLink", back_populates="invoice", cascade="all, delete-orphan")

class AccountsReceivable(Base):
    """
    Transactional entity representing customer invoice line items and debit/credit memos 
    as recorded in the Accounts Receivable (AR) sub-ledger.
    """
    __tablename__ = "accounts_receivable"
    __table_args__ = {"comment": "AR sub-ledger storing customer invoices and memos."}

    id = Column(Integer, primary_key=True, index=True, comment="System-generated internal primary key.")
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=True, comment="Foreign key to Customer.")
    invoice_id = Column(Integer, ForeignKey("invoices.id"), nullable=True, comment="Link to source Invoice.")
    ingestion_log_id = Column(Integer, ForeignKey("data_ingestion_logs.id"), comment="Link to ingestion job.")
    billing_date = Column(DateTime, comment="Invoice creation date.")
    due_date = Column(DateTime, comment="Payment due date.")
    amount = Column(Float, default=0.0, comment="Total face value.")
    outstanding_amount = Column(Float, comment="Remaining balance.")
    paid_amount = Column(Float, default=0.0, comment="Amount received.")
    tax_amount = Column(Float, comment="Tax component.")
    discount_amount = Column(Float, default=0.0, comment="Discounts applied.")
    adjustment_amount = Column(Float, default=0.0, comment="Adjustments applied.")
    currency = Column(String(3), default="AED", comment="Transaction currency.")
    status = Column(String(50), comment="Status (e.g., 'Open').")
    aging_bucket = Column(String(50), comment="Aging category.")
    days_past_due = Column(Integer, comment="Days past due.")
    dunning_level = Column(Integer, default=0, comment="Collection stage.")
    last_payment_date = Column(DateTime, nullable=True, comment="Last payment date.")
    gl_account = Column(String(50), comment="GL account.")
    company_code = Column(String(50), comment="Company code.")
    business_unit = Column(String(100), nullable=True, comment="Business unit.")
    profit_center = Column(String(50), nullable=True, comment="Profit center.")
    cost_center = Column(String(50), nullable=True, comment="Cost center.")
    invoice_description = Column(Text, comment="Transaction narrative.")
    snapshot_date = Column(DateTime, comment="Reporting date.")
    payment_terms = Column(String(100), comment="Terms text.")
    payment_terms_days = Column(Integer, nullable=True, comment="Terms days.")
    sales_channel = Column(String(100), comment="Sales channel.")
    salesperson_name = Column(String(255), comment="Salesperson.")
    region = Column(String(100), comment="Region.")
    vat_rate = Column(Float, default=0.0, comment="Tax rate.")

    created_at = Column(DateTime, default=datetime.utcnow, comment="Creation timestamp.")
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, comment="Last modification.")

    customer = relationship("Customer", back_populates="receivables")
    invoice = relationship("Invoice", back_populates="receivables")
    ingestion_log = relationship("DataIngestionLog", back_populates="receivables")

class UnifiedFinancialRecord(Base):
    __tablename__ = "unified_financial_records"

    id = Column(Integer, primary_key=True, index=True)
    ingestion_log_id = Column(Integer, ForeignKey("data_ingestion_logs.id"))
    source_system = Column(String(100), nullable=True)
    transaction_date = Column(DateTime, nullable=True)
    amount = Column(Float, nullable=True)
    currency = Column(String(10), default="AED")
    description = Column(Text, nullable=True)
    entity_type = Column(String(50), nullable=True)
    entity_id = Column(String(255), nullable=True)
    additional_data = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    ingestion_log = relationship("DataIngestionLog", back_populates="financial_records")
    inventory_movements = relationship("InventoryMovement", back_populates="unified_financial_record")
    accrual_entries = relationship("AccrualEntry", back_populates="unified_financial_record")

# Define task status enum
class IngestionTaskStatus(str, Enum):  # Renamed the class
    PENDING = "pending"
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    RETRYING = "retrying"


class IngestionTask(Base):
    """Model to track data ingestion tasks for async/background processing"""
    
    __tablename__ = "ingestion_tasks"
    
    # Primary identification
    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(String(255), unique=True, nullable=False, index=True, 
                     default=lambda: str(uuid.uuid4()))
    celery_task_id = Column(String(255), unique=True, nullable=True, index=True)
    
    # Task metadata
    file_name = Column(String(500), nullable=False)
    file_url = Column(Text, nullable=True)  # Original URL if fetched from external source
    file_size_bytes = Column(Integer, nullable=True)
    source_type = Column(String(50), nullable=False)  # CSV, EXCEL, etc.
    source_system = Column(String(255), nullable=True)
    business_unit = Column(String(255), nullable=True)
    
    # Status tracking
    status = Column(
        SQLEnum(
            IngestionTaskStatus,
            name="ingestion_task_status",
            create_type=False
        ),
        default=IngestionTaskStatus.PENDING,
        nullable=False,
        index=True
    )
    progress_percentage = Column(Float, default=0.0)
    current_step = Column(String(255), nullable=True)  # e.g., "parsing", "mapping", "transforming"
    
    # Timing information
    created_at = Column(DateTime(timezone=True), default=datetime.now(timezone.utc), nullable=False)
    queued_at = Column(DateTime(timezone=True), nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    
    # Result information
    rows_processed = Column(Integer, default=0)
    rows_succeeded = Column(Integer, default=0)
    rows_failed = Column(Integer, default=0)
    
    # Error handling
    error_message = Column(Text, nullable=True)
    error_details = Column(JSON, nullable=True)  # Detailed error info, stack traces, etc.
    retry_count = Column(Integer, default=0)
    max_retries = Column(Integer, default=3)
    
    # Relationships and context
    user_id = Column(Integer, nullable=False, index=True)  # Who initiated the task
    ingestion_log_id = Column(Integer, nullable=True, index=True)  # Link to DataIngestionLog
    
    # Additional metadata
    task_metadata = Column(JSON, nullable=True)  # Flexible field for additional context
    
    # Result data
    result_summary = Column(JSON, nullable=True)  # Summary of ingestion results
    
    def __repr__(self):
        return f"<IngestionTask(id={self.id}, task_id={self.task_id}, status={self.status}, file={self.file_name})>"
    
    @property
    def duration_seconds(self) -> float:
        """Calculate task duration, handling timezone-aware/naive datetimes"""
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        elif self.started_at:
            # ✅ Use timezone-aware datetime for comparison
            now = datetime.now(timezone.utc)
            # Make started_at timezone-aware if it isn't
            started = self.started_at
            if started.tzinfo is None:
                started = started.replace(tzinfo=timezone.utc)
            return (now - started).total_seconds()
        return 0.0
    
    @property
    def is_terminal_state(self) -> bool:
        """Check if task is in a terminal state (completed, failed, or cancelled)"""
        return self.status in [IngestionTaskStatus.COMPLETED, IngestionTaskStatus.FAILED, IngestionTaskStatus.CANCELLED]
    
    @property
    def can_retry(self) -> bool:
        """Check if task can be retried"""
        return self.status == IngestionTaskStatus.FAILED and self.retry_count < self.max_retries