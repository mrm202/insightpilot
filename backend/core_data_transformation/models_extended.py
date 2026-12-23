from sqlalchemy import (
    Column, Integer, String, Float, DateTime, Text, ForeignKey, Boolean, JSON, Date
)
from sqlalchemy.orm import relationship
from database.base import Base
from datetime import datetime
from .models import *

class InvoiceLine(Base):
    __tablename__ = "invoice_lines"
    id = Column(Integer, primary_key=True, index=True)
    invoice_id = Column(Integer, ForeignKey("invoices.id"))
    ingestion_log_id = Column(Integer, ForeignKey("data_ingestion_logs.id"))
    item_id = Column(String(100)) # Internal SKU
    item_name = Column(String(255))
    description = Column(Text)
    transaction_id = Column(String(100))
    product_category = Column(String(100))
    quantity = Column(Integer)
    unit_price = Column(Float)
    discount = Column(Float, default=0.0)
    line_amount = Column(Float)
    tax_rate = Column(Float, default=0.05)
    vat_amount = Column(Float, default=0.0)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    invoice = relationship("Invoice", back_populates="invoice_lines")
    ingestion_log = relationship("DataIngestionLog", back_populates="invoice_lines")

class Supplier(Base):
    __tablename__ = "suppliers"
    id = Column(Integer, primary_key=True, index=True)
    id_external = Column(String(100), unique=True, index=True)
    ingestion_log_id = Column(Integer, ForeignKey("data_ingestion_logs.id"))
    source_system_id = Column(String(50), nullable=True, index=True)
    source_primary_key = Column(String(100), nullable=True)
    parent_supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=True)
    name = Column(String(255), nullable=True)
    contact_email = Column(String)
    contact_phone = Column(String)
    region = Column(String(100))
    country = Column(String(100), nullable=True)
    address_line_1 = Column(String(255), nullable=True)
    business_type = Column(String(100))
    supplier_type = Column(String(100), nullable=True)
    industry_code = Column(String(50), nullable=True)
    minority_owned_status = Column(String(50), nullable=True)
    is_intercompany = Column(Boolean, default=False)
    preferred_currency = Column(String(3), default="AED", nullable=True)
    payment_terms = Column(String(100))
    payment_method = Column(String(50), nullable=True)
    remittance_email = Column(String(255), nullable=True)
    default_ship_method = Column(String(50), nullable=True)
    tax_id = Column(String(50), nullable=True)
    vat_registration_number = Column(String(50), nullable=True)
    duns_number = Column(String(20), nullable=True)
    certification = Column(String(100), nullable=True)
    compliance_valid_until = Column(DateTime, nullable=True)
    risk_category = Column(String(50), nullable=True)
    supplier_status = Column(String(50), default='Active', nullable=True)
    is_active = Column(Boolean, default=True)
    acquisition_date = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    ingestion_log = relationship("DataIngestionLog", back_populates="suppliers")
    inventory_items = relationship("InventoryItem", back_populates="supplier")
    children = relationship("Supplier", backref="parent", remote_side=[id])
    expenses = relationship("Expense", back_populates="supplier")
    payables = relationship("AccountsPayable", back_populates="supplier")
    purchase_registers = relationship("PurchaseRegister", back_populates="supplier")
    fixed_assets = relationship("FixedAsset", back_populates="supplier")
    ap_invoices = relationship("APInvoice", back_populates="supplier")
    purchase_orders = relationship("PurchaseOrder", back_populates="supplier")
    goods_receipts = relationship("GoodsReceiptNote", back_populates="supplier")
    accrual_entries = relationship("AccrualEntry", back_populates="supplier")
    kpi_annotations = relationship("KPIAnnotation", back_populates="supplier")


class Employee(Base):
    __tablename__ = "employees"

    id = Column(Integer, primary_key=True, index=True)
    id_external = Column(String(100), unique=True, nullable=True)
    ingestion_log_id = Column(Integer, ForeignKey("data_ingestion_logs.id"))
    manager_id = Column(Integer, ForeignKey("employees.id"), nullable=True)
    first_name = Column(String(255), nullable=True)
    last_name = Column(String(255), nullable=True)
    full_name = Column(String(255))
    date_of_birth = Column(DateTime, nullable=True)
    gender = Column(String(50), nullable=True)
    nationality = Column(String(100), nullable=True)
    email = Column(String(255), nullable=True)
    phone = Column(String(50), nullable=True)
    address = Column(JSON, nullable=True)
    employee_type = Column(String(50))
    position = Column(String(100))
    department = Column(String(100))
    location = Column(String(100))
    job_grade = Column(String(50), nullable=True)
    status = Column(String(50))
    hire_date = Column(DateTime)
    termination_date = Column(DateTime, nullable=True)
    base_salary = Column(Float, nullable=True)
    company_code = Column(String(50))
    cost_center = Column(String(50), nullable=True)
    profit_center = Column(String(50), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    manager = relationship("Employee", remote_side=[id], backref="subordinates")
    hr_costs = relationship("HumanResourcesCost", back_populates="employee")
    ingestion_log = relationship("DataIngestionLog", back_populates="employees")


class SalesOrder(Base):
    __tablename__ = "sales_orders"

    id = Column(Integer, primary_key=True, index=True)
    id_external = Column(String(100), unique=True, nullable=True, index=True)
    external_reference = Column(String(100))
    ingestion_log_id = Column(Integer, ForeignKey("data_ingestion_logs.id"))
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=True)
    source_system = Column(String(100))
    order_date = Column(DateTime, nullable=True)
    requested_delivery_date = Column(DateTime)
    promised_delivery_date = Column(DateTime)
    actual_delivery_date = Column(DateTime)
    status = Column(String(50), default="open")
    channel = Column(String(100))
    sales_region = Column(String(100))
    sales_rep = Column(String(100))
    business_unit = Column(String(100))
    currency = Column(String(3), default="AED")
    subtotal_amount = Column(Float, default=0.0)
    tax_amount = Column(Float, default=0.0)
    total_amount = Column(Float, default=0.0)
    payment_terms = Column(String(100))
    incoterms = Column(String(50))
    shipping_method = Column(String(100))
    bill_to_address = Column(Text)
    ship_to_address = Column(Text)
    is_fully_allocated = Column(Boolean, default=False)
    backorder_flag = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    customer = relationship("Customer", back_populates="sales_orders")
    lines = relationship("SalesOrderLine", back_populates="sales_order", cascade="all, delete-orphan")
    ingestion_log = relationship("DataIngestionLog", back_populates="sales_orders")
    invoices = relationship("SalesOrderInvoiceLink", back_populates="sales_order", cascade="all, delete-orphan")


