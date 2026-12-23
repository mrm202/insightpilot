# services/excel_parser.py
import pandas as pd
from io import BytesIO
from datetime import timezone
from utils.logger import logger


# -------------------------
# Safe casting helpers
# -------------------------

def safe_float(value, default=0.0):
    if pd.isna(value):
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def safe_int(value, default=0):
    if pd.isna(value):
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def safe_bool(value, default=True):
    if pd.isna(value):
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in ("true", "1", "yes", "y")
    return bool(value)


def safe_datetime(value):
    if pd.isna(value):
        return None
    try:
        return value.to_pydatetime().replace(tzinfo=timezone.utc)
    except Exception:
        return None

def safe_external_id(value):
    if pd.isna(value):
        return None
    value = str(value).strip()
    if not value or value.lower() == "nat":
        return None
    return value


# -------------------------
# Customers
# -------------------------

def parse_customers(csv_bytes: bytes):
    df = pd.read_csv(BytesIO(csv_bytes))

    # Normalize column names
    df.columns = (
        df.columns.astype(str)
        .str.strip()
        .str.lower()
    )

    REQUIRED = {"id_external", "name"}
    missing = REQUIRED - set(df.columns)
    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    customers = []
    for _, row in df.iterrows():
        customers.append({
            "id_external": str(row["id_external"]),
            "name": row["name"],
            "customer_segment": row.get("customer_segment"),
            "industry": row.get("industry"),
            "region": row.get("region"),
            "city": row.get("city"),
            "payment_terms_days": safe_int(row.get("payment_terms_days")),
            "credit_limit": safe_float(row.get("credit_limit")),
            "salesperson_name": row.get("salesperson_name"),
            "is_active": safe_bool(row.get("is_active"), default=True),
            "email": row.get("email"),
        })

    return customers


# -------------------------
# Invoices (aggregated)
# -------------------------

def parse_invoices(csv_bytes: bytes):
    df = pd.read_csv(BytesIO(csv_bytes))

    # Normalize columns
    df.columns = (
        df.columns.astype(str)
        .str.strip()
        .str.lower()
    )

    REQUIRED = {
        "id_external",
        "invoice_date",
        "customer_id",
        "subtotal_amount",
        "tax_amount",
        "total_amount",
    }

    missing = REQUIRED - set(df.columns)
    if missing:
        raise ValueError(f"Missing required invoice columns: {missing}")

    # Parse dates
    df["invoice_date"] = pd.to_datetime(df["invoice_date"], errors="coerce")

    invoices = []

    for invoice_id, group in df.groupby("id_external"):
        row = group.iloc[0]
        invoice_date = safe_datetime(row["invoice_date"])

        total_amount = safe_float(group["total_amount"].sum())

        invoices.append({
            "id_external": str(invoice_id),
            "customer_external_id": str(row["customer_id"]),
            "invoice_date": invoice_date,
            "due_date": invoice_date,
            "status": "Open",
            "subtotal_amount": safe_float(group["subtotal_amount"].sum()),
            "tax_amount": safe_float(group["tax_amount"].sum()),
            "total_amount": total_amount,
            "balance_due": total_amount,
            "vat_rate": safe_float(row.get("vat_rate")),
            "currency": "AED",
            "sales_channel": row.get("sales_channel"),
            "region": row.get("region"),
            "salesperson_name": row.get("salesperson_name"),
            "payment_terms_days": 0,
            "payment_terms": None,
        })

    return invoices


# -------------------------
# Accounts Receivable
# -------------------------

