# utils/admin.py
from sqladmin import ModelView
from sqlalchemy import inspect
from database.base import Base

from auth.models import User
from core_data_transformation.models import Customer, Invoice, AccountsReceivable, DataIngestionLog
from core_data_transformation.models_extended import Supplier, AccountsPayable, PurchaseRegister
from interactive_dashboard.models import Dashboard

class UserAdmin(ModelView, model=User):
    column_list = [User.id, User.email, User.full_name, User.is_active, User.is_superuser]
    column_searchable_list = [User.email, User.full_name]
    column_sortable_list = [User.id, User.email]
    form_excluded_columns = ["hashed_password"]


class CustomerAdmin(ModelView, model=Customer):
    name = "Customer"
    name_plural = "Customers"
    category = "Core Data"

    column_list = [
        Customer.id,
        Customer.name,
        Customer.id_external,
        Customer.country,
        Customer.region,
        Customer.business_unit,
        Customer.customer_segment,
        Customer.is_active,
        Customer.is_credit_blocked,
        Customer.credit_limit,
    ]

    # 🔍 Use search for text fields
    column_searchable_list = [
        Customer.name,
        Customer.id_external,
        Customer.email,
        Customer.tax_id,
        Customer.country,
        Customer.region,
        Customer.industry,
    ]

    # disable filters completely
    column_filters = []

    column_sortable_list = [
        Customer.id,
        Customer.name,
        Customer.credit_limit,
    ]

    form_excluded_columns = [
        "created_at",
        "updated_at",
        "ingestion_log",
        "invoices",
        "receivables",
        "sales_orders",
        "children",
        "supplied_items",
        "kpi_annotations",
    ]


class InvoiceAdmin(ModelView, model=Invoice):
    name = "Invoice"
    name_plural = "Invoices"
    category = "Core Data"

    column_list = [
        "id",
        "id_external",
        "customer_id",
        "invoice_date",
        "due_date",
        "status",
        "invoice_type",
        "total_amount",
        "balance_due",
        "currency",
        "company_code",
        "region",
    ]

    column_searchable_list = [
        "id_external",
        "gl_document_number",
        "company_code",
        "salesperson_name",
        "region",
    ]

    column_filters = []

    column_sortable_list = [
        "id",
        "id_external",
        "invoice_date",
        "due_date",
        "total_amount",
        "balance_due",
    ]

    form_excluded_columns = [
        "ingestion_log",
        "customer",
        "invoice_lines",
        "bill_to_customer",
        "ship_to_customer",
        "receivables",
        "sales_orders",
    ]


class AccountsReceivableAdmin(ModelView, model=AccountsReceivable):
    name = "Accounts Receivable"
    name_plural = "Accounts Receivable"
    category = "Core Data"

    column_list = [
        AccountsReceivable.id,
        AccountsReceivable.customer_id,
        AccountsReceivable.invoice_id,
        AccountsReceivable.billing_date,
        AccountsReceivable.due_date,
        AccountsReceivable.status,
        AccountsReceivable.amount,
        AccountsReceivable.outstanding_amount,
        AccountsReceivable.currency,
        AccountsReceivable.aging_bucket,
        AccountsReceivable.days_past_due,
        AccountsReceivable.company_code,
    ]

    column_searchable_list = [
        AccountsReceivable.gl_account,
        AccountsReceivable.company_code,
        AccountsReceivable.salesperson_name,
        AccountsReceivable.region,
        AccountsReceivable.invoice_description,
    ]

    column_filters = []

    column_sortable_list = [
        AccountsReceivable.id,
        AccountsReceivable.billing_date,
        AccountsReceivable.due_date,
        AccountsReceivable.amount,
        AccountsReceivable.outstanding_amount,
        AccountsReceivable.days_past_due,
    ]

    form_excluded_columns = [
        "created_at",
        "updated_at",
        "ingestion_log",
        "customer",
        "invoice",
    ]

class DataIngestionLogAdmin(ModelView, model=DataIngestionLog):
    name = "Data Ingestion Log"
    name_plural = "Data Ingestion Logs"
    category = "Core Data"

    # Columns shown in list view
    column_list = [
        "id",
        "user_id",
        "file_name",
        "source_type",
        "source_system",
        "business_unit",
        "status",
        "rows_processed",
        "rows_inserted",
        "quality_score",
        "anomalies_detected",
        "started_at",
        "completed_at",
    ]

    # Searchable fields
    column_searchable_list = [
        "file_name",
        "source_system",
        "business_unit",
        "status",
    ]

    column_filters = []

    # Sortable fields
    column_sortable_list = [
        "id",
        "user_id",
        "file_name",
        "rows_processed",
        "rows_inserted",
        "quality_score",
        "anomalies_detected",
        "started_at",
        "completed_at",
    ]

    # Exclude relationships from form editing
    form_excluded_columns = [
        "customers",
        "invoices",
        "inventory_items",
        "suppliers",
        "expenses",
        "receivables",
        "payables",
        "purchase_registers",
        "travel_expense_lines",
        "hr_costs",
        "employees",
        "trial_balances",
        "gl_entries",
        "journal_headers",
        "fixed_assets",
        "cost_variances",
        "sales_orders",
        "ap_invoices",
        "purchase_orders",
        "goods_receipts",
        "inventory_movements",
        "accrual_entries",
        "budget_versions",
        "kpi_annotations",
        "trial_balance_snapshots",
        "invoice_lines",
        "financial_records",
    ]

