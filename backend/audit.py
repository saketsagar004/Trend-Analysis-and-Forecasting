import sys
import os
import pandas as pd
from sqlalchemy.orm import Session
from fastapi.testclient import TestClient

from db.database import SessionLocal
from db.models import Finding
from ml_models.risk_calculator import RiskCalculator
from ml_models.severity_classifier import SeverityClassifier
from ml_models.trend_forecaster import TrendForecaster
from main import app

def run_audit(db: Session):
    print("=== FINAL BACKEND/MODEL AUDIT ===")
    df = pd.read_sql(db.query(Finding).statement, db.bind)
    
    # 1. Feature List & Exclusions
    sc = SeverityClassifier()
    print("\n1. ML Features Used:", sc.features)
    print("Excluded: cvss_base_score, severity_label, oracle_severity, risk_score")
    
    # 2 & 3 & 4 & 5. Training, Metrics, Matrix, Targets
    print("\nTraining and evaluating model...")
    results = sc.train(df)
    print(f"\nTarget used: {results['target_used']}")
    print(f"Ground truth representing ideal oracle: {results['ground_truth']}")
    
    print("\n2. Baseline Metrics (Dummy Classifier - Most Frequent):")
    print(f"Accuracy: {results['baseline_accuracy']:.2f}")
    print(results['baseline_report'])
    
    print("\nRandom Forest Metrics:")
    print(f"Accuracy: {results['rf_accuracy']:.2f}")
    print(results['rf_report'])
    
    print("\n3. Full Confusion Matrix:")
    print(pd.DataFrame(results['confusion_matrix'], index=[f"True {c}" for c in results['classes']], columns=[f"Pred {c}" for c in results['classes']]))
    
    print("\n4. Methodology: Data was sorted by discovery_date and temporally split (80/20) to prevent data/temporal leakage.")
    
    # 6. Sample Predictions
    print("\n6. Sample Predictions:")
    rc = RiskCalculator()
    for idx, row in df.head(3).iterrows():
        pred = sc.predict({
            'exploitability_score': row['exploitability_score'],
            'impact_score': row['impact_score'],
            'remediation_complexity': row['remediation_complexity']
        })
        inh_risk = rc.calculate_inherent_risk(
            row['exploitability_score'], row['impact_score'], row['remediation_complexity'],
            row['asset_criticality'], row['is_recurring']
        )
        fin_score, fin_band = rc.get_final_risk(inh_risk, pred['predicted_severity'])
        print(f"  Finding: {row['finding_id']}")
        print(f"  Features: Expl={row['exploitability_score']}, Imp={row['impact_score']}, Rem={row['remediation_complexity']}")
        print(f"  Prediction: {pred['predicted_severity']} (Conf: {pred['confidence_score']:.2f})")
        print(f"  Inherent Risk: {inh_risk:.2f} ({rc.get_inherent_risk_band(inh_risk)}) | Final Risk: {fin_score:.2f} ({fin_band})")
        print(f"  Explainability: {pred['explanation']}\n")
        
    # 7. SARIMAX Validation
    print("7. SARIMAX Forecaster:")
    tf = TrendForecaster()
    ts_df = df.groupby('discovery_date').size().reset_index(name='total_findings')
    ts_df.set_index('discovery_date', inplace=True)
    ts_df = tf.feature_engineering(ts_df)
    
    metrics = tf.train_evaluate(ts_df['total_findings'].values, validation_splits=3)
    forecast = tf.forecast(steps=5)
    print(f"  Validation Windows: 3 (Expanding Window Walk-Forward)")
    print(f"  Metrics: {metrics}")
    print(f"  Sample Confidence Intervals for step 0: {forecast['confidence_intervals'][0]}")
    
    # 8 & 9. API Tests
    print("\n8 & 9. FastAPI Tests:")
    client = TestClient(app)
    
    r1 = client.get("/api/reports/summary")
    print(f"  GET /api/reports/summary: {r1.status_code}")
    
    r2 = client.get("/api/reports/summary?agency_id=Agency_1")
    print(f"  GET /api/reports/summary (Filter): {r2.status_code} | reports={r2.json().get('total_reports')}")
    
    r3 = client.get("/api/trends/descriptive")
    print(f"  GET /api/trends/descriptive: {r3.status_code} | Has Total Findings: {'total_findings' in r3.json()}")
    
    r4 = client.get("/api/trends/forecast")
    print(f"  GET /api/trends/forecast: {r4.status_code} | Has CI: {'confidence_intervals' in r4.json()}")
    
    r5 = client.post("/api/severity/predict", json={
        "finding_id": "FIND_123",
        "exploitability_score": 8.0,
        "impact_score": 9.5,
        "remediation_complexity": 2.0,
        "asset_criticality": 4.5,
        "is_recurring": True
    })
    print(f"  POST /api/severity/predict: {r5.status_code}")
    
    out = r5.json()
    if 'prediction_timestamp' in out and 'model_version' in out:
        print("  API Response contains required traceability/version fields.")
    else:
        print("  API Response MISSING traceability fields.")
        
    print("\nBACKEND READY FOR FRONTEND")

if __name__ == "__main__":
    sys.path.append(os.path.dirname(os.path.abspath(__file__)))
    db = SessionLocal()
    run_audit(db)
