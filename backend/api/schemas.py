from pydantic import BaseModel, Field
from typing import Dict
from datetime import datetime

class PredictionOutput(BaseModel):
    inherent_risk_score: float
    inherent_risk_band: str
    predicted_severity: str
    confidence_score: float
    final_risk_score: float
    final_risk_band: str
    model_version: str
    dataset_version: str
    prediction_timestamp: datetime
    explanation: Dict[str, float]

class SeverityPredictRequest(BaseModel):
    finding_id: str
    exploitability_score: float = Field(..., ge=0.0, le=10.0)
    impact_score: float = Field(..., ge=0.0, le=10.0)
    remediation_complexity: float = Field(..., ge=0.0, le=10.0)
    asset_criticality: float = Field(..., ge=0.0, le=10.0)
    is_recurring: bool