class DashboardAdmin(ModelView, model=Dashboard):
    name = "Dashboard"
    name_plural = "Dashboards"
    category = "Dashboards"

    # Columns shown in list view
    column_list = [
        "id",
        "name",
        "description",
        "is_public",
        "created_by",
        "created_at",
        "updated_at",
    ]

    # Searchable fields
    column_searchable_list = [
        "name",
        "description",
        "created_by",
    ]

    # Filters (must be SQLAlchemy column objects)
    column_filters = []

    # Sortable fields
    column_sortable_list = [
        "id",
        "name",
        "created_by",
        "created_at",
        "updated_at",
    ]

    # Exclude JSON configs and relationships from form editing
    form_excluded_columns = [
        "layout_config",
        "data_filters",
        "analysis_results",
        "dashboard_components",
    ]


class SupplierAdmin(ModelView, model=Supplier):
    name = "Supplier"
    name_plural = "Suppliers"
    category = "Core Data"

    column_list = [
        Supplier.id,
        Supplier.name,
        Supplier.id_external,
        Supplier.country,
        Supplier.region,
        Supplier.business_type,
        Supplier.supplier_type,
        Supplier.payment_terms,
        Supplier.supplier_status,
        Supplier.is_active,
    ]

    column_searchable_list = [
        Supplier.name,
        Supplier.id_external,
        Supplier.country,
        Supplier.region,
        Supplier.tax_id,
        Supplier.vat_registration_number,
        Supplier.contact_email,
        Supplier.contact_phone
    ]

    column_filters = []

    column_sortable_list = [
        Supplier.id,
        Supplier.name,
        Supplier.supplier_status,
        Supplier.country,
    ]

    form_excluded_columns = [
        "created_at",
        "updated_at",
        "ingestion_log",
        "children",
        "inventory_items",
        "expenses",
        "payables",
        "purchase_registers",
        "fixed_assets",
        "ap_invoices",
        "purchase_orders",
        "goods_receipts",
        "accrual_entries",
        "kpi_annotations",
    ]


class AccountsPayableAdmin(ModelView, model=AccountsPayable):
    name = "Accounts Payable"
    name_plural = "Accounts Payable"
    category = "Core Data"

    column_list = [
        AccountsPayable.id,
        AccountsPayable.id_external,
        AccountsPayable.supplier_id,
        AccountsPayable.transaction_date,
        AccountsPayable.due_date,
        AccountsPayable.amount,
        AccountsPayable.open_amount,
        AccountsPayable.paid_amount,
        AccountsPayable.currency,
        AccountsPayable.status,
        AccountsPayable.aging_bucket,
        AccountsPayable.company_code,
    ]

    column_searchable_list = [
        AccountsPayable.id_external,
        AccountsPayable.reference_number,
        AccountsPayable.gl_account,
        AccountsPayable.company_code,
        AccountsPayable.status,
    ]

    column_filters = []

    column_sortable_list = [
        AccountsPayable.id,
        AccountsPayable.transaction_date,
        AccountsPayable.due_date,
        AccountsPayable.amount,
        AccountsPayable.open_amount,
        AccountsPayable.paid_amount,
    ]

    form_excluded_columns = [
        "created_at",
        "updated_at",
        "supplier",
        "expense",
        "ingestion_log",
    ]


class PurchaseRegisterAdmin(ModelView, model=PurchaseRegister):
    name = "Purchase Register"
    name_plural = "Purchase Registers"
    category = "Core Data"

    column_list = [
        PurchaseRegister.id,
        PurchaseRegister.id_external,
        PurchaseRegister.supplier_id,
        PurchaseRegister.document_type,
        PurchaseRegister.po_number,
        PurchaseRegister.invoice_number,
        PurchaseRegister.total_amount,
        PurchaseRegister.currency,
        PurchaseRegister.status,
        PurchaseRegister.approval_status,
        PurchaseRegister.company_code,
        PurchaseRegister.creation_date,
    ]

    column_searchable_list = [
        PurchaseRegister.id_external,
        PurchaseRegister.po_number,
        PurchaseRegister.invoice_number,
        PurchaseRegister.reference_number,
        PurchaseRegister.company_code,
    ]

    column_filters = []

    column_sortable_list = [
        PurchaseRegister.id,
        PurchaseRegister.creation_date,
        PurchaseRegister.delivery_date,
        PurchaseRegister.total_amount,
        PurchaseRegister.due_date,
        PurchaseRegister.invoice_date,
    ]

    form_excluded_columns = [
        "created_at",
        "updated_at",
        "supplier",
        "ingestion_log",
    ]


# ----------------------------------------------------------------------
# Helper: auto-register ModelViews for all mapped classes found on Base
# ----------------------------------------------------------------------
def get_mapped_classes():
    """
    Returns all ORM classes mapped to Base (declared models).
    """
    mapped = []
    # Base.registry may be different depending on SQLAlchemy version.
    # We use the inspect mechanism to be robust.
    for cls in Base._decl_class_registry.values():
        try:
            # filter out special entries like _sa_module_registry
            if isinstance(cls, type):
                mapper = inspect(cls, raiseerr=False)
                if mapper is not None:
                    mapped.append(cls)
        except Exception:
            # ignore non-model registry entries
            continue
    return mapped

# Example: you can use get_mapped_classes() to list all models and build ModelViews dynamically.
# But we'll keep ModelViews explicit so you can customize per-model fields.
