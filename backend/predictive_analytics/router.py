# predictive_analytics/router.py
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database.session import get_db
from .models import ForecastModel, ModelPerformance, Prediction
from utils.dependencies import get_current_user
from .schemas import ForecastRequest, ForecastResponse, RiskAssessmentRequest, ScenarioAnalysisRequest, ModelPerformanceResponse
from .service import PredictiveAnalyticsService
import numpy as np

router = APIRouter(prefix="/analytics", tags=["Predictive Analytics"])

@router.post("/forecast", response_model=ForecastResponse)
def generate_forecast(
    request: ForecastRequest,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    """Generate financial forecasts with explainability"""
    service = PredictiveAnalyticsService(db)
    return service.generate_forecast(request, current_user)

@router.post("/risk-assessment")
def assess_risk(
    request: RiskAssessmentRequest,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    """Run risk assessment with Monte Carlo simulations"""
    service = PredictiveAnalyticsService(db)
    return service.assess_risk(request, current_user)

@router.post("/scenario-analysis")
def analyze_scenarios(
    request: ScenarioAnalysisRequest,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    """Compare different business scenarios"""
    service = PredictiveAnalyticsService(db)
    return service.analyze_scenarios(request, current_user)

@router.get("/models")
def get_forecast_models(
    skip: int = 0,
    limit: int = 10,
    db: Session = Depends(get_db)
):
    """Get all forecast models"""
    models = db.query(ForecastModel).offset(skip).limit(limit).all()
    return {"models": models}

@router.get("/models/{model_id}/performance", response_model=ModelPerformanceResponse)
def get_model_performance(
    model_id: int,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    """Get model performance metrics and drift detection"""
    service = PredictiveAnalyticsService(db)
    result = service.get_model_performance(model_id)
    
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    
    return result

@router.get("/explainability/{prediction_id}")
def get_prediction_explainability(
    prediction_id: int,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    """Get explainability data for a specific prediction"""
    prediction = db.query(Prediction).filter(Prediction.id == prediction_id).first()
    if not prediction:
        raise HTTPException(status_code=404, detail="Prediction not found")
    
    return {
        "prediction_id": prediction_id,
        "explainability": prediction.explainability_data or {},
        "model_used": prediction.model.model_type if prediction.model else "unknown"
    }

@router.post("/models/{model_id}/retrain")
def retrain_model(
    model_id: int,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    """Retrain a specific model with latest data"""
    # Implementation would retrain the model
    return {"message": "Model retraining initiated", "model_id": model_id}

@router.get("/dashboard/metrics")
def get_dashboard_metrics(
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    """Get dashboard metrics for predictive analytics"""
    total_models = db.query(ForecastModel).count()
    active_models = db.query(ForecastModel).filter(ForecastModel.is_active == True).count()
    total_predictions = db.query(Prediction).count()
    
    # Get average accuracy
    recent_predictions = db.query(Prediction).order_by(Prediction.created_at.desc()).limit(100).all()
    accuracy_scores = [p.accuracy_score for p in recent_predictions if p.accuracy_score is not None]
    avg_accuracy = np.mean(accuracy_scores) if accuracy_scores else 0
    
    return {
        "total_models": total_models,
        "active_models": active_models,
        "total_predictions": total_predictions,
        "average_accuracy": round(avg_accuracy, 3),
        "models_need_retraining": db.query(ForecastModel).filter(ForecastModel.drift_detected == True).count()
    }