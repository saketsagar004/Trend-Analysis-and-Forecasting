import hashlib
import os
from fastapi import FastAPI, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
import pandas as pd
from datetime import datetime, timedelta

from db.database import engine, get_db, Base
from db.models import Report, Finding, Prediction
from api.schemas import SeverityPredictRequest, PredictionOutput
from ml_models.risk_calculator import RiskCalculator
from ml_models.severity_classifier import SeverityClassifier
from ml_models.trend_forecaster import TrendForecaster

from fastapi.middleware.cors import CORSMiddleware

# Initialize Models
Base.metadata.create_all(bind=engine)
app = FastAPI(title="Cyber Audit AI Platform API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

DEFAULT_HORIZON = int(os.getenv("TIMESFM_HORIZON", "30"))
DEFAULT_SPLITS = int(os.getenv("TIMESFM_SPLITS", "3"))
MODEL_VERSION = os.getenv("MODEL_VERSION", "v1.1.0-xgb")
DATASET_VERSION = os.getenv("DATASET_VERSION", "v1.0")
_FORECAST_CACHE = {}

risk_calc = RiskCalculator()
severity_model = SeverityClassifier()
trend_model = TrendForecaster()

# Endpoint: /api/reports/summary
@app.get("/api/reports/summary")
def get_reports_summary(
    agency_id: Optional[str] = None,
    audit_domain: Optional[str] = None,
    sector: Optional[str] = None,
    db: Session = Depends(get_db)
):
    query = db.query(Report)
    if agency_id:
        query = query.filter(Report.agency_id == agency_id)
    if audit_domain:
        query = query.filter(Report.audit_domain == audit_domain)
    if sector:
        query = query.filter(Report.sector == sector)
        
    reports = query.all()
    
    return {
        "total_reports": len(reports),
        "average_quality_score": sum([r.report_quality_score for r in reports]) / max(len(reports), 1),
        "average_benchmark_score": sum([r.benchmark_score for r in reports]) / max(len(reports), 1)
    }

# Endpoint: /api/findings
@app.get("/api/findings")
def get_findings(
    page: int = Query(1, ge=1),
    limit: int = Query(15, ge=1, le=100),
    severity: Optional[str] = None,
    filter_target: Optional[str] = "observed",
    search: Optional[str] = None,
    db: Session = Depends(get_db)
):
    query = db.query(Finding)
    if severity and severity != "All":
        if filter_target == "oracle":
            query = query.filter(Finding.oracle_severity == severity)
        else:
            query = query.filter(Finding.severity_label == severity)
    if search:
        search_fmt = f"%{search}%"
        query = query.filter(
            (Finding.finding_id.ilike(search_fmt)) |
            (Finding.vulnerability_name.ilike(search_fmt)) |
            (Finding.affected_asset.ilike(search_fmt)) |
            (Finding.cve_id.ilike(search_fmt))
        )
    total = query.count()
    offset = max(page - 1, 0) * limit
    findings = query.order_by(Finding.discovery_date.desc()).offset(offset).limit(limit).all()
    
    return {
        "total": total,
        "page": page,
        "limit": limit,
        "items": [
            {
                "finding_id": f.finding_id,
                "report_id": f.report_id,
                "vulnerability_name": f.vulnerability_name,
                "cve_id": f.cve_id or "N/A",
                "cvss_base_score": f.cvss_base_score,
                "affected_asset": f.affected_asset,
                "asset_criticality": f.asset_criticality,
                "discovery_date": str(f.discovery_date),
                "exploitability_score": f.exploitability_score,
                "impact_score": f.impact_score,
                "remediation_complexity": f.remediation_complexity,
                "is_recurring": f.is_recurring,
                "severity_label": f.severity_label,
                "oracle_severity": f.oracle_severity
            }
            for f in findings
        ]
    }

# Endpoint: /api/trends/descriptive
@app.get("/api/trends/descriptive")
def get_descriptive_trends(
    db: Session = Depends(get_db)
):
    df = pd.read_sql(db.query(Finding).statement, db.bind)
    if df.empty:
        return {"dates": [], "total_findings": [], "rolling_3_mean": [], "growth_rate": []}

    df['discovery_date'] = pd.to_datetime(df['discovery_date'])
    full_days = pd.date_range(df['discovery_date'].min(), df['discovery_date'].max(), freq='D')
    ts_df = df.groupby('discovery_date').size().reindex(full_days, fill_value=0).to_frame(name='total_findings')
    ts_df = trend_model.feature_engineering(ts_df)
    
    return {
        "dates": ts_df.index.strftime('%Y-%m-%d').tolist(),
        "total_findings": ts_df['total_findings'].tolist(),
        "rolling_3_mean": ts_df['total_rolling_3'].fillna(0).tolist(),
        "growth_rate": ts_df['total_pop_change'].fillna(0).tolist()
    }

# Endpoint: /api/trends/forecast
@app.get("/api/trends/forecast")
def get_trend_forecast(db: Session = Depends(get_db)):
    df = pd.read_sql(db.query(Finding).statement, db.bind)
    if df.empty:
        raise HTTPException(status_code=404, detail="No data available for forecasting.")

    df['discovery_date'] = pd.to_datetime(df['discovery_date'])
    last_date = df['discovery_date'].max()
    full_days = pd.date_range(df['discovery_date'].min(), last_date, freq='D')
    ts_series = df.groupby('discovery_date').size().reindex(full_days, fill_value=0).values

    series_hash = hashlib.sha256(ts_series.tobytes()).hexdigest()
    cache_key = (series_hash, str(last_date.date()), DEFAULT_HORIZON, DEFAULT_SPLITS)
    if cache_key in _FORECAST_CACHE:
        return _FORECAST_CACHE[cache_key]

    metrics = trend_model.train_evaluate(ts_series, validation_splits=DEFAULT_SPLITS)
    forecast_results = trend_model.forecast(steps=DEFAULT_HORIZON, ts_series=ts_series, validation_metrics=metrics)
    forecast_dates = [(last_date + timedelta(days=i + 1)).strftime('%Y-%m-%d') for i in range(DEFAULT_HORIZON)]

    response_payload = {
        "model_used": forecast_results["model_used"],
        "validation_metrics": forecast_results["validation_metrics"],
        "forecast_steps": list(range(len(forecast_results["forecast"]))),
        "forecast_dates": forecast_dates,
        "forecast_values": forecast_results["forecast"],
        "confidence_intervals": forecast_results["confidence_intervals"]
    }
    _FORECAST_CACHE[cache_key] = response_payload
    return response_payload

# Endpoint: /api/severity/predict
@app.post("/api/severity/predict", response_model=PredictionOutput)
def predict_severity(request: SeverityPredictRequest, db: Session = Depends(get_db)):
    inherent_risk = risk_calc.calculate_inherent_risk(
        request.exploitability_score, 
        request.impact_score, 
        request.remediation_complexity, 
        request.asset_criticality, 
        request.is_recurring
    )
    inherent_band = risk_calc.get_inherent_risk_band(inherent_risk)
    
    # ML Prediction
    model_output = severity_model.predict({
        'exploitability_score': request.exploitability_score,
        'impact_score': request.impact_score,
        'remediation_complexity': request.remediation_complexity
    })
    
    final_risk, final_band = risk_calc.get_final_risk(inherent_risk, model_output['predicted_severity'])
    now = datetime.now()

    if request.finding_id:
        existing_finding = db.query(Finding).filter(Finding.finding_id == request.finding_id).first()
        if existing_finding:
            db.add(Prediction(
                finding_id=request.finding_id,
                inherent_risk_score=round(inherent_risk, 2),
                inherent_risk_band=inherent_band,
                predicted_severity=model_output['predicted_severity'],
                severity_confidence=round(float(model_output['confidence_score']), 4),
                final_risk_score=round(final_risk, 2),
                final_risk_band=final_band,
                model_version=MODEL_VERSION,
                dataset_version=DATASET_VERSION,
                prediction_timestamp=now
            ))
            db.commit()

    return PredictionOutput(
        inherent_risk_score=round(inherent_risk, 2),
        inherent_risk_band=inherent_band,
        predicted_severity=model_output['predicted_severity'],
        confidence_score=round(float(model_output['confidence_score']), 4),
        final_risk_score=round(final_risk, 2),
        final_risk_band=final_band,
        model_version=MODEL_VERSION,
        dataset_version=DATASET_VERSION,
        prediction_timestamp=now,
        explanation={k: round(float(v), 4) for k, v in model_output['explanation'].items()}
    )
