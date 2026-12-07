import sys
import os
import pandas as pd
from sqlalchemy.orm import Session
from db.database import SessionLocal, engine
from db.models import Report, Finding
from ml_models.risk_calculator import RiskCalculator
from ml_models.severity_classifier import SeverityClassifier
from ml_models.trend_forecaster import TrendForecaster

def verify_dataset(db: Session):
    print("--- DATASET VERIFICATION ---")
    reports = db.query(Report).all()
    findings = db.query(Finding).all()
    print(f"Total Reports: {len(reports)}")
    print(f"Total Findings: {len(findings)}")
    
    if len(findings) == 0:
        print("FAIL: No findings generated.")
        return
        
    df = pd.read_sql(db.query(Finding).statement, db.bind)
    
    # Nulls
    print(f"Null CVSS Scores: {df['cvss_base_score'].isnull().sum()}")
    print(f"Null CVE IDs: {df['cve_id'].isnull().sum()}")
    
    # Temporal Coverage
    print(f"Discovery Date Range: {df['discovery_date'].min()} to {df['discovery_date'].max()}")
    
    # Class Distribution
    print("Severity Label Distribution:")
    print(df['severity_label'].value_counts())
    
    # Irregularities
    print(f"Recurring Findings: {df['is_recurring'].sum()}")
    
    inconsistencies = (df['severity_label'] != df['oracle_severity']).sum()
    print(f"Severity Inconsistencies (Noise): {inconsistencies}")

def test_models(db: Session):
    print("\n--- MODEL EVALUATION ---")
    df = pd.read_sql(db.query(Finding).statement, db.bind)
    
    # Risk Calculator
    print("1. Testing Risk Calculator")
    rc = RiskCalculator()
    sample = df.iloc[0]
    inherent = rc.calculate_inherent_risk(sample['exploitability_score'], sample['impact_score'], 
                                          sample['remediation_complexity'], sample['asset_criticality'], 
                                          sample['is_recurring'])
    band = rc.get_inherent_risk_band(inherent)
    final_score, final_band = rc.get_final_risk(inherent, sample['severity_label'])
    print(f"Sample Inherent Risk: {inherent:.2f} ({band})")
    print(f"Sample Final Risk: {final_score:.2f} ({final_band})")
    
    # Severity Classifier
    print("\n2. Testing Severity Classifier")
    sc = SeverityClassifier()
    sc.train(df)
    
    pred = sc.predict({
        'exploitability_score': 8.5,
        'impact_score': 9.0,
        'remediation_complexity': 2.0
    })
    print(f"Test Prediction: {pred}")
    
    # Trend Forecaster
    print("\n3. Testing Trend Forecaster")
    tf = TrendForecaster()
    # Group by date for trends
    ts_df = df.groupby('discovery_date').size().reset_index(name='total_findings')
    ts_df.set_index('discovery_date', inplace=True)
    ts_df = tf.feature_engineering(ts_df)
    
    metrics = tf.train_evaluate(ts_df['total_findings'].values, validation_splits=3)
    print("Trend Validation Metrics:", metrics)

if __name__ == "__main__":
    db = SessionLocal()
    verify_dataset(db)
    test_models(db)