class SalesOrderLine(Base):
    __tablename__ = "sales_order_lines"
    id = Column(Integer, primary_key=True, index=True)
    sales_order_id = Column(Integer, ForeignKey("sales_orders.id"), nullable=True)
    inventory_item_id = Column(Integer, ForeignKey("inventory_items.id"))
    line_number = Column(Integer)
    sku = Column(String(100))
    item_description = Column(String(255))
    uom = Column(String(50))
    status = Column(String(50), default="open")
    ordered_quantity = Column(Float, nullable=True, default=0.0)
    committed_quantity = Column(Float, default=0.0)
    shipped_quantity = Column(Float, default=0.0)
    invoiced_quantity = Column(Float, default=0.0)
    unit_selling_price = Column(Float, nullable=True, default=0.0)
    discount_percent = Column(Float, default=0.0)
    net_unit_price = Column(Float, default=0.0)
    subtotal_amount = Column(Float, default=0.0)
    line_tax_amount = Column(Float, default=0.0)
    total_amount = Column(Float, default=0.0)
    standard_unit_cost = Column(Float, default=0.0)
    planned_margin_per_unit = Column(Float, default=0.0)
    planned_margin_total = Column(Float, default=0.0)
    promised_line_delivery_date = Column(DateTime)
    actual_line_delivery_date = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    sales_order = relationship("SalesOrder", back_populates="lines")
    inventory_item = relationship("InventoryItem", back_populates="sales_order_lines")
    inventory_movements = relationship("InventoryMovement", back_populates="so_line")


class SalesOrderInvoiceLink(Base):
    __tablename__ = "sales_order_invoice_links"

    id = Column(Integer, primary_key=True, index=True)
    sales_order_id = Column(Integer, ForeignKey("sales_orders.id"), nullable=True)
    invoice_id = Column(Integer, ForeignKey("invoices.id"), nullable=True)
    allocation_amount = Column(Float, default=0.0)
    created_at = Column(DateTime, default=datetime.utcnow)
    sales_order = relationship("SalesOrder", back_populates="invoices")
    invoice = relationship("Invoice", back_populates="sales_orders")


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"

    id = Column(Integer, primary_key=True, index=True)
    id_external = Column(String(100), unique=True, nullable=True, index=True)  # Renamed from po_number
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=True)
    ingestion_log_id = Column(Integer, ForeignKey("data_ingestion_logs.id"))
    source_system = Column(String(100))
    revision_number = Column(String(50))
    supplier_reference = Column(String(150))
    po_date = Column(DateTime, nullable=True)
    expected_delivery_date = Column(DateTime)
    final_delivery_date = Column(DateTime)
    status = Column(String(50), default="open")
    approval_status = Column(String(50))
    approval_notes = Column(Text)
    currency = Column(String(3), nullable=True, default="AED")
    total_order_amount = Column(Float, default=0.0)
    total_received_amount = Column(Float, default=0.0)
    total_invoiced_amount = Column(Float, default=0.0)
    total_open_amount = Column(Float, default=0.0)
    payment_terms = Column(String(100))
    incoterms = Column(String(50))
    business_unit = Column(String(100))
    legal_entity_code = Column(String(100))
    cost_center = Column(String(100))
    project_code = Column(String(100))
    spend_category = Column(String(100))
    buyer_name = Column(String(100))
    buyer_department = Column(String(100))
    shipping_method = Column(String(100))
    ship_to_location = Column(Text)
    bill_to_location = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    supplier = relationship("Supplier", back_populates="purchase_orders")
    lines = relationship("PurchaseOrderLine", back_populates="purchase_order", cascade="all, delete-orphan")
    ingestion_log = relationship("DataIngestionLog", back_populates="purchase_orders")
    ap_invoices = relationship("PurchaseOrderInvoiceLink", back_populates="purchase_order", cascade="all, delete-orphan")
    goods_receipts = relationship("GoodsReceiptNote", back_populates="purchase_order")


class PurchaseOrderLine(Base):
    __tablename__ = "purchase_order_lines"

    id = Column(Integer, primary_key=True, index=True)
    purchase_order_id = Column(Integer, ForeignKey("purchase_orders.id"), nullable=True)
    inventory_item_id = Column(Integer, ForeignKey("inventory_items.id"))
    line_number = Column(Integer)
    sku = Column(String(100))
    item_description = Column(String(255))
    uom = Column(String(50))
    line_status = Column(String(50), default="open")
    quantity_ordered = Column(Float, nullable=True, default=0.0)
    quantity_received = Column(Float, default=0.0)
    quantity_invoiced = Column(Float, default=0.0)
    unit_price = Column(Float, nullable=True, default=0.0)
    subtotal_amount = Column(Float, default=0.0)
    tax_amount = Column(Float, default=0.0)
    total_amount = Column(Float, default=0.0)
    cost_center = Column(String(100))
    project_code = Column(String(100))
    gl_account_code = Column(String(100))
    gl_account_description = Column(String(255))
    expected_delivery_date = Column(DateTime)
    actual_delivery_date = Column(DateTime)
    buyer_notes = Column(Text)
    supplier_notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    purchase_order = relationship("PurchaseOrder", back_populates="lines")
    inventory_item = relationship("InventoryItem", back_populates="purchase_order_lines")
    goods_receipt_lines = relationship("GoodsReceiptLine", back_populates="purchase_order_line")
    inventory_movements = relationship("InventoryMovement", back_populates="po_line")
    accrual_entries = relationship("AccrualEntry", back_populates="purchase_order_line")


class APInvoice(Base):
    __tablename__ = "ap_invoices"

    id = Column(Integer, primary_key=True, index=True)
    id_external = Column(String(100), nullable=True, index=True)
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=True)
    ingestion_log_id = Column(Integer, ForeignKey("data_ingestion_logs.id"))
    source_system = Column(String(100))
    po_number = Column(String(100))
    grn_reference = Column(String(100))
    invoice_date = Column(DateTime, nullable=True)
    due_date = Column(DateTime)
    posting_date = Column(DateTime)
    status = Column(String(50), default="open")
    currency = Column(String(3), nullable=True, default="AED")
    subtotal_amount = Column(Float, default=0.0)
    tax_amount = Column(Float, default=0.0)
    total_amount = Column(Float, default=0.0)
    withholding_tax_amount = Column(Float, default=0.0)
    vat_code = Column(String(50))
    vat_recoverable_flag = Column(Boolean, default=True)
    payment_terms = Column(String(100))
    business_unit = Column(String(100))
    cost_center = Column(String(100))
    legal_entity_code = Column(String(100))
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    supplier = relationship("Supplier", back_populates="ap_invoices")
    ingestion_log = relationship("DataIngestionLog", back_populates="ap_invoices")
    invoice_lines = relationship("APInvoiceLine", back_populates="ap_invoice", cascade="all, delete-orphan")
    payment_allocations = relationship("APPaymentAllocation", back_populates="ap_invoice", cascade="all, delete-orphan")
    purchase_orders = relationship("PurchaseOrderInvoiceLink", back_populates="ap_invoice", cascade="all, delete-orphan")


class APInvoiceLine(Base):
    __tablename__ = "ap_invoice_lines"

    id = Column(Integer, primary_key=True, index=True)
    ap_invoice_id = Column(Integer, ForeignKey("ap_invoices.id"), nullable=True)
    gl_account_id = Column(Integer, ForeignKey("gl_accounts.id"))
    line_number = Column(Integer)
    description = Column(String(255))
    sku = Column(String(100))
    uom = Column(String(50))
    quantity = Column(Float, default=0.0)

    unit_price = Column(Float, default=0.0)
    subtotal_amount = Column(Float, default=0.0)
    tax_code = Column(String(50))
    tax_amount = Column(Float, default=0.0)
    gl_account_code = Column(String(100))
    cost_center = Column(String(100))
    project_code = Column(String(100))
    capex_flag = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    ap_invoice = relationship("APInvoice", back_populates="invoice_lines")
    gl_account = relationship("GLAccount", back_populates="ap_invoice_lines")