def parse_ar(csv_bytes: bytes):
    df = pd.read_csv(BytesIO(csv_bytes))

    # Normalize column names
    df.columns = (
        df.columns.astype(str)
        .str.strip()
        .str.lower()
    )

    REQUIRED = {
        "invoice_id",
        "customer_id",
        "billing_date",
        "due_date",
        "snapshot_date",
        "amount",
        "outstanding_amount",
        "currency",
        "status",
    }

    missing = REQUIRED - set(df.columns)
    if missing:
        raise ValueError(f"Missing required AR columns: {missing}")

    # Parse dates
    for col in ("billing_date", "due_date", "snapshot_date"):
        df[col] = pd.to_datetime(df[col], errors="coerce")

    ar_rows = []

    for _, row in df.iterrows():
        invoice_ext = safe_external_id(row["invoice_id"])
        customer_ext = safe_external_id(row["customer_id"])

        if not invoice_ext or not customer_ext:
            # Skip invalid AR row
            continue
        ar_rows.append({
            "invoice_external_id": invoice_ext,
            "customer_external_id": customer_ext,
            "billing_date": safe_datetime(row["billing_date"]),
            "due_date": safe_datetime(row["due_date"]),
            "snapshot_date": safe_datetime(row["snapshot_date"]),
            "amount": safe_float(row.get("amount")),
            "paid_amount": safe_float(row.get("paid_amount")),
            "outstanding_amount": safe_float(row.get("outstanding_amount")),
            "currency": row.get("currency"),
            "vat_rate": safe_float(row.get("vat_rate")),
            "tax_amount": safe_float(row.get("tax_amount")),
            "payment_terms_days": safe_int(row.get("payment_terms_days")),
            "days_past_due": safe_int(row.get("days_past_due")),
            "aging_bucket": row.get("aging_bucket"),
            "sales_channel": row.get("sales_channel"),
            "status": row.get("status"),
            "region": row.get("region"),
            "salesperson_name": row.get("salesperson_name"),
        })

    return ar_rows

# -------------------------
# Suppliers
# -------------------------

def parse_suppliers(csv_bytes: bytes):
    try:
        # logger.info("Starting supplier CSV parsing, size=%d bytes", len(csv_bytes))
        df = pd.read_csv(BytesIO(csv_bytes))
    except UnicodeDecodeError as e:
        logger.error("Unicode decode error while reading suppliers CSV: %s", e)
        # logger.info("Problematic byte sequence around position %d: %s",
        #              e.start, csv_bytes[e.start:e.start+20])
        raise

    # logger.info("CSV loaded successfully with %d rows and %d columns",
    #              df.shape[0], df.shape[1])
    # logger.info("Original columns: %s", list(df.columns))

    df.columns = (
        df.columns.astype(str)
        .str.strip()
        .str.lower()
    )
    # logger.info("Normalized columns: %s", list(df.columns))

    REQUIRED = {"id_external", "name"}
    missing = REQUIRED - set(df.columns)
    if missing:
        logger.error("Missing required supplier columns: %s", missing)
        raise ValueError(f"Missing required supplier columns: {missing}")

    for col in ("compliance_valid_until", "acquisition_date"):
        if col in df.columns:
            # logger.info("Parsing datetime column: %s", col)
            df[col] = pd.to_datetime(df[col], errors="coerce")

    suppliers = []
    for idx, row in df.iterrows():
        try:
            ext_id = safe_external_id(row["id_external"])
            if not ext_id:
                logger.warning("Skipping row %d due to missing id_external", idx)
                continue

            supplier = {
                "id_external":             ext_id,
                "name":                    row["name"],
                "region":                  row.get("region"),
                "country":                 row.get("country"),
                "address_line_1":          row.get("address_line_1"),
                "business_type":           row.get("business_type"),
                "supplier_type":           row.get("supplier_type"),
                "industry_code":           row.get("industry_code"),
                "minority_owned_status":   row.get("minority_owned_status"),
                "is_intercompany":         safe_bool(row.get("is_intercompany"), default=False),
                "preferred_currency":      row.get("preferred_currency") or "AED",
                "payment_terms":           row.get("payment_terms"),
                "payment_method":          row.get("payment_method"),
                "remittance_email":        row.get("remittance_email"),
                "default_ship_method":     row.get("default_ship_method"),
                "tax_id":                  row.get("tax_id"),
                "vat_registration_number": row.get("vat_registration_number"),
                "duns_number":             str(row["duns_number"]) if not pd.isna(row.get("duns_number", float("nan"))) else None,
                "certification":           row.get("certification"),
                "compliance_valid_until":  safe_datetime(row["compliance_valid_until"]) if "compliance_valid_until" in df.columns else None,
                "risk_category":           row.get("risk_category"),
                "supplier_status":         row.get("supplier_status") or "Active",
                "is_active":               safe_bool(row.get("is_active"), default=True),
                "acquisition_date":        safe_datetime(row["acquisition_date"]) if "acquisition_date" in df.columns else None,
            }
            suppliers.append(supplier)
        except Exception as e:
            logger.error("Error processing supplier row %d: %s", idx, e)
            continue

    # logger.info("Parsed %d valid suppliers", len(suppliers))
    return suppliers



