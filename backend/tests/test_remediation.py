import json
import sys
from pathlib import Path
import numpy as np
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from main import app
from ml_models.risk_calculator import RiskCalculator
from ml_models.trend_forecaster import TrendForecaster
from assignment_pipeline import compute_wape

client = TestClient(app)


def test_risk_calculator_normalization_and_bands():
    rc = RiskCalculator()
    low = rc.calculate_inherent_risk(1, 1, 5, 1, False)
    med = rc.calculate_inherent_risk(7, 7, 1, 8, False)
    high = rc.calculate_inherent_risk(10, 10, 0, 10, True)

    assert rc.get_inherent_risk_band(low) == "Low"
    assert rc.get_inherent_risk_band(med) == "Medium"
    assert rc.get_inherent_risk_band(high) == "High"
    assert high == 100.0

    final_score, final_band = rc.get_final_risk(high, "Critical")
    assert final_score == 100.0
    assert final_band == "Critical"


def test_wape_zero_denominator_handling():
    assert compute_wape(np.array([0.0, 0.0]), np.array([0.0, 0.0])) == 0.0
    assert compute_wape(np.array([0.0, 0.0]), np.array([1.0, 0.0])) == 100.0


def test_trend_forecaster_attribution_and_no_stale_state():
    tf = TrendForecaster(local_files_only=True)
    short = np.array([1.0, 2.0, 3.0])
    err = tf.train_evaluate(short)
    assert "error" in err

    series = np.array([2.0, 3.0, 1.0, 4.0, 2.0, 3.0, 2.0, 5.0, 3.0, 2.0, 4.0, 3.0])
    res = tf.forecast(steps=5, ts_series=series, validation_metrics={"MAE": 1.0})
    assert len(res["forecast"]) == 5
    assert len(res["confidence_intervals"]) == 5
    assert res["model_used"] in ("timesfm_3.0", "fallback_mean")


def test_api_findings_bounds_and_trends_contract():
    bad = client.get("/api/findings?limit=500")
    assert bad.status_code == 422

    ok = client.get("/api/findings?limit=5")
    assert ok.status_code == 200
    assert len(ok.json()["items"]) <= 5

    desc = client.get("/api/trends/descriptive")
    assert desc.status_code == 200
    assert isinstance(desc.json()["dates"], list)

    fc = client.get("/api/trends/forecast")
    assert fc.status_code == 200
    data = fc.json()
    assert len(data["forecast_dates"]) == 30
    assert len(data["forecast_values"]) == 30
    assert data["model_used"] in ("timesfm_3.0", "fallback_mean")


def test_d9_structured_forecast_disjoint_dates():
    d9_path = BACKEND_DIR.parent / "docs" / "d9_structured_forecast.json"
    d9 = json.loads(d9_path.read_text(encoding="utf-8"))
    assert d9["evaluation_type"] == "retrospective_holdout_backtest"
    assert set(d9["historical_dates"]).isdisjoint(set(d9["forecast_dates"]))
