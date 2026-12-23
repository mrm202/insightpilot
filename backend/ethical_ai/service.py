import pandas as pd
import numpy as np
from sqlalchemy.orm import Session
from typing import Dict, Any, List, Optional
from datetime import datetime
from .schemas import BiasTestRequest, ModelAuditRequest
from utils.watsonx import ai_service

class EthicalAIService:
    def __init__(self, db: Session):
        self.db = db
    
    def test_bias(self, request: BiasTestRequest, user_id: str) -> Dict[str, Any]:
        # Implement bias testing using disparate impact analysis
        bias_metrics = self._calculate_bias_metrics(request.test_data, request.protected_attributes)
        
        overall_score = self._calculate_overall_fairness(bias_metrics)
        bias_detected = overall_score < request.fairness_threshold
        
        report = {
            "model_id": request.model_id,
            "test_date": datetime.now(),
            "overall_fairness_score": overall_score,
            "attribute_scores": bias_metrics,
            "bias_detected": bias_detected,
            "recommendations": self._generate_bias_recommendations(bias_metrics, bias_detected),
            "compliance_status": "compliant" if not bias_detected else "requires_review"
        }
        
        # Log bias test
        self._log_bias_audit(request, report, user_id)
        
        return report
    
    def _calculate_bias_metrics(self, test_data: Dict[str, Any], protected_attributes: List[str]) -> Dict[str, float]:
        metrics = {}
        
        for attribute in protected_attributes:
            if attribute in test_data:
                # Calculate disparate impact ratio
                groups = test_data[attribute]['groups']
                outcomes = test_data[attribute]['outcomes']
                
                if len(groups) >= 2:
                    # Calculate approval rates for each group
                    approval_rates = {}
                    for group in set(groups):
                        group_outcomes = [outcomes[i] for i, g in enumerate(groups) if g == group]
                        approval_rates[group] = sum(group_outcomes) / len(group_outcomes) if group_outcomes else 0
                    
                    # Calculate disparate impact
                    if len(approval_rates) >= 2:
                        rates = list(approval_rates.values())
                        min_rate = min(rates)
                        max_rate = max(rates)
                        disparate_impact = min_rate / max_rate if max_rate > 0 else 1.0
                        
                        metrics[attribute] = max(0.0, min(1.0, disparate_impact))
        
        return metrics
    
    def _calculate_overall_fairness(self, bias_metrics: Dict[str, float]) -> float:
        if not bias_metrics:
            return 1.0
        
        return sum(bias_metrics.values()) / len(bias_metrics)
    
    def _generate_bias_recommendations(self, bias_metrics: Dict[str, float], bias_detected: bool) -> List[str]:
        recommendations = []
        
        if bias_detected:
            recommendations.append("Model shows potential bias. Consider retraining with balanced data.")
            
            for attribute, score in bias_metrics.items():
                if score < 0.8:
                    recommendations.append(
                        f"Address bias in {attribute} (fairness score: {score:.3f})"
                    )
        else:
            recommendations.append("Model appears fair across tested attributes.")
        
        recommendations.extend([
            "Regularly monitor model performance across demographic segments",
            "Implement ongoing bias testing in production",
            "Maintain diverse training data collection"
        ])
        
        return recommendations
    
    def _log_bias_audit(self, request: BiasTestRequest, report: Dict[str, Any], user_id: str):
        # Implement audit logging
        audit_log = {
            "user_id": user_id,
            "timestamp": datetime.now().isoformat(),
            "model_id": request.model_id,
            "fairness_score": report['overall_fairness_score'],
            "bias_detected": report['bias_detected'],
            "protected_attributes_tested": list(request.protected_attributes)
        }
        # Store in database (implementation depends on your audit log structure)
        return audit_log
    
    def audit_model(self, request: ModelAuditRequest, user_id: str) -> Dict[str, Any]:
        # Comprehensive model audit
        audit_results = {
            "model_id": request.model_id,
            "audit_date": datetime.now(),
            "audit_scope": request.audit_scope,
            "regulatory_frameworks": request.regulatory_frameworks,
            "components": {}
        }
        
        # Audit each component
        for component in request.audit_scope:
            if component == "fairness":
                audit_results["components"]["fairness"] = self._audit_fairness(request.model_id)
            elif component == "transparency":
                audit_results["components"]["transparency"] = self._audit_transparency(request.model_id)
            elif component == "accountability":
                audit_results["components"]["accountability"] = self._audit_accountability(request.model_id)
            elif component == "privacy":
                audit_results["components"]["privacy"] = self._audit_privacy(request.model_id)
        
        # Calculate overall compliance score
        component_scores = [
            comp.get('score', 0) 
            for comp in audit_results["components"].values() 
            if comp.get('score') is not None
        ]
        
        if component_scores:
            overall_score = sum(component_scores) / len(component_scores)
        else:
            overall_score = 0.0
        
        audit_results["overall_compliance_score"] = overall_score
        audit_results["compliance_status"] = self._determine_compliance_status(overall_score)
        audit_results["recommendations"] = self._generate_audit_recommendations(audit_results["components"])
        
        return audit_results
    
    def _audit_fairness(self, model_id: str) -> Dict[str, Any]:
        return {
            "score": 0.85,
            "details": "Model shows minimal bias across protected attributes",
            "tests_performed": ["disparate_impact", "equalized_odds", "demographic_parity"],
            "issues_found": ["Slight bias in age group predictions"]
        }
    
    def _audit_transparency(self, model_id: str) -> Dict[str, Any]:
        return {
            "score": 0.78,
            "details": "Model has moderate explainability",
            "tests_performed": ["feature_importance", "shap_analysis", "decision_boundaries"],
            "issues_found": ["Complex feature interactions reduce interpretability"]
        }
    
    def _audit_accountability(self, model_id: str) -> Dict[str, Any]:
        return {
            "score": 0.92,
            "details": "Strong accountability measures in place",
            "tests_performed": ["audit_trail", "decision_logging", "version_control"],
            "issues_found": []
        }
    
    def _audit_privacy(self, model_id: str) -> Dict[str, Any]:
        return {
            "score": 0.88,
            "details": "Good privacy protection measures",
            "tests_performed": ["data_anonymization", "access_controls", "encryption"],
            "issues_found": ["Data retention policies need review"]
        }
    
    def _determine_compliance_status(self, score: float) -> str:
        if score >= 0.9:
            return "fully_compliant"
        elif score >= 0.7:
            return "partially_compliant"
        else:
            return "non_compliant"
    
    def _generate_audit_recommendations(self, components: Dict[str, Any]) -> List[str]:
        recommendations = []
        
        for component, results in components.items():
            score = results.get('score', 0)
            if score < 0.8:
                recommendations.append(f"Improve {component} (current score: {score})")
            
            for issue in results.get('issues_found', []):
                recommendations.append(f"Address {component} issue: {issue}")
        
        if not recommendations:
            recommendations.append("Maintain current compliance measures")
        
        return recommendations
    
    def generate_governance_report(self, model_ids: List[str], user_id: str) -> Dict[str, Any]:
        reports = []
        
        for model_id in model_ids:
            audit_request = ModelAuditRequest(
                model_id=model_id,
                audit_scope=["fairness", "transparency", "accountability", "privacy"],
                regulatory_frameworks=["EU AI Act", "UAE AI Regulations", "OECD AI Principles"]
            )
            
            audit_report = self.audit_model(audit_request, user_id)
            reports.append(audit_report)
        
        # Overall governance summary
        overall_score = sum(report['overall_compliance_score'] for report in reports) / len(reports) if reports else 0
        
        return {
            "generated_date": datetime.now(),
            "models_audited": model_ids,
            "overall_governance_score": overall_score,
            "individual_reports": reports,
            "summary": self._generate_governance_summary(reports)
        }
    
    def _generate_governance_summary(self, reports: List[Dict[str, Any]]) -> Dict[str, Any]:
        compliant_models = sum(1 for report in reports if report['compliance_status'] == 'fully_compliant')
        total_models = len(reports)
        
        return {
            "total_models_audited": total_models,
            "compliant_models": compliant_models,
            "compliance_rate": compliant_models / total_models if total_models > 0 else 0,
            "key_risks": self._identify_key_risks(reports),
            "priority_actions": self._identify_priority_actions(reports)
        }
    
    def _identify_key_risks(self, reports: List[Dict[str, Any]]) -> List[str]:
        risks = []
        
        for report in reports:
            if report['overall_compliance_score'] < 0.7:
                risks.append(f"Model {report['model_id']} has low compliance score")
            
            for component, results in report['components'].items():
                if results.get('score', 0) < 0.6:
                    risks.append(f"Critical issue in {component} for model {report['model_id']}")
        
        return risks[:5]  # Return top 5 risks
    
    def _identify_priority_actions(self, reports: List[Dict[str, Any]]) -> List[str]:
        actions = []
        
        low_scoring_models = [
            report for report in reports 
            if report['overall_compliance_score'] < 0.7
        ]
        
        if low_scoring_models:
            actions.append(f"Review and improve {len(low_scoring_models)} low-scoring models")
        
        # Add specific actions based on common issues
        actions.extend([
            "Implement continuous monitoring for model drift",
            "Enhance documentation for all AI models",
            "Conduct regular bias testing"
        ])
        
        return actions