# -------------------------
# Inventory Items
# -------------------------

def parse_inventory(csv_bytes: bytes):
    df = pd.read_csv(BytesIO(csv_bytes), )

    df.columns = (
        df.columns.astype(str)
        .str.strip()
        .str.lower()
    )

    # InventoryItem.item_id is unique + not null. The CSV has no id_external
    # populated — sku (e.g. CON-0001) is used as the item_id instead.
    REQUIRED = {"sku", "name"}
    missing = REQUIRED - set(df.columns)
    if missing:
        raise ValueError(f"Missing required inventory columns: {missing}")

    for col in ("expiry_date", "last_purchase_date"):
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce")

    # Quantity and cost columns may contain spaces or commas
    for col in ("quantity_on_hand", "quantity_reserved", "quantity_on_order"):
        if col in df.columns:
            df[col] = pd.to_numeric(
                df[col].astype(str).str.replace(",", "").str.strip(),
                errors="coerce"
            )

    for col in ("cost", "price", "total_amount", "average_cost"):
        if col in df.columns:
            df[col] = pd.to_numeric(
                df[col].astype(str).str.replace(",", "").str.strip(),
                errors="coerce"
            )

    inventory = []
    for _, row in df.iterrows():
        sku = safe_external_id(row["sku"])
        if not sku:
            continue

        inventory.append({
            "item_id":                  sku,           # required unique field
            "id_external":              safe_external_id(row.get("id_external")) or sku,
            "sku":                      sku,
            "name":                     row["name"],
            "description":              row.get("description"),
            "category":                 row.get("category"),
            "material_type":            row.get("material_type"),
            "abc_classification":       row.get("abc_classification"),
            "is_active":                safe_bool(row.get("is_active"), default=True),
            "location":                 row.get("location"),
            "serial_number":            row.get("serial_number"),
            "lot_number":               row.get("lot_number"),
            "expiry_date":              safe_datetime(row["expiry_date"]) if "expiry_date" in df.columns else None,
            "quantity_on_hand":         safe_int(row.get("quantity_on_hand")),
            "quantity_reserved":        safe_int(row.get("quantity_reserved")),
            "quantity_on_order":        safe_int(row.get("quantity_on_order")),
            "unit_of_measure":          row.get("unit_of_measure"),
            "secondary_unit_of_measure":row.get("secondary_unit_of_measure"),
            "cost":                     safe_float(row.get("cost")),
            "price":                    safe_float(row.get("price")),
            "total_amount":             safe_float(row.get("total_amount")),
            "average_cost":             safe_float(row.get("average_cost")),
            "cost_currency":            row.get("cost_currency"),
            "valuation_class":          row.get("valuation_class"),
            "valuation_method":         row.get("valuation_method"),
            "is_valuation_relevant":    safe_bool(row.get("is_valuation_relevant"), default=True),
            "gl_inventory_account":     row.get("gl_inventory_account"),
            "gl_cog_account":           row.get("gl_cog_account"),
            "profit_center":            row.get("profit_center"),
            "reorder_level":            safe_int(row.get("reorder_level")),
            "safety_stock":             safe_int(row.get("safety_stock")),
            "min_quantity":             safe_int(row.get("min_quantity")),
            "max_quantity":             safe_int(row.get("max_quantity")),
            "lead_time":                safe_int(row.get("lead_time")),
            "shelf_life_days":          safe_int(row.get("shelf_life_days")),
            "last_purchase_date":       safe_datetime(row["last_purchase_date"]) if "last_purchase_date" in df.columns else None,
            "cycle_count_class":        row.get("cycle_count_class"),
            "weight":                   safe_float(row.get("weight")),
            "volume":                   safe_float(row.get("volume")),
            "hazardous_flag":           safe_bool(row.get("hazardous_flag"), default=False),
            "opening_inventory":           safe_float(row.get("openinginventory")),
            "units_purchased_q1":          safe_float(row.get("unitspurchased_q1")),
            "units_sold_q1":               safe_float(row.get("unitssold_q1")),
            "inventory_age_days":          safe_int(row.get("inventoryagedays")),
            "aging_bucket":                row.get("agingbucket"),
            "estimated_receipt_date":      safe_datetime(row["estimatedreceiptdate"]) if "estimatedreceiptdate" in df.columns else None,
            "opening_inventory_value_aed": safe_float(row.get("openinginventoryvalueaed")),
            "purchases_value_aed":         safe_float(row.get("purchasesvalueaed")),
             })

    return inventory


