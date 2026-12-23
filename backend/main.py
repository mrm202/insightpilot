# from datetime import datetime
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware
from contextlib import asynccontextmanager
import uvicorn
from utils.config import settings, get_settings

# Import database
from database.base import Base
from database.session import engine, get_db

# Admin modules
from utils.admin import (
    UserAdmin,
    CustomerAdmin, InvoiceAdmin, AccountsReceivableAdmin, DataIngestionLogAdmin,
    DashboardAdmin,
    SupplierAdmin, AccountsPayableAdmin, PurchaseRegisterAdmin,
)
from utils.sqladmin import init_sqladmin, register_views
from utils.admin_auth import admin_auth_middleware

# Register all ORM models with Base.metadata (imported in one place)
import database.registry  # noqa: F401

# Import routers from each module
from core_data_transformation.router import router as core_data_router
from pdpl_compliance.router import router as compliance_router
from security_audit.router import router as security_router
from nlp_interface.router import router as nlp_router
from predictive_analytics.router import router as analytics_router
from ethical_ai.router import router as ethical_ai_router
from interactive_dashboard.router import router as dashboard_router
from auth.router import router as auth_router
from utils.admin_ui import router as admin_ui_router
# from credit_control_agent.router import router as credit_control_router
from dotenv import load_dotenv
import logging

load_dotenv()

# Suppress noisy HTTP request logs from external libraries
for _lib in ("httpx", "openai", "azure", "urllib3", "httpcore"):
    logging.getLogger(_lib).setLevel(logging.WARNING)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Clear settings cache to ensure fresh config on startup
    get_settings.cache_clear()
    
    # Optionally reset database on startup (drops all tables except users)
    if settings.reset_database_on_startup:
        from database.session import reset_database
        print("[!] reset_database_on_startup=True - resetting database")
        reset_database()
        print("[OK] Database reset completed on startup")
    else:
        # Create tables only if they don't exist
        Base.metadata.create_all(bind=engine)
        print("[OK] Database tables checked/created")
    
    # Create default company and admin user
    from sqlalchemy.orm import Session
    from auth.service import get_password_hash
    from auth.models import User, Company

    db = Session(engine)
    try:
        # Create default company
        company = db.query(Company).filter(Company.name == "NeuralLedger").first()
        if not company:
            company = Company(
                name="NeuralLedger",
                slug="neuralledger",
                database_url=settings.database_url,
            )
            db.add(company)
            db.commit()
            db.refresh(company)
            print("Default company created: NeuralLedger")

        # Create/update default admin user
        admin_user = db.query(User).filter(User.email == "demo@neuralledger.co").first()
        if not admin_user:
            hashed_password = get_password_hash("admin")
            admin_user = User(
                email="demo@neuralledger.co",
                hashed_password=hashed_password,
                full_name="Demo User",
                is_active=True,
                is_superuser=True,
                role="admin",
                created_by="system",
                company_id=company.id,
            )
            db.add(admin_user)
            db.commit()
            print("Default admin user created: demo@neuralledger.co / admin")
        elif not admin_user.company_id:
            admin_user.company_id = company.id
            db.commit()
            print("Associated existing admin user with default company")
    except Exception as e:
        print(f"Error creating default company/user: {e}")
    finally:
        db.close()
    
    yield

app = FastAPI(
    title="InsightPilot Financial Intelligence Platform",
    description="AI-Powered Financial Intelligence Platform for Multinational Companies",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    ProxyHeadersMiddleware,
    trusted_hosts="*"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.middleware("http")(admin_auth_middleware)

# Include all routers
app.include_router(auth_router)
app.include_router(dashboard_router)
app.include_router(core_data_router)
# app.include_router(credit_control_router)
app.include_router(compliance_router)
app.include_router(security_router)
app.include_router(nlp_router)
app.include_router(analytics_router)
app.include_router(ethical_ai_router)
app.include_router(admin_ui_router)

# Admin
admin = init_sqladmin(app, engine)
register_views(admin, [
    UserAdmin,
    CustomerAdmin, InvoiceAdmin, AccountsReceivableAdmin, DataIngestionLogAdmin,
    DashboardAdmin,
    SupplierAdmin, AccountsPayableAdmin, PurchaseRegisterAdmin,
])

# Start up test to confirm LangSmith tracing is working with Azure OpenAI LLM
from utils.azure_openai_llm import AzureLLMFactory

llm = AzureLLMFactory.create_llm(streaming=False)
llm.invoke("Hello, confirm LangSmith tracing")

@app.get("/")
def read_root():
    return {
        "message": "Welcome to InsightPilot Financial Intelligence Platform",
        "version": "1.2",
        "status": "operational",
    }

@app.get("/health")
def health_check(db = Depends(get_db)):
    return {
        "status": "healthy",
    }

@app.post("/reset-database", status_code=200)
async def reset_database_endpoint():
    """
    Reset database - drops all tables except users table.
    Only available in development and staging environments.
    """
    # Check environment
    allowed_environments = ["development", "staging"]
    current_env = settings.environment.lower()

    if current_env not in allowed_environments:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Database reset is not allowed in '{current_env}' environment. Only available in development/staging."
        )

    try:
        from database.session import reset_database
        print("[!] DATABASE RESET INITIATED - ALL EXISTING DATA (EXCEPT USERS) WILL BE DELETED [!]")
        reset_database()
        print("[OK] Database reset completed")

        return {
            "message": "Database reset successful",
            "environment": current_env,
            "tables_preserved": ["users", "companies"]
        }
    except Exception as e:
        print(f"[ERROR] Error resetting database: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database reset failed: {str(e)}"
        )


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )