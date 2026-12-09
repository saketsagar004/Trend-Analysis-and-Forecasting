import pandas as pd
from xgboost import XGBClassifier
from sklearn.dummy import DummyClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, accuracy_score, confusion_matrix
from sklearn.preprocessing import LabelEncoder
import numpy as np
import joblib
import os

from pathlib import Path

class SeverityClassifier:
    def __init__(self, model_path=None):
        default_path = Path(__file__).resolve().parent.parent / "artifacts" / "severity_xgb_model.pkl"
        self.model_path = str(model_path or default_path)
        self.model = None
        self.baseline_model = None
        self.features = ['exploitability_score', 'impact_score', 'remediation_complexity']
        self.classes = ['Low', 'Medium', 'High', 'Critical']
        self.label_encoder = LabelEncoder()
        self.label_encoder.fit(self.classes)
        
    def train(self, df):
        # Temporal split to avoid leakage
        # Sort by discovery_date before splitting
        df = df.sort_values(by='discovery_date')
        X = df[self.features]
        # We are specifically training on the noisy observed labels, NOT oracle_severity
        y = df['severity_label']
        
        split_idx = int(len(X) * 0.8)
        X_train, X_test = X.iloc[:split_idx], X.iloc[split_idx:]
        y_train, y_test = y.iloc[:split_idx], y.iloc[split_idx:]
        
        # Baseline model (most frequent)
        self.baseline_model = DummyClassifier(strategy="most_frequent")
        self.baseline_model.fit(X_train, y_train)
        baseline_pred = self.baseline_model.predict(X_test)
        
        # XGBoost requires numeric labels
        y_train_num = self.label_encoder.transform(y_train)
        y_test_num = self.label_encoder.transform(y_test)
        
        # Compute sample weights to heavily boost the Critical class recall
        critical_idx = self.label_encoder.transform(['Critical'])[0]
        
        # Default weight 1.0, Critical weight 20.0
        sample_weights = np.ones(len(y_train_num))
        sample_weights[y_train_num == critical_idx] = 20.0
        
        # XGBoost model
        self.model = XGBClassifier(
            n_estimators=150, 
            learning_rate=0.05, 
            max_depth=4, 
            random_state=42, 
            eval_metric='mlogloss'
        )
        self.model.fit(X_train, y_train_num, sample_weight=sample_weights)
        
        y_pred_num = self.model.predict(X_test)
        y_pred = self.label_encoder.inverse_transform(y_pred_num)
        
        results = {
            "features": self.features,
            "target_used": "severity_label",
            "ground_truth": "oracle_severity",
            "baseline_accuracy": accuracy_score(y_test, baseline_pred),
            "baseline_report": classification_report(y_test, baseline_pred, zero_division=0),
            "rf_accuracy": accuracy_score(y_test, y_pred),
            "rf_report": classification_report(y_test, y_pred, zero_division=0),
            "confusion_matrix": confusion_matrix(y_test, y_pred, labels=self.classes).tolist(),
            "classes": self.classes
        }
        
        os.makedirs(os.path.dirname(self.model_path), exist_ok=True)
        joblib.dump(self.model, self.model_path)
        
        return results

    def load_model(self):
        if os.path.exists(self.model_path):
            self.model = joblib.load(self.model_path)
        else:
            raise Exception("Model not found. Please train first.")

    def predict(self, feature_dict):
        if not self.model:
            self.load_model()
            
        X = pd.DataFrame([feature_dict])[self.features]
        pred_num = self.model.predict(X)[0]
        pred = self.label_encoder.inverse_transform([pred_num])[0]
        
        proba = self.model.predict_proba(X)[0]
        confidence = max(proba)
        
        # Using feature_importances_ from XGBoost
        importances = self.model.feature_importances_
        # Ensure it's converted to standard python float instead of np.float32 for JSON serialization
        explanation = {feat: float(imp) for feat, imp in zip(self.features, importances)}
        
        return {
            "predicted_severity": pred,
            "confidence_score": confidence,
            "explanation": explanation
        }