# -------------------------
# Accounts Payable
# -------------------------
def parse_payables(csv_bytes: bytes):

    try:
        # logger.info("Starting CSV parsing, size=%d bytes", len(csv_bytes))
        # Try reading with utf-8 first
        df = pd.read_csv(BytesIO(csv_bytes))
    except UnicodeDecodeError as e:
        logger.error("Unicode decode error: %s", e)
        # Log a snippet of the problematic bytes for inspection
        # logger.info("Problematic byte sequence around position %d: %s",
        #             e.start, csv_bytes[e.start:e.start+20])
        raise

    # logger.info("CSV loaded successfully with %d rows and %d columns",
    #             df.shape[0], df.shape[1])
    # logger.info("Original columns: %s", list(df.columns))

    df.columns = (
        df.columns.astype(str)
        .str.strip()
        .str.lower()
    )
    # logger.info("Normalized columns: %s", list(df.columns))

    REQUIRED = {"id_external", "supplier_id", "transaction_date", "due_date"}
    missing = REQUIRED - set(df.columns)
    if missing:
        logger.error("Missing required payables columns: %s", missing)
        raise ValueError(f"Missing required payables columns: {missing}")

    for col in ("transaction_date", "due_date", "last_payment_date"):
        if col in df.columns:
            # logger.info("Parsing datetime column: %s", col)
            df[col] = pd.to_datetime(df[col], errors="coerce")

    for col in ("amount", "open_amount", "paid_amount", "tax_amount",
                # "discount_amount", "write_off_amount", "adjustment_amount"
        ):
        if col in df.columns:
            # logger.debug("Parsing numeric column: %s", col)
            df[col] = pd.to_numeric(
                df[col].astype(str).str.replace(",", "").str.strip(),
                errors="coerce"
            )

    payables = []
    for idx, row in df.iterrows():
        try:
            ext_id = safe_external_id(row["id_external"])
            supplier_ext = safe_external_id(row["supplier_id"])

            if not ext_id or not supplier_ext:
                logger.warning("Skipping row %d due to missing IDs", idx)
                continue

            payable = {
                "id_external": ext_id,
                "supplier_external_id": supplier_ext,
                "transaction_date": safe_datetime(row["transaction_date"]),
                "due_date": safe_datetime(row["due_date"]),
                # "last_payment_date": safe_datetime(row["last_payment_date"]) if "last_payment_date" in df.columns else None,
                "amount": safe_float(row.get("amount")),
                "currency": row.get("currency") or "AED",
                "open_amount": safe_float(row.get("open_amount")),
                "paid_amount": safe_float(row.get("paid_amount")),
                "tax_amount": safe_float(row.get("tax_amount")),
                # "discount_amount": safe_float(row.get("discount_amount")),
                # "write_off_amount": safe_float(row.get("write_off_amount")),
                "adjustment_amount": safe_float(row.get("adjustment_amount")),
                # "status": row.get("status"),
                # "payment_terms": row.get("payment_terms"),
                "reference_number": row.get("reference_number"),
                # "gl_account": row.get("gl_account"),
                # "company_code": row.get("company_code"),
                # "profit_center": row.get("profit_center"),
                # "cost_center": row.get("cost_center"),
                "aging_bucket": row.get("aging_bucket"),
                # "payment_block": row.get("payment_block"),
                "description": row.get("description"),
            }
            payables.append(payable)
        except Exception as e:
            logger.error("Error processing row %d: %s", idx, e)
            continue

    # logger.info("Parsed %d valid payables", len(payables))
    return payables



