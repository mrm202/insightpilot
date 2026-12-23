import enum
from sqlalchemy import Column, Float, Integer, String, Text, DateTime, Boolean, JSON, ForeignKey, Enum
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from datetime import datetime
from database.base import Base

class DashboardTaskStatus(str, enum.Enum):
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    SUCCESS = "SUCCESS"
    FAILURE = "FAILURE"

class DashboardCreationTask(Base):
    __tablename__ = "dashboard_creation_tasks"
    
    id = Column(String, primary_key=True)  # Celery task ID
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    dashboard_id = Column(Integer, ForeignKey("dashboards.id"), nullable=True)
    
    # status = Column(Enum(DashboardTaskStatus, name="dashboard_task_status", native_enum=False), default=DashboardTaskStatus.PENDING, nullable=False)
    status = Column(
        Enum(
            DashboardTaskStatus,
            name="dashboard_task_status",
            create_type=False
        ),
        default=DashboardTaskStatus.PENDING,
        nullable=False,
        index=True
    )
    progress = Column(Integer, default=0)  # 0-100
    current_step = Column(String, nullable=True)  # Current step description
    total_steps = Column(Integer, default=4)
    
    # Input parameters
    table_names = Column(JSON, nullable=False)
    query = Column(Text, nullable=True)
    dashboard_name = Column(String, nullable=True)
    sample_size = Column(Integer, default=50000)
    
    # Results
    result = Column(JSON, nullable=True)
    error_message = Column(Text, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    
    # Relationships
    user = relationship("User", backref="dashboard_tasks")
    dashboard = relationship("Dashboard", back_populates="creation_task", uselist=False)

class Dashboard(Base):
    """Dashboard model for storing dashboard configurations and analysis results"""
    __tablename__ = "dashboards"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    layout_config = Column(JSON, nullable=False, default=dict)
    data_filters = Column(JSON, nullable=True, default=dict)
    analysis_results = Column(JSON, nullable=True, default=dict)
    is_public = Column(Boolean, default=False)
    created_by = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_refreshed_at = Column(DateTime, nullable=True)
    data_hash = Column(String(64), nullable=True)

    # Relationships
    dashboard_components = relationship("DashboardComponent", back_populates="dashboard", cascade="all, delete-orphan")
    snapshots = relationship("DashboardSnapshot", back_populates="dashboard", cascade="all, delete-orphan")
    creation_task = relationship("DashboardCreationTask", back_populates="dashboard", uselist=False)


class DashboardComponent(Base):
    """Dashboard component model for storing individual visualization components"""
    __tablename__ = "dashboard_components"

    id = Column(Integer, primary_key=True, index=True)
    dashboard_id = Column(Integer, ForeignKey("dashboards.id", ondelete="CASCADE"), nullable=False)
    component_type = Column(String(50), nullable=False)  # kpi, chart, table, etc.
    title = Column(String(255), nullable=False)
    data_source = Column(JSON, nullable=True, default=dict)
    visualization_config = Column(JSON, nullable=True, default=dict)
    position = Column(JSON, nullable=True, default=dict)  # {x, y, w, h} for grid layout
    created_by = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationship with dashboard
    dashboard = relationship("Dashboard", back_populates="dashboard_components")


class DashboardSnapshot(Base):
    """Model for storing dashboard snapshots/versions"""
    __tablename__ = "dashboard_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    dashboard_id = Column(Integer, ForeignKey("dashboards.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    snapshot_data = Column(JSON, nullable=False)
    version = Column(Integer, default=1)
    created_by = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationship with dashboard
    dashboard = relationship("Dashboard", back_populates="snapshots")


class UserPreference(Base):
    __tablename__ = "user_preferences"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String(255), nullable=False, index=True)
    preferences = Column(JSON, nullable=False)  # Theme, layout, default filters, etc.
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class KPI(Base):
    __tablename__ = "kpis"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    formula = Column(Text, nullable=False)  # Formula for calculation
    data_source = Column(JSON, nullable=False)
    target_value = Column(Float, nullable=True)
    unit = Column(String(50), nullable=True)  # %, $, AED, etc.
    category = Column(String(100), nullable=True)
    is_active = Column(Boolean, default=True)
    created_by = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    alert_rules = relationship("AlertRule", back_populates="kpi", cascade="all, delete-orphan")


class AlertRule(Base):
    __tablename__ = "alert_rules"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    kpi_id = Column(Integer, ForeignKey("kpis.id"))
    condition = Column(JSON, nullable=False)  # {field, operator, value}
    severity = Column(String(20), default="medium")  # low, medium, high, critical
    is_active = Column(Boolean, default=True)
    created_by = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    kpi = relationship("KPI", back_populates="alert_rules")


class DashboardRecommendation(Base):
    __tablename__ = "dashboard_recommendations"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    recommendation = Column(String(500), nullable=False)
    description = Column(Text, nullable=True)
    tables = Column(JSON, nullable=False, default=list)
    kpis = Column(JSON, nullable=True, default=list)
    complexity = Column(String(50), nullable=True)
    business_value = Column(String(100), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    user = relationship("User", backref="dashboard_recommendations")