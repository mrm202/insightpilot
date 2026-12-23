from sqlalchemy import Column, String, Text, JSON, DateTime, Float, Boolean, ForeignKey, Integer
from sqlalchemy.orm import relationship
from database.base import Base
from datetime import datetime

class ForecastModel(Base):
    __tablename__ = "forecast_models"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    model_type = Column(String(100), nullable=False)
    parameters = Column(JSON)
    training_data_range = Column(JSON)
    performance_metrics = Column(JSON)
    is_active = Column(Boolean, default=True)
    version = Column(String(50))
    drift_detected = Column(Boolean, default=False)
    last_training_date = Column(DateTime(timezone=True))
    # REMOVED: model_serialized - causing the error
    feature_importance = Column(JSON)
    created_by = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)
    
    predictions = relationship("Prediction", back_populates="model")
    performances = relationship("ModelPerformance", back_populates="model")

class Prediction(Base):
    __tablename__ = "predictions"
    
    id = Column(Integer, primary_key=True, index=True)
    model_id = Column(Integer, ForeignKey("forecast_models.id"))
    prediction_type = Column(String(100), nullable=False)
    forecast_date = Column(DateTime(timezone=True), default=datetime.utcnow)
    prediction_data = Column(JSON)
    confidence_interval = Column(JSON)
    accuracy_score = Column(Float)
    scenario_variables = Column(JSON)
    explainability_data = Column(JSON)
    created_by = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)
    
    model = relationship("ForecastModel", back_populates="predictions")
    risk_assessments = relationship("RiskAssessment", back_populates="prediction")

class RiskAssessment(Base):
    __tablename__ = "risk_assessments"
    
    id = Column(Integer, primary_key=True, index=True)
    prediction_id = Column(Integer, ForeignKey("predictions.id"))
    assessment_type = Column(String(100), nullable=False)
    risk_score = Column(Float)
    risk_category = Column(String(50))
    simulation_results = Column(JSON)
    sensitivity_analysis = Column(JSON)
    recommendations = Column(JSON)
    created_by = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)
    
    prediction = relationship("Prediction", back_populates="risk_assessments")

class ModelPerformance(Base):
    __tablename__ = "model_performances"
    
    id = Column(Integer, primary_key=True, index=True)
    model_id = Column(Integer, ForeignKey("forecast_models.id"))
    mae = Column(Float)
    mse = Column(Float)
    rmse = Column(Float)
    r_squared = Column(Float)
    drift_detected = Column(Boolean, default=False)
    training_date = Column(DateTime(timezone=True), default=datetime.utcnow)
    created_by = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    
    model = relationship("ForecastModel", back_populates="performances")

class ScenarioAnalysis(Base):
    __tablename__ = "scenario_analyses"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    base_case = Column(JSON)
    scenarios = Column(JSON)
    comparison_metrics = Column(JSON)
    results = Column(JSON)
    recommendations = Column(JSON)
    created_by = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)