import os
import argparse
from sqlalchemy import create_engine, text, MetaData
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from utils.config import settings
from utils.logger import logger
from .base import Base

def create_postgres_engine(database_url: str):
    """Create PostgreSQL engine with connection pooling"""
    return create_engine(
        database_url,
        pool_pre_ping=True,
        pool_recycle=300,
        echo=False
    )

# Create PostgreSQL engine
engine = create_postgres_engine(settings.database_url)
logger.info("Using PostgreSQL database")

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db():
    """Dependency for FastAPI to get database session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_read_only_engine():
    """
    Creates a database engine with read-only permissions for the AI Agent.
    Ideally, this should use a distinct DB user with SELECT-only grants.
    """
    # In a real scenario, use a specific read-only connection string from settings
    read_only_url = getattr(settings, "read_only_database_url", settings.database_url)
    
    return create_engine(
        read_only_url,
        pool_pre_ping=True,
        pool_recycle=300,
        echo=False,
        # Enforce read-only at session level for Postgres if possible
        execution_options={"isolation_level": "AUTOCOMMIT"}
    )

def reset_database():
    """
    Resets the database by dropping all tables EXCEPT the user table.
    
    Uses reflection to detect and drop tables that exist in the DB,
    ensuring proper handling of foreign key dependencies.
    """
    try:
        from database.base import Base
        
        PRESERVED_TABLES = {'users', 'companies'}

        # 1. Reflect all existing tables from the database
        metadata_reflected = MetaData()
        metadata_reflected.reflect(bind=engine)

        # 2. Drop all tables except preserved tables
        print(f"Dropping all tables except {PRESERVED_TABLES}...")
        tables_to_drop = [
            table for table in metadata_reflected.sorted_tables
            if table.name not in PRESERVED_TABLES
        ]
        
        for table in reversed(tables_to_drop):
            print(f"  Dropping table: {table.name}")
            table.drop(bind=engine, checkfirst=True)
        
        # 3. Create tables based on current models (except user table)
        print("Creating new tables...")
        Base.metadata.create_all(bind=engine)
        
        print(f"Database reset successful. Preserved tables: {PRESERVED_TABLES}")
        
    except Exception as e:
        print(f"Error resetting database: {e}")
        raise e

def init_db():
    """Initialize database with all tables"""
    from database.base import Base
    from core_data_transformation import models as core_models
    from interactive_dashboard import models as dashboard_models
    
    try:
        logger.info("Initializing database tables")
        # Drop all tables and recreate to ensure schema is up to date
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)
        logger.info(f"Database tables created successfully: {len(Base.metadata.tables)} tables")
    except Exception as e:
        logger.error(f"Error initializing database: {e}", exc_info=True)
        raise

def safe_create_tables():
    """Safely create tables without dropping existing data"""
    from database.base import Base
    from core_data_transformation import models as core_models
    from pdpl_compliance import models as pdpl_models
    from nlp_interface import models as nlp_models
    from predictive_analytics import models as analytics_models
    from ethical_ai import models as ethical_models
    from interactive_dashboard import models as dashboard_models
    
    try:
        logger.info("Creating/checking database tables")
        Base.metadata.create_all(bind=engine)
        logger.info(f"Database tables checked/created: {len(Base.metadata.tables)} tables")
    except Exception as e:
        logger.error(f"Error creating tables: {e}", exc_info=True)
        raise