class AccountsPayable(Base):
    __tablename__ = "accounts_payable"

    id = Column(Integer, primary_key=True, index=True)
    id_external = Column(String(100), unique=True, nullable=True)
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=True)
    expense_id = Column(Integer, ForeignKey("expenses.id"), nullable=True)
    ingestion_log_id = Column(Integer, ForeignKey("data_ingestion_logs.id"))
    transaction_date = Column(DateTime)
    due_date = Column(DateTime)
    last_payment_date = Column(DateTime, nullable=True)
    amount = Column(Float)
    currency = Column(String(3), default="AED")
    open_amount = Column(Float)
    paid_amount = Column(Float, default=0.0)
    tax_amount = Column(Float)
    discount_amount = Column(Float, default=0.0)
    write_off_amount = Column(Float, default=0.0)
    adjustment_amount = Column(Float, default=0.0)
    status = Column(String(50))
    payment_terms = Column(String(100))
    reference_number = Column(String(100))
    gl_account = Column(String(50))
    company_code = Column(String(50))
    profit_center = Column(String(50), nullable=True)
    cost_center = Column(String(50), nullable=True)
    aging_bucket = Column(String(50))
    payment_block = Column(String(50))
    description = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    supplier = relationship("Supplier", back_populates="payables")
    expense = relationship("Expense", back_populates="payables")
    ingestion_log = relationship("DataIngestionLog", back_populates="payables")


class PurchaseOrderInvoiceLink(Base):
    __tablename__ = "purchase_order_invoice_links"

    id = Column(Integer, primary_key=True, index=True)
    purchase_order_id = Column(Integer, ForeignKey("purchase_orders.id"), nullable=True)
    ap_invoice_id = Column(Integer, ForeignKey("ap_invoices.id"), nullable=True)
    allocated_amount = Column(Float, default=0.0)
    allocation_date = Column(DateTime)
    match_status = Column(String(50))
    hold_reason = Column(String(255))
    created_at = Column(DateTime, default=datetime.utcnow)
    purchase_order = relationship("PurchaseOrder", back_populates="ap_invoices")
    ap_invoice = relationship("APInvoice", back_populates="purchase_orders")


class APPaymentAllocation(Base):
    __tablename__ = "ap_payment_allocations"
    id = Column(Integer, primary_key=True, index=True)
    ap_invoice_id = Column(Integer, ForeignKey("ap_invoices.id"))
    payment_number = Column(String(100))
    payment_date = Column(DateTime)
    allocated_amount = Column(Float)
    currency = Column(String(3), default="AED")
    allocation_date = Column(DateTime, default=datetime.utcnow)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    ap_invoice = relationship("APInvoice", back_populates="payment_allocations")