# -------------------------
# Purchase Register
# -------------------------

def parse_purchase_register(csv_bytes: bytes):
    df = pd.read_csv(BytesIO(csv_bytes))

    df.columns = (
        df.columns.astype(str)
        .str.strip()
        .str.lower()
    )

    # PurchaseRegister.po_number is unique + not null.
    # After lowercase normalization, CSV column 'PO_Number' becomes 'po_number'.
    # purchasing_organization contains supplier names, not org codes — mapped as-is.
    # Extra columns (invoice_number, invoice_date, quantity_purchased, vat_aed,
    # unitcost_fc, unitcost_aed, linetotal_aed, notes) have no model fields — dropped.
    REQUIRED = {"po_number", "supplier_id", "total_amount", "currency"}
    missing = REQUIRED - set(df.columns)
    if missing:
        raise ValueError(f"Missing required purchase register columns: {missing}")

    for col in ("creation_date", "delivery_date", "invoice_date", "due_date"):
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce")

    for col in ("total_amount",):
        if col in df.columns:
            df[col] = pd.to_numeric(
                df[col].astype(str).str.replace(",", "").str.strip(),
                errors="coerce"
            )

    purchase_registers = []
    for _, row in df.iterrows():
        po_num = safe_external_id(row["po_number"])
        supplier_ext = safe_external_id(row["supplier_id"])

        if not po_num or not supplier_ext:
            continue

        purchase_registers.append({
            # Core identifiers
            "id_external": safe_external_id(row.get("id_external")) or po_num,
        
            # Supplier linkage (keep as external id for seed-layer FK resolution)
            # Model has supplier_id (string) + supplier_pk_id (FK int). We populate the external identifier here.
            "supplier_external_id": supplier_ext,
        
            # Procurement / header fields
            # "document_type": row.get("document_type"),
            "purchasing_organization": row.get("purchasing_organization"),
            "purchasing_group": row.get("purchasing_group"),
            # "company_code": row.get("company_code"),
        
            "creation_date": safe_datetime(row.get("creation_date")) if "creation_date" in df.columns else None,
            "delivery_date": safe_datetime(row.get("delivery_date")) if "delivery_date" in df.columns else None,
        
            "total_amount": safe_float(row.get("total_amount")),
            "currency": row.get("currency") or "AED",
            # "status": row.get("status"),
            # "payment_terms": row.get("payment_terms"),
            # "incoterms": row.get("incoterms"),
            "reference_number": row.get("reference_number"),
            # "approval_status": row.get("approval_status"),
            # "goods_receipt_status": row.get("goods_receipt_status"),
            # "invoice_status": row.get("invoice_status"),
            "description": row.get("description"),
            # "profit_center": row.get("profit_center"),
            # "cost_center": row.get("cost_center"),
        
            # Extended columns (as per your updated file/table)
            # Prefer the explicit column if present, else fall back to derived variables.
            "po_number": row.get("po_number") or po_num,
        
            "invoice_number": row.get("invoice_number"),
            "invoice_date": safe_datetime(row.get("invoice_date")) if "invoice_date" in df.columns else None,
            "due_date": safe_datetime(row.get("due_date")) if "due_date" in df.columns else None,
        
            "quantity_purchased": safe_float(row.get("quantity_purchased")),
            "fx_rate": safe_float(row.get("fx_rate")),
            "unitcost_fc": safe_float(row.get("unitcost_fc")),
            "unitcost_aed": safe_float(row.get("unitcost_aed")),
            "linetotal_aed": safe_float(row.get("linetotal_aed")),
        
            "vat_rate": safe_float(row.get("vat_rate")),
            "vat_aed": safe_float(row.get("vat_aed")),
        
            "notes": row.get("notes"),
        })

    return purchase_registers


