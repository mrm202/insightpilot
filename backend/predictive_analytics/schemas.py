from pydantic import BaseModel, ConfigDict, field_validator
from typing import Optional, Dict, Any, List, Union
from datetime import datetime, timedelta
import json

class JSONEncoder(json.JSONEncoder):
    """Custom JSON encoder that handles datetime objects"""
    def default(self, obj):
        if isinstance(obj, datetime):
            return obj.isoformat()
        elif isinstance(obj, timedelta):
            return str(obj)
        elif hasattr(obj, 'model_dump'):  # Handle Pydantic models
            return obj.model_dump()
        return super().default(obj)

class ForecastRequest(BaseModel):
    forecast_type: str  # cash_flow, revenue, expenses
    historical_data_range: Dict[str, Any]
    company_parameters: Dict[str, Any]
    scenario_variables: Optional[Dict[str, Any]] = None
    confidence_level: float = 0.95

    @field_validator('historical_data_range', mode='before')
    @classmethod
    def parse_dates(cls, v):
        if isinstance(v, dict):
            result = {}
            for key, value in v.items():
                if isinstance(value, str):
                    try:
                        # Try to parse as datetime
                        result[key] = datetime.fromisoformat(value.replace('Z', '+00:00'))
                    except (ValueError, AttributeError):
                        result[key] = value
                else:
                    result[key] = value
            return result
        return v

    model_config = ConfigDict(
        json_encoders={
            datetime: lambda v: v.isoformat()
        },
        arbitrary_types_allowed=True
    )

class ForecastResponse(BaseModel):
    forecast_id: int
    forecast_type: str
    predictions: List[Dict[str, Any]]
    confidence_intervals: Dict[str, Any]
    model_used: str
    accuracy_metrics: Dict[str, float]
    explainability: Optional[Dict[str, Any]] = None
    ai_recommendation: Optional[Dict[str, Any]] = None
    warning: Optional[str] = None
    error: Optional[str] = None
    generated_at: datetime

    model_config = ConfigDict(
        json_encoders={
            datetime: lambda v: v.isoformat()
        }
    )

class RiskAssessmentRequest(BaseModel):
    assessment_type: str  # monte_carlo, sensitivity
    base_scenario: Dict[str, Any]
    risk_factors: List[Dict[str, Any]]
    simulation_count: int = 1000

class ScenarioAnalysisRequest(BaseModel):
    base_case: Dict[str, Any]
    scenarios: List[Dict[str, Any]]
    comparison_metrics: List[str]

class ModelPerformanceResponse(BaseModel):
    current_performance: Dict[str, float]
    historical_trend: List[Dict[str, Any]]
    drift_detected: bool
    drift_severity: str
    recommendation: str

    model_config = ConfigDict(from_attributes=True)