class PurchaseRegister(Base):
    """
    Transactional entity representing purchase-side documents and related invoice details
    ingested from any source ERP or accounting system. Designed to be flexible for
    purchase orders, supplier invoices, and related procurement records.
    """
    __tablename__ = "purchase_registers"

    id = Column(Integer, primary_key=True, index=True)
    id_external = Column(String(100), unique=True, nullable=True)
    ingestion_log_id = Column(Integer, ForeignKey("data_ingestion_logs.id"), nullable=True)
    supplier_id = Column(String(100), nullable=True)
    supplier_pk_id = Column(Integer, ForeignKey("suppliers.id"), nullable=True)
    document_type = Column(String(50), nullable=True)
    purchasing_organization = Column(String(100), nullable=True)
    purchasing_group = Column(String(50), nullable=True)
    company_code = Column(String(50), nullable=True)
    creation_date = Column(Date, nullable=True)
    delivery_date = Column(Date, nullable=True)
    status = Column(String(50), nullable=True)
    payment_terms = Column(String(100), nullable=True)
    incoterms = Column(String(50), nullable=True)
    reference_number = Column(String(100), nullable=True)
    approval_status = Column(String(50), nullable=True)
    goods_receipt_status = Column(String(50), nullable=True)
    invoice_status = Column(String(50), nullable=True)
    description = Column(Text, nullable=True)
    profit_center = Column(String(50), nullable=True)
    cost_center = Column(String(50), nullable=True)
    total_amount = Column(Float, nullable=True)
    currency = Column(String(10), default="AED", nullable=True)
    po_number = Column(String(100), nullable=True)
    invoice_number = Column(String(100), nullable=True)
    invoice_date = Column(Date, nullable=True)
    due_date = Column(Date, nullable=True)
    quantity_purchased = Column(Float, nullable=True)
    fx_rate = Column(Float, nullable=True)
    unitcost_fc = Column(Float, nullable=True)
    unitcost_aed = Column(Float, nullable=True)
    linetotal_aed = Column(Float, nullable=True)
    vat_rate = Column(Float, nullable=True)
    vat_aed = Column(Float, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    supplier = relationship("Supplier", back_populates="purchase_registers")
    ingestion_log = relationship("DataIngestionLog", back_populates="purchase_registers")


class InventoryItem(Base):
    __tablename__ = "inventory_items"
    
    id = Column(Integer, primary_key=True, index=True)
    item_id = Column(String(100), unique=True, nullable=False)
    name = Column(String(255), nullable=False)
    description = Column(Text)
    sku = Column(String(100))
    category = Column(String(100))
    location = Column(String(100))
    supplier_id = Column(Integer, ForeignKey("suppliers.id"))
    customer_supplier_id = Column(Integer, ForeignKey("customers.id"))
    quantity_on_hand = Column(Integer, default=0)
    quantity_reserved = Column(Integer, default=0)
    quantity_on_order = Column(Integer, default=0)
    cost = Column(Float)
    price = Column(Float)
    total_amount = Column(Float)
    last_updated = Column(DateTime, default=datetime.utcnow)
    reorder_level = Column(Integer, default=0)
    serial_number = Column(String(100))
    lot_number = Column(String(100))
    expiry_date = Column(DateTime)
    is_active = Column(Boolean, default=True)
    ingestion_log_id = Column(Integer, ForeignKey("data_ingestion_logs.id"))
    unit_of_measure = Column(String(50), nullable=True)
    secondary_unit_of_measure = Column(String(50), nullable=True)
    material_type = Column(String(50), nullable=True)
    valuation_class = Column(String(50), nullable=True)
    valuation_method = Column(String(50), nullable=True)
    abc_classification = Column(String(10), nullable=True)
    safety_stock = Column(Integer, default=0, nullable=True)
    min_quantity = Column(Integer, default=0, nullable=True)
    max_quantity = Column(Integer, default=0, nullable=True)
    lead_time = Column(Integer, nullable=True)
    shelf_life_days = Column(Integer, nullable=True)
    weight = Column(Float, nullable=True)
    volume = Column(Float, nullable=True)
    hazardous_flag = Column(Boolean, default=False)
    cycle_count_class = Column(String(50), nullable=True)
    last_purchase_date = Column(DateTime, nullable=True)
    profit_center = Column(String(50), nullable=True)
    average_cost = Column(Float, nullable=True)
    source_system_id = Column(String(50), nullable=True, index=True)
    # Rationale: Stores the internal technical key from the source ERP.
    source_primary_key = Column(String(100), nullable=True)
    # Rationale: Critical for multi-currency costing; cost may be tracked in USD while sales are in AED.
    cost_currency = Column(String(3), nullable=True)
    # Rationale: Links the inventory item to the correct General Ledger account for balance sheet valuation.
    gl_inventory_account = Column(String(50), nullable=True)
    # Rationale: Links the item to the correct GL account for Cost of Goods Sold upon sale.
    gl_cog_account = Column(String(50), nullable=True)
    # Rationale: Distinguishes physical inventory (valued) from non-stock items (services, expense items).
    is_valuation_relevant = Column(Boolean, default=True)
    # === Inventory Analytics ===
    opening_inventory = Column(Float, nullable=True)
    units_purchased_q1 = Column(Float, nullable=True)
    units_sold_q1 = Column(Float, nullable=True)
    inventory_age_days = Column(Integer, nullable=True)
    aging_bucket = Column(String(50), nullable=True)
    estimated_receipt_date = Column(DateTime, nullable=True)
    opening_inventory_value_aed = Column(Float, nullable=True)
    purchases_value_aed = Column(Float, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    # Enhanced relationships
    supplier = relationship("Supplier", back_populates="inventory_items")
    customer_supplier = relationship("Customer", back_populates="supplied_items", foreign_keys=[customer_supplier_id])
    ingestion_log = relationship("DataIngestionLog", back_populates="inventory_items")
    sales_order_lines = relationship("SalesOrderLine", back_populates="inventory_item")
    cost_variances = relationship("StandardCostVariance", back_populates="inventory_item")
    purchase_order_lines = relationship("PurchaseOrderLine", back_populates="inventory_item")
    goods_receipt_lines = relationship("GoodsReceiptLine", back_populates="inventory_item")
    inventory_movements = relationship("InventoryMovement", back_populates="inventory_item")
    cogs_records = relationship(
        "CostOfGoodsSold",
        back_populates="inventory_item",
        cascade="all, delete-orphan"
    )


class GoodsReceiptNote(Base):
    __tablename__ = "goods_receipt_notes"

    id = Column(Integer, primary_key=True, index=True)
    id_external = Column(String(100), unique=True, nullable=True, index=True)  # Renamed from grn_number
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=True)
    purchase_order_id = Column(Integer, ForeignKey("purchase_orders.id"))
    ingestion_log_id = Column(Integer, ForeignKey("data_ingestion_logs.id"))
    source_system = Column(String(100))
    supplier_delivery_note = Column(String(150))
    receipt_date = Column(DateTime, nullable=True)
    posting_date = Column(DateTime)
    expected_delivery_date = Column(DateTime)
    warehouse_location = Column(String(255))
    bin_location = Column(String(255))
    received_by = Column(String(100))
    inspected_by = Column(String(100))
    status = Column(String(50), default="received")
    # === QC ===
    qc_required = Column(Boolean, default=False)
    qc_status = Column(String(50))
    qc_notes = Column(Text)
    # === Values ===
    total_received_amount = Column(Float, default=0.0)
    total_accepted_amount = Column(Float, default=0.0)
    total_rejected_amount = Column(Float, default=0.0)
    business_unit = Column(String(100))
    legal_entity_code = Column(String(100))
    cost_center = Column(String(100))
    project_code = Column(String(100))
    spend_category = Column(String(100))
    invoicing_status = Column(String(50), default="not_invoiced")
    hold_reason = Column(String(255))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    supplier = relationship("Supplier", back_populates="goods_receipts")
    purchase_order = relationship("PurchaseOrder", back_populates="goods_receipts")
    ingestion_log = relationship("DataIngestionLog", back_populates="goods_receipts")
    lines = relationship("GoodsReceiptLine", back_populates="goods_receipt_note", cascade="all, delete-orphan")


class GoodsReceiptLine(Base):
    __tablename__ = "goods_receipt_lines"

    id = Column(Integer, primary_key=True, index=True)
    grn_id = Column(Integer, ForeignKey("goods_receipt_notes.id"), nullable=True)
    purchase_order_line_id = Column(Integer, ForeignKey("purchase_order_lines.id"))
    inventory_item_id = Column(Integer, ForeignKey("inventory_items.id"))
    # === Line Details ===
    line_number = Column(Integer)
    sku = Column(String(100))
    item_description = Column(String(255))
    uom = Column(String(50))
    # === Quantities ===
    quantity_received = Column(Float, nullable=True, default=0.0)
    quantity_accepted = Column(Float, default=0.0)
    quantity_rejected = Column(Float, default=0.0)
    # === Values ===
    unit_price = Column(Float, default=0.0)
    line_value_received = Column(Float, default=0.0)
    line_value_accepted = Column(Float, default=0.0)
    line_value_rejected = Column(Float, default=0.0)
    # === Tracking ===
    batch_number = Column(String(100))
    lot_number = Column(String(100))
    serial_number = Column(String(100))
    expiry_date = Column(DateTime)
    warehouse_location = Column(String(255))
    bin_location = Column(String(255))
    # === QC ===
    qc_status = Column(String(50))
    rejection_reason = Column(String(255))
    inspection_notes = Column(Text)
    # === Timestamps ===
    received_timestamp = Column(DateTime, default=datetime.utcnow)
    posted_timestamp = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    goods_receipt_note = relationship("GoodsReceiptNote", back_populates="lines")
    purchase_order_line = relationship("PurchaseOrderLine", back_populates="goods_receipt_lines")
    inventory_item = relationship("InventoryItem", back_populates="goods_receipt_lines")
    inventory_movements = relationship("InventoryMovement", back_populates="grn_line")
    accrual_entries = relationship("AccrualEntry", back_populates="grn_line")


class InventoryMovement(Base):
    __tablename__ = "inventory_movements"

    id = Column(Integer, primary_key=True, index=True)
    id_external = Column(String(100), index=True)
    ingestion_log_id = Column(Integer, ForeignKey("data_ingestion_logs.id"))
    inventory_item_id = Column(Integer, ForeignKey("inventory_items.id"), nullable=True)
    unified_financial_record_id = Column(Integer, ForeignKey("unified_financial_records.id"), nullable=True)
    source_system = Column(String(100))

    # === Reference Document Links ===
    grn_line_id = Column(Integer, ForeignKey("goods_receipt_lines.id"))
    purchase_order_line_id = Column(Integer, ForeignKey("purchase_order_lines.id"))
    sales_order_line_id = Column(Integer, ForeignKey("sales_order_lines.id"))
    reference_document_type = Column(String(50))
    reference_document_number = Column(String(100))
    reference_document_line = Column(String(50))
    # === Movement Details ===
    movement_type = Column(String(50), nullable=True)
    movement_reason = Column(String(255))
    quantity_in = Column(Float, default=0.0)
    quantity_out = Column(Float, default=0.0)
    uom = Column(String(50))
    # === Locations ===
    source_location = Column(String(255))
    source_bin = Column(String(255))
    destination_location = Column(String(255))
    destination_bin = Column(String(255))
    # === Tracking ===
    batch_number = Column(String(100))
    lot_number = Column(String(100))
    serial_number = Column(String(100))
    expiry_date = Column(DateTime)

    unit_cost = Column(Float, default=0.0)
    total_cost = Column(Float, default=0.0)
    currency = Column(String(3), default="AED")
    valuation_method = Column(String(50))
    gl_account_code = Column(String(100))
    gl_account_description = Column(String(255))
    cost_center = Column(String(100))
    project_code = Column(String(100))
    business_unit = Column(String(100))
    legal_entity_code = Column(String(100))
    # === Dates ===
    movement_timestamp = Column(DateTime, default=datetime.utcnow)
    posting_date = Column(DateTime)
    is_reconciled_to_gl = Column(Boolean, default=False)
    reconciliation_notes = Column(Text)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    inventory_item = relationship("InventoryItem", back_populates="inventory_movements")
    grn_line = relationship("GoodsReceiptLine", back_populates="inventory_movements")
    po_line = relationship("PurchaseOrderLine", back_populates="inventory_movements")
    so_line = relationship("SalesOrderLine", back_populates="inventory_movements")
    ingestion_log = relationship("DataIngestionLog", back_populates="inventory_movements")
    unified_financial_record = relationship("UnifiedFinancialRecord", back_populates="inventory_movements")


# =============================================================================
# GENERAL LEDGER & FINANCIALS
# =============================================================================

class GLAccount(Base):
    __tablename__ = "gl_accounts"

    id = Column(Integer, primary_key=True, index=True)
    gl_account_code = Column(String(100), unique=True, nullable=True)
    gl_account_name = Column(String(255), nullable=True)
    account_type = Column(String(50))
    account_subtype = Column(String(100))
    is_pl_account = Column(Boolean, default=False)
    is_bs_account = Column(Boolean, default=False)
    # === Attributes ===
    cash_flow_classification = Column(String(50))
    parent_account_code = Column(String(100))
    tax_relevant_flag = Column(Boolean, default=False)
    is_active = Column(Boolean, default=True)
    # === Scope ===
    legal_entity_code = Column(String(100))
    business_unit = Column(String(100))

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    ap_invoice_lines = relationship("APInvoiceLine", back_populates="gl_account")
    trial_balance_snapshots = relationship("TrialBalanceSnapshot", back_populates="gl_account",
                                           cascade="all, delete-orphan")


class GeneralLedger(Base):
    __tablename__ = "gl_entries"

    id = Column(Integer, primary_key=True, index=True)
    id_external = Column(String(100), unique=True, nullable=True)  # Renamed from gl_entry_number
    ingestion_log_id = Column(Integer, ForeignKey("data_ingestion_logs.id"))
    # === Links ===
    journal_id = Column(String(100), nullable=True)
    # === Dates ===
    posting_date = Column(DateTime)
    transaction_date = Column(DateTime)

    gl_account = Column(String(50))
    debit_amount = Column(Float, default=0.0)
    credit_amount = Column(Float, default=0.0)
    currency = Column(String(3), default="AED")
    # === Context ===
    document_type = Column(String(50))
    reference_number = Column(String(100))
    company_code = Column(String(50))
    cost_center = Column(String(50), nullable=True)
    profit_center = Column(String(50), nullable=True)
    functional_area = Column(String(50), nullable=True)
    tax_code = Column(String(50), nullable=True)
    status = Column(String(50))
    reversal_indicator = Column(Boolean, default=False)
    user_id = Column(String(50))
    description = Column(Text)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    ingestion_log = relationship("DataIngestionLog", back_populates="gl_entries")


class TrialBalance(Base):
    __tablename__ = "trial_balances"

    id = Column(Integer, primary_key=True, index=True)
    ingestion_log_id = Column(Integer, ForeignKey("data_ingestion_logs.id"))

    period_start = Column(DateTime)
    period_end = Column(DateTime)
    fiscal_year = Column(Integer)
    company_code = Column(String(50))
    gl_account = Column(String(50))
    account_description = Column(String(255))
    debit_balance = Column(Float, default=0.0)
    credit_balance = Column(Float, default=0.0)
    net_balance = Column(Float)
    currency = Column(String(3), default="AED")
    balance_type = Column(String(50))
    cost_center = Column(String(50), nullable=True)
    profit_center = Column(String(50), nullable=True)
    segment = Column(String(50), nullable=True)
    adjusted_flag = Column(Boolean, default=False)
    status = Column(String(50))
    reference_number = Column(String(100), nullable=True)
    description = Column(Text)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    ingestion_log = relationship("DataIngestionLog", back_populates="trial_balances")


class TrialBalanceSnapshot(Base):
    __tablename__ = "trial_balance_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    id_external = Column(String(100), index=True)
    ingestion_log_id = Column(Integer, ForeignKey("data_ingestion_logs.id"))
    gl_account_id = Column(Integer, ForeignKey("gl_accounts.id"), nullable=True)
    source_system = Column(String(100))

    fiscal_year = Column(Integer, nullable=True)
    fiscal_period = Column(String(20), nullable=True)
    period_start = Column(DateTime, nullable=True)
    period_end = Column(DateTime, nullable=True)
    legal_entity_code = Column(String(100), nullable=True)
    business_unit = Column(String(100))
    # === Account Details ===
    gl_account_code = Column(String(100), nullable=True)
    gl_account_name = Column(String(255), nullable=True)

    currency = Column(String(3), nullable=True, default="AED")
    opening_debit = Column(Float, default=0.0)
    opening_credit = Column(Float, default=0.0)
    period_debit = Column(Float, default=0.0)
    period_credit = Column(Float, default=0.0)
    closing_debit = Column(Float, default=0.0)
    closing_credit = Column(Float, default=0.0)
    net_balance = Column(Float, default=0.0)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    gl_account = relationship("GLAccount", back_populates="trial_balance_snapshots")
    ingestion_log = relationship("DataIngestionLog", back_populates="trial_balance_snapshots")


class JournalBatch(Base):
    __tablename__ = "journal_batches"
    id = Column(Integer, primary_key=True, index=True)
    id_external = Column(String(100), unique=True, nullable=True)  # Renamed from batch_number
    name = Column(String(255))
    description = Column(Text)
    status = Column(String(50))
    created_by = Column(String(50))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    journal_headers = relationship("JournalHeader", back_populates="batch")


class JournalHeader(Base):
    __tablename__ = "journal_headers"

    id = Column(Integer, primary_key=True, index=True)
    id_external = Column(String(100), unique=True, nullable=True)  # Renamed from journal_number
    batch_id = Column(Integer, ForeignKey("journal_batches.id"), nullable=True)
    ingestion_log_id = Column(Integer, ForeignKey("data_ingestion_logs.id"))

    name = Column(String(255))
    description = Column(Text)
    period_name = Column(String(50))
    fiscal_year = Column(Integer)
    posting_date = Column(DateTime)
    document_date = Column(DateTime)
    effective_date = Column(DateTime)
    # === Type & Status ===
    source = Column(String(50))
    category = Column(String(50))
    currency = Column(String(3), default="AED")
    status = Column(String(50))
    actual_flag = Column(String(1))
    reversal_flag = Column(Boolean, default=False)
    created_by = Column(String(50))
    company_code = Column(String(50))
    reference_number = Column(String(100))
    tax_status = Column(String(50), nullable=True)
    multi_currency_flag = Column(Boolean, default=False)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    ingestion_log = relationship("DataIngestionLog", back_populates="journal_headers")
    batch = relationship("JournalBatch", back_populates="journal_headers")
    journal_lines = relationship("JournalLine", back_populates="journal_header", cascade="all, delete-orphan")


class JournalLine(Base):
    __tablename__ = "journal_lines"
    id = Column(Integer, primary_key=True, index=True)
    journal_header_id = Column(Integer, ForeignKey("journal_headers.id"), nullable=True)
    line_number = Column(Integer)
    gl_account = Column(String(50))
    debit_amount = Column(Float, default=0.0)
    credit_amount = Column(Float, default=0.0)
    currency = Column(String(3), default="AED")
    description = Column(Text)
    cost_center = Column(String(50), nullable=True)
    profit_center = Column(String(50), nullable=True)
    project_code = Column(String(100), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    journal_header = relationship("JournalHeader", back_populates="journal_lines")


class AccrualEntry(Base):
    __tablename__ = "accrual_entries"

    id = Column(Integer, primary_key=True, index=True)
    id_external = Column(String(100), unique=True, nullable=True)  # Renamed from accrual_number
    ingestion_log_id = Column(Integer, ForeignKey("data_ingestion_logs.id"))
    unified_financial_record_id = Column(Integer, ForeignKey("unified_financial_records.id"), nullable=True)
    source_system = Column(String(100))
    # === Source Links ===
    source_reference_type = Column(String(100))
    source_reference_id = Column(String(100))
    supplier_id = Column(Integer, ForeignKey("suppliers.id"))
    purchase_order_line_id = Column(Integer, ForeignKey("purchase_order_lines.id"))
    grn_line_id = Column(Integer, ForeignKey("goods_receipt_lines.id"))
    # === Dates ===
    accrual_period_start = Column(DateTime, nullable=True)
    accrual_period_end = Column(DateTime, nullable=True)
    accrual_posting_date = Column(DateTime, nullable=True)
    scheduled_reversal_date = Column(DateTime)
    actual_reversal_date = Column(DateTime)
    # === Control ===
    auto_reversal_flag = Column(Boolean, default=True)
    is_reversed = Column(Boolean, default=False)
    reversal_journal_reference = Column(String(100))
    status = Column(String(50), default="posted")
    description = Column(String(255), nullable=True)

    total_amount = Column(Float, nullable=True, default=0.0)
    currency = Column(String(3), nullable=True, default="AED")
    fx_rate_used = Column(Float)
    fx_gain_loss_amount = Column(Float, default=0.0)
    business_unit = Column(String(100))
    legal_entity_code = Column(String(100))
    cost_center = Column(String(100))
    project_code = Column(String(100))
    spend_category = Column(String(100))
    notes = Column(Text)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    supplier = relationship("Supplier", back_populates="accrual_entries")
    purchase_order_line = relationship("PurchaseOrderLine", back_populates="accrual_entries")
    grn_line = relationship("GoodsReceiptLine", back_populates="accrual_entries")
    ingestion_log = relationship("DataIngestionLog", back_populates="accrual_entries")
    unified_financial_record = relationship("UnifiedFinancialRecord", back_populates="accrual_entries")
    lines = relationship("AccrualLine", back_populates="accrual_entry", cascade="all, delete-orphan")


class AccrualLine(Base):
    __tablename__ = "accrual_lines"

    id = Column(Integer, primary_key=True, index=True)
    accrual_entry_id = Column(Integer, ForeignKey("accrual_entries.id"), nullable=True)
    gl_account_code = Column(String(100), nullable=True)
    gl_account_description = Column(String(255))
    cost_center = Column(String(100))
    project_code = Column(String(100))
    business_unit = Column(String(100))
    legal_entity_code = Column(String(100))
    line_description = Column(String(255))
    debit_amount = Column(Float, default=0.0)
    credit_amount = Column(Float, default=0.0)
    currency = Column(String(3), default="AED")
    posting_date = Column(DateTime)
    scheduled_reversal_date = Column(DateTime)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    accrual_entry = relationship("AccrualEntry", back_populates="lines")


class FixedAsset(Base):
    __tablename__ = "fixed_assets"

    id = Column(Integer, primary_key=True, index=True)
    id_external = Column(String(100), unique=True, nullable=True, index=True)
    ingestion_log_id = Column(Integer, ForeignKey("data_ingestion_logs.id"))
    supplier_id = Column(Integer, ForeignKey("suppliers.id"))
    source_system = Column(String(100))
    asset_subnumber = Column(String(100))
    asset_description = Column(String(255), nullable=True)
    asset_class = Column(String(100), nullable=True)
    asset_category = Column(String(100))
    is_tangible = Column(Boolean, default=True)
    cost_center = Column(String(100))
    business_unit = Column(String(100))
    location = Column(String(255))
    serial_number = Column(String(100))
    tag_number = Column(String(100))
    po_number = Column(String(100))
    invoice_reference = Column(String(100))
    warranty_expiry = Column(DateTime)
    acquisition_date = Column(DateTime, nullable=True)
    capitalization_date = Column(DateTime)
    acquisition_cost = Column(Float, nullable=True)
    currency = Column(String(3), default="AED")
    salvage_value = Column(Float, default=0.0)
    depreciation_method = Column(String(100))
    useful_life_months = Column(Integer)
    depreciation_start_date = Column(DateTime)
    last_depreciation_run = Column(DateTime)
    accumulated_depreciation = Column(Float, default=0.0)
    net_book_value = Column(Float, default=0.0)
    status = Column(String(50), default="active")
    is_leased = Column(Boolean, default=False)
    lease_end_date = Column(DateTime)
    disposal_date = Column(DateTime)
    disposal_method = Column(String(100))
    disposal_proceeds = Column(Float)
    impairment_flag = Column(Boolean, default=False)
    impairment_amount = Column(Float, default=0.0)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    supplier = relationship("Supplier", back_populates="fixed_assets")
    ingestion_log = relationship("DataIngestionLog", back_populates="fixed_assets")


class Expense(Base):
    __tablename__ = "expenses"

    id = Column(Integer, primary_key=True, index=True)
    id_external = Column(String(100), unique=True, nullable=True)
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=True)
    employee_id = Column(Integer, nullable=True)
    ingestion_log_id = Column(Integer, ForeignKey("data_ingestion_logs.id"))

    date = Column(DateTime)
    due_date = Column(DateTime)

    total_amount = Column(Float)
    currency = Column(String(3), default="AED")
    subtotal_amount = Column(Float)
    tax_amount = Column(Float)
    status = Column(String(50))
    payment_terms = Column(String(100))
    reference_number = Column(String(100))
    purpose = Column(Text)
    expense_category = Column(String(100))
    expense_type = Column(String(100))
    cost_center = Column(String(50))
    profit_center = Column(String(50))
    gl_account = Column(String(50))
    company_code = Column(String(50))
    tax_code = Column(String(50))
    project_id = Column(String(50), nullable=True)
    payment_method = Column(String(50))
    approval_status = Column(String(50))
    payment_block = Column(String(50))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    supplier = relationship("Supplier", back_populates="expenses")
    ingestion_log = relationship("DataIngestionLog", back_populates="expenses")
    payables = relationship("AccountsPayable", back_populates="expense")


class TravelExpense(Base):
    __tablename__ = "travel_expenses"
    id = Column(Integer, primary_key=True, index=True)
    id_external = Column(String(100), unique=True, nullable=True)
    employee_id = Column(Integer, ForeignKey("employees.id"))
    trip_purpose = Column(String(255))
    start_date = Column(DateTime)
    end_date = Column(DateTime)
    destination = Column(String(255))
    total_amount = Column(Float, default=0.0)
    currency = Column(String(3), default="AED")
    status = Column(String(50))
    approval_status = Column(String(50))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    employee = relationship("Employee", backref="travel_expenses")
    lines = relationship("TravelExpenseLine", back_populates="travel_expense", cascade="all, delete-orphan")


class TravelExpenseLine(Base):
    __tablename__ = "travel_expense_lines"

    id = Column(Integer, primary_key=True, index=True)
    travel_expense_id = Column(Integer, ForeignKey("travel_expenses.id"), nullable=True)
    ingestion_log_id = Column(Integer, ForeignKey("data_ingestion_logs.id"))

    expense_category = Column(String(50))
    expense_type = Column(String(100))
    amount = Column(Float)
    currency = Column(String(3), default="AED")
    tax_amount = Column(Float, default=0.0)
    personal_amount = Column(Float, default=0.0)
    transaction_date = Column(DateTime)
    merchant_name = Column(String(255))
    location = Column(String(100))
    description = Column(Text)
    receipt_required = Column(Boolean, default=True)
    policy_violation = Column(String(50), nullable=True)
    attendees = Column(JSON, nullable=True)
    check_in_date = Column(DateTime, nullable=True)
    check_out_date = Column(DateTime, nullable=True)
    nights_stayed = Column(Integer, nullable=True)
    room_rate = Column(Float, nullable=True)
    airline = Column(String(100), nullable=True)
    flight_number = Column(String(50), nullable=True)
    flight_class = Column(String(50), nullable=True)
    departure_airport = Column(String(50), nullable=True)
    arrival_airport = Column(String(50), nullable=True)
    baggage_fee = Column(Float, default=0.0, nullable=True)
    gl_account = Column(String(50), nullable=True)
    cost_center = Column(String(50), nullable=True)
    profit_center = Column(String(50), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    ingestion_log = relationship("DataIngestionLog", back_populates="travel_expense_lines")
    travel_expense = relationship("TravelExpense", back_populates="lines")


class HumanResourcesCost(Base):
    __tablename__ = "human_resources_costs"

    id = Column(Integer, primary_key=True, index=True)
    id_external = Column(String(100), unique=True, nullable=True)  # Renamed from cost_id
    employee_id = Column(Integer, ForeignKey("employees.id"), nullable=True)
    ingestion_log_id = Column(Integer, ForeignKey("data_ingestion_logs.id"))

    period_start = Column(DateTime)
    period_end = Column(DateTime)
    # === Cost Components ===
    base_salary = Column(Float)
    bonus_amount = Column(Float, default=0.0)
    overtime_amount = Column(Float, default=0.0)
    benefits_amount = Column(Float, default=0.0)
    deductions_amount = Column(Float, default=0.0)
    employer_contributions = Column(Float, default=0.0)
    net_pay = Column(Float)
    total_cost = Column(Float)
    currency = Column(String(3), default="AED")
    # === Type ===
    status = Column(String(50))
    wage_type = Column(String(50))
    hours_worked = Column(Float, nullable=True)
    headcount_type = Column(String(50))
    # === Extras ===
    tax_amount = Column(Float, default=0.0)
    pension_contribution = Column(Float, default=0.0)
    training_cost = Column(Float, default=0.0)
    recruitment_cost = Column(Float, default=0.0)
    company_code = Column(String(50))
    cost_center = Column(String(50), nullable=True)
    profit_center = Column(String(50), nullable=True)
    gl_account = Column(String(50), nullable=True)
    description = Column(Text)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    employee = relationship("Employee", back_populates="hr_costs")
    ingestion_log = relationship("DataIngestionLog", back_populates="hr_costs")


class BudgetVersion(Base):
    __tablename__ = "budget_versions"

    id = Column(Integer, primary_key=True, index=True)
    id_external = Column(String(100), unique=True)
    ingestion_log_id = Column(Integer, ForeignKey("data_ingestion_logs.id"))
    source_system = Column(String(100))

    version_name = Column(String(150), nullable=True)
    scenario_type = Column(String(50), nullable=True)
    fiscal_year_start = Column(Integer, nullable=True)
    fiscal_year_end = Column(Integer, nullable=True)
    effective_date = Column(DateTime, nullable=True)
    status = Column(String(50), default="active")
    currency = Column(String(3), default="AED")

    owner = Column(String(100))
    approval_notes = Column(Text)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    ingestion_log = relationship("DataIngestionLog", back_populates="budget_versions")
    lines = relationship("BudgetLine", back_populates="budget_version", cascade="all, delete-orphan")
    kpi_annotations = relationship("KPIAnnotation", back_populates="budget_version")


class BudgetLine(Base):
    __tablename__ = "budget_lines"

    id = Column(Integer, primary_key=True, index=True)
    budget_version_id = Column(Integer, ForeignKey("budget_versions.id"), nullable=True)
    fiscal_year = Column(Integer, nullable=True)
    fiscal_period = Column(String(20), nullable=True)
    period_start = Column(DateTime, nullable=True)
    period_end = Column(DateTime, nullable=True)

    amount_planned = Column(Float, nullable=True, default=0.0)
    currency = Column(String(3), default="AED")
    driver_volume = Column(Float, default=0.0)
    driver_price_per_unit = Column(Float, default=0.0)
    driver_notes = Column(Text)

    gl_account_code = Column(String(100))
    gl_account_description = Column(String(255))
    pl_bs_class = Column(String(50))
    business_unit = Column(String(100))
    legal_entity_code = Column(String(100))
    cost_center = Column(String(100))
    project_code = Column(String(100))
    customer_segment = Column(String(100))
    product_family = Column(String(100))
    sku = Column(String(100))
    assumption_notes = Column(Text)
    risk_level = Column(String(50))

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    budget_version = relationship("BudgetVersion", back_populates="lines")


class StandardCostVariance(Base):
    __tablename__ = "standard_cost_variances"

    id = Column(Integer, primary_key=True, index=True)
    ingestion_log_id = Column(Integer, ForeignKey("data_ingestion_logs.id"))
    inventory_item_id = Column(Integer, ForeignKey("inventory_items.id"), nullable=True)
    source_system = Column(String(100))

    business_unit = Column(String(100), nullable=True)
    cost_center = Column(String(100))
    sku = Column(String(100))
    work_order_number = Column(String(100))
    production_batch = Column(String(100))
    fiscal_year = Column(Integer, nullable=True)
    fiscal_period = Column(String(20), nullable=True)
    period_start = Column(DateTime, nullable=True)
    period_end = Column(DateTime, nullable=True)

    units_produced = Column(Float, default=0.0)
    units_scrapped = Column(Float, default=0.0)
    scrap_cost_impact = Column(Float, default=0.0)

    standard_unit_cost = Column(Float, nullable=True)
    actual_unit_cost = Column(Float, nullable=True)
    total_standard_cost = Column(Float, nullable=True)
    total_actual_cost = Column(Float, nullable=True)

    total_cost_variance_amount = Column(Float, nullable=True)
    total_cost_variance_per_unit = Column(Float, nullable=True)
    material_price_variance = Column(Float, default=0.0)
    material_usage_variance = Column(Float, default=0.0)
    labor_rate_variance = Column(Float, default=0.0)
    labor_efficiency_variance = Column(Float, default=0.0)
    overhead_spending_variance = Column(Float, default=0.0)
    overhead_volume_variance = Column(Float, default=0.0)
    other_variance = Column(Float, default=0.0)

    root_cause_notes = Column(Text)
    owner = Column(String(100))

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    inventory_item = relationship("InventoryItem", back_populates="cost_variances")
    ingestion_log = relationship("DataIngestionLog", back_populates="cost_variances")


class KPIAnnotation(Base):
    __tablename__ = "kpi_annotations"

    id = Column(Integer, primary_key=True, index=True)
    id_external = Column(String(100), index=True)
    ingestion_log_id = Column(Integer, ForeignKey("data_ingestion_logs.id"))
    budget_version_id = Column(Integer, ForeignKey("budget_versions.id"))
    customer_id = Column(Integer, ForeignKey("customers.id"))
    supplier_id = Column(Integer, ForeignKey("suppliers.id"))
    source_system = Column(String(100))

    kpi_name = Column(String(150), nullable=True)
    kpi_submetric = Column(String(150))
    comparison_scenario = Column(String(50))
    fiscal_year = Column(Integer, nullable=True)
    fiscal_period = Column(String(20), nullable=True)
    period_start = Column(DateTime, nullable=True)
    period_end = Column(DateTime, nullable=True)

    business_unit = Column(String(100))
    legal_entity_code = Column(String(100))
    cost_center = Column(String(100))
    project_code = Column(String(100))
    sku = Column(String(100))
    product_family = Column(String(100))
    sales_region = Column(String(100))

    actual_value = Column(Float)
    planned_value = Column(Float)
    variance_value = Column(Float)
    variance_pct = Column(Float)
    variance_driver = Column(String(100))
    severity = Column(String(50))

    narrative = Column(Text, nullable=True)
    action_plan = Column(Text)
    owner = Column(String(100))
    owner_role = Column(String(100))

    approval_status = Column(String(50), default="draft")
    approval_timestamp = Column(DateTime)
    approved_by = Column(String(100))

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    budget_version = relationship("BudgetVersion", back_populates="kpi_annotations")
    ingestion_log = relationship("DataIngestionLog", back_populates="kpi_annotations")
    customer = relationship("Customer", back_populates="kpi_annotations")
    supplier = relationship("Supplier", back_populates="kpi_annotations")
    history = relationship("KPIAnnotationHistory", back_populates="annotation", cascade="all, delete-orphan")


class KPIAnnotationHistory(Base):
    __tablename__ = "kpi_annotation_history"

    id = Column(Integer, primary_key=True, index=True)
    kpi_annotation_id = Column(Integer, ForeignKey("kpi_annotations.id"), nullable=True)
    snapshot_timestamp = Column(DateTime, default=datetime.utcnow, nullable=True)

    approval_status = Column(String(50))
    narrative = Column(Text)
    action_plan = Column(Text)
    owner = Column(String(100))
    approved_by = Column(String(100))

    actual_value = Column(Float)
    planned_value = Column(Float)
    variance_value = Column(Float)
    variance_pct = Column(Float)

    created_at = Column(DateTime, default=datetime.utcnow)

    annotation = relationship("KPIAnnotation", back_populates="history")


class CostOfGoodsSold(Base):
    """
    Represents the Cost of Goods Sold (COGS) records.
    Each row captures the accumulated direct costs associated with the production
    or procurement of goods sold, enabling precise Gross Margin analysis and
    inventory valuation for financial reporting.
    """
    __tablename__ = "cogs_records"

    __table_args__ = {
        "comment": (
            "Stores granular COGS data. Links specific inventory costs to sales transactions "
            "to calculate Gross Profit and track product-level profitability."
        )
    }

    id = Column(Integer, primary_key=True, index=True)
    cogs_reference_number = Column(String(100), unique=True, nullable=False)
    ingestion_log_id = Column(Integer, ForeignKey("data_ingestion_logs.id"))
    source_system_id = Column(String(50), nullable=True, index=True)
    source_primary_key = Column(String(100), nullable=True)

    invoice_id = Column(Integer, ForeignKey("invoices.id"), nullable=True)
    invoice_line_id = Column(Integer, ForeignKey("invoice_lines.id"), nullable=True)
    inventory_item_id = Column(Integer, ForeignKey("inventory_items.id"), nullable=False)
    warehouse_location = Column(String(255), nullable=True)

    recognition_date = Column(DateTime, nullable=False)
    inventory_out_date = Column(DateTime, nullable=True)
    fiscal_year = Column(Integer, nullable=True)
    accounting_period = Column(Integer, nullable=True)

    unit_cost = Column(Float, nullable=False)
    quantity_sold = Column(Float, nullable=False)
    total_cogs_amount = Column(Float, nullable=False)

    base_product_cost = Column(Float, default=0.0)
    inbound_freight_cost = Column(Float, default=0.0)
    duties_and_taxes_cost = Column(Float, default=0.0)
    direct_labor_cost = Column(Float, default=0.0)
    overhead_cost = Column(Float, default=0.0)

    valuation_method = Column(String(20), default="FIFO")
    currency = Column(String(3), default="AED")
    exchange_rate = Column(Float, default=1.0)
    local_currency_cogs = Column(Float, nullable=True)

    company_code = Column(String(50), nullable=True)
    business_unit = Column(String(100), nullable=True)
    profit_center = Column(String(50), nullable=True)
    cost_center = Column(String(50), nullable=True)

    is_reversal = Column(Boolean, default=False)
    original_cogs_id = Column(Integer, ForeignKey("cogs_records.id"), nullable=True)
    gl_journal_id = Column(Integer, nullable=True)
    snapshot_date = Column(DateTime)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    invoice = relationship("Invoice", foreign_keys=[invoice_id])
    invoice_line = relationship("InvoiceLine", foreign_keys=[invoice_line_id])
    inventory_item = relationship("InventoryItem", back_populates="cogs_records", foreign_keys=[inventory_item_id])
    ingestion_log = relationship("DataIngestionLog")
    original_cogs_record = relationship(
        "CostOfGoodsSold",
        remote_side=[id],
        backref="reversals",
        foreign_keys=[original_cogs_id]
    )