# -------------------------
# COGS
# -------------------------
# NOTE: Requires a new COGSEntry model in models.py before this can be seeded.
# See ADD_TO_models.py for the model definition to add first.

# def parse_cogs(csv_bytes: bytes):
#     df = pd.read_csv(BytesIO(csv_bytes))

#     df.columns = (
#         df.columns.astype(str)
#         .str.strip()
#         .str.lower()
#     )

#     REQUIRED = {"cogs_reference_number", "inventory_item_id",
#                 "unit_cost", "quantity_sold", "total_cogs_amount"}
#     missing = REQUIRED - set(df.columns)
#     if missing:
#         raise ValueError(f"Missing required COGS columns: {missing}")

#     for col in ("recognition_date", "inventory_out_date", "snapshot_date"):
#         if col in df.columns:
#             df[col] = pd.to_datetime(df[col], errors="coerce")

#     # Gross margin is stored as "23%" — strip the % and divide by 100
#     if "grossmarginpct" in df.columns:
#         df["grossmarginpct"] = pd.to_numeric(
#             df["grossmarginpct"].astype(str).str.replace("%", "").str.strip(),
#             errors="coerce"
#         ) / 100

#     cogs_rows = []
#     for _, row in df.iterrows():
#         ref_num = safe_external_id(row["cogs_reference_number"])
#         inv_item_ext = safe_external_id(row["inventory_item_id"])

#         if not ref_num or not inv_item_ext:
#             continue

#         cogs_rows.append({
#             "cogs_reference_number":   ref_num,
#             "inventory_item_external": inv_item_ext,   # resolved to FK in seed layer
#             "invoice_external_id":     safe_external_id(row.get("invoice_id")),
#             "invoice_line_external_id":safe_external_id(row.get("invoice_line_id")),
#             "warehouse_location":      row.get("warehouse_location"),
#             "recognition_date":        safe_datetime(row["recognition_date"]) if "recognition_date" in df.columns else None,
#             "inventory_out_date":      safe_datetime(row["inventory_out_date"]) if "inventory_out_date" in df.columns else None,
#             "fiscal_year":             safe_int(row.get("fiscal_year")),
#             "accounting_period":       row.get("accounting_period"),
#             "unit_cost":               safe_float(row.get("unit_cost")),
#             "quantity_sold":           safe_float(row.get("quantity_sold")),
#             "total_cogs_amount":       safe_float(row.get("total_cogs_amount")),
#             "base_product_cost":       safe_float(row.get("base_product_cost")),
#             "inbound_freight_cost":    safe_float(row.get("inbound_freight_cost")),
#             "duties_and_taxes_cost":   safe_float(row.get("duties_and_taxes_cost")),
#             "direct_labor_cost":       safe_float(row.get("direct_labor_cost")),
#             "overhead_cost":           safe_float(row.get("overhead_cost")),
#             "valuation_method":        row.get("valuation_method"),
#             "currency":                row.get("currency") or "AED",
#             "exchange_rate":           safe_float(row.get("exchange_rate")),
#             "local_currency_cogs":     safe_float(row.get("local_currency_cogs")),
#             "company_code":            row.get("company_code"),
#             "business_unit":           row.get("business_unit"),
#             "profit_center":           row.get("profit_center"),
#             "cost_center":             row.get("cost_center"),
#             "is_reversal":             safe_bool(row.get("is_reversal"), default=False),
#             "original_cogs_id":        safe_external_id(row.get("original_cogs_id")),
#             "gl_journal_id":           row.get("gl_journal_id"),
#             "snapshot_date":           safe_datetime(row["snapshot_date"]) if "snapshot_date" in df.columns else None,
#             "gross_profit_aed":        safe_float(row.get("grossprofit_aed") or row.get("grossprofit")),
#             "gross_margin_pct":        safe_float(row.get("grossmarginpct")),
#             "product_category":        row.get("productcategory"),
#             "revenue_aed":             safe_float(row.get("revenueaed") or row.get("revenue")),
#         })

#     return cogs_rows
