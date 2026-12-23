# services/financial_seed.py
from sqlalchemy.orm import Session
from ..models import (
    Customer, Invoice, AccountsReceivable,
)
from ..models_extended import (
    Supplier,  AccountsPayable,
    PurchaseRegister, 
    # InventoryItem, CostOfGoodsSold
)
from database.session import reset_database
# from utils.logger import logger

def seed_financial_data(
    db: Session,
    customers: list,
    invoices: list,
    ar_rows: list,
    sup_rows: list,
    pay_rows: list,
    pur_rows: list,
):
    reset_database()

    # =====================================================
    # 1️⃣ Customers
    # =====================================================
    customer_map = {}

    for data in customers:
        customer = Customer(**data)
        db.add(customer)
        db.flush()  # ensures PK available
        customer_map[data["id_external"]] = customer

    # =====================================================
    # 2️⃣ Invoices (Sales system)
    # =====================================================
    invoice_map = {}

    for data in invoices:
        customer = customer_map.get(data["customer_external_id"])
        if not customer:
            continue

        invoice = Invoice(
            **{k: v for k, v in data.items() if k != "customer_external_id"},
            customer_id=customer.id,
            complete_flag=True,
            source_system_id="SALES",
        )
        db.add(invoice)
        db.flush()
        invoice_map[data["id_external"]] = invoice

    # =====================================================
    # 3️⃣ Accounts Receivable (with placeholder invoices)
    # =====================================================
    for data in ar_rows:
        inv_ext_id = data["invoice_external_id"]
        cust_ext_id = data["customer_external_id"]

        customer = customer_map.get(cust_ext_id)
        if not customer:
            continue

        # 🔹 Create placeholder invoice if missing
        if inv_ext_id not in invoice_map:
            placeholder = Invoice(
                id_external=inv_ext_id,
                customer_id=customer.id,
                invoice_date=data["billing_date"],
                due_date=data["due_date"],
                status=data.get("status") or "Open",
                total_amount=data["amount"],
                balance_due=data["outstanding_amount"],
                currency=data["currency"],
                sales_channel=data.get("sales_channel"),
                region=data.get("region"),
                salesperson_name=data.get("salesperson_name"),
                complete_flag=False,          # placeholder
                source_system_id="AR",
            )
            db.add(placeholder)
            db.flush()
            invoice_map[inv_ext_id] = placeholder

        ar = AccountsReceivable(
            **{k: v for k, v in data.items()
               if k not in ("customer_external_id", "invoice_external_id")},
            customer_id=customer.id,
            invoice_id=invoice_map[inv_ext_id].id,
        )
        db.add(ar)

    # =====================================================
    # 4️⃣ Suppliers
    # =====================================================
    supplier_map = {}

    for data in sup_rows:
        supplier = Supplier(**data)
        db.add(supplier)
        db.flush()
        supplier_map[data["id_external"]] = supplier

    # =====================================================
    # 5️⃣ Accounts Payable
    # =====================================================
    for data in pay_rows:
        supplier = supplier_map.get(data["supplier_external_id"])
        if not supplier:
            continue

        ap = AccountsPayable(
            **{k: v for k, v in data.items()
               if k != "supplier_external_id"},
            supplier_id=supplier.id,
        )
        db.add(ap)

    # =====================================================
    # 6️⃣ Purchase Register
    # =====================================================
    for data in pur_rows:
        supplier = supplier_map.get(data["supplier_external_id"])
        if not supplier:
            continue

        pr = PurchaseRegister(
            **{k: v for k, v in data.items()
               if k != "supplier_external_id"},
            supplier_id=supplier.id,
        )
        db.add(pr)

    # =====================================================
    # 7️⃣ Commit once (atomic)
    # =====================================================
    db.commit()



# -------------------------
# 6️⃣  Seed Inventory Items
# -------------------------

# def seed_inventory_data(db: Session, inventory: list, supplier_map: dict):
#     """
#     supplier_map = dict returned by seed_supplier_data().
#     If seeding independently, build it first:
#         supplier_map = {s.id_external: s for s in db.query(Supplier).all()}
#     """
#     inventory_map = {}

#     for data in inventory:
#         supplier_id = None
#         if data.get("supplier_external_id"):
#             sup = supplier_map.get(data["supplier_external_id"])
#             if sup:
#                 supplier_id = sup.id

#         row_data = {k: v for k, v in data.items()
#                     if k != "supplier_external_id"}

#         item = InventoryItem(**row_data, supplier_id=supplier_id)
#         db.add(item)
#         db.flush()
#         inventory_map[item.item_id] = item

#     return inventory_map


# -------------------------
# 9️⃣  Seed COGS Entries
# -------------------------

# def seed_cogs_data(
#     db: Session,
#     cogs_rows: list,
#     inventory_map: dict,
#     invoice_map: dict = None,
# ):
#     """
#     inventory_map = dict returned by seed_inventory_data().
#     invoice_map   = dict built inside seed_financial_data() (optional).
#     If seeding independently, build them first:
#         inventory_map = {i.item_id: i for i in db.query(InventoryItem).all()}
#         invoice_map   = {i.id_external: i for i in db.query(Invoice).all()}
#     """
#     invoice_map = invoice_map or {}

#     for data in cogs_rows:
#         item = inventory_map.get(data["inventory_item_external"])

#         if not item:
#             continue  # skip — cannot insert without a valid inventory FK

#         invoice_id = None
#         if data.get("invoice_external_id"):
#             inv = invoice_map.get(data["invoice_external_id"])
#             if inv:
#                 invoice_id = inv.id

#         cogs = CostOfGoodsSold(
#             **{k: v for k, v in data.items()
#                if k not in ("inventory_item_external",
#                             "invoice_external_id",
#                             "invoice_line_external_id")},
#             inventory_item_id=item.id,
#             invoice_id=invoice_id,
#         )
#         db.add(cogs)