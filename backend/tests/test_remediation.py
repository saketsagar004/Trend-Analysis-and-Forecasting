import json
import os
import sys
from pathlib import Path
import numpy as np

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from main import get_findings, get_descriptive_trends, get_trend_forecast
from db.database import SessionLocal
from ml_models.risk_calculator import RiskCalculator
from ml_models.trend_forecaster import TrendForecaster
from assignment_pipeline import compute_wape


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


def test_offline_timesfm_loads_locally_and_no_stale_state(monkeypatch):
    import socket
    def _block_network(*args, **kwargs):
        raise RuntimeError("Outbound network access is blocked during offline test")
    monkeypatch.setattr(socket, "create_connection", _block_network)

    os.environ["HF_HUB_OFFLINE"] = "0"
    tf = TrendForecaster(local_files_only=True)
    assert os.environ.get("HF_HUB_OFFLINE") == "1"
    assert tf.timesfm_forecaster is not None

    short = np.array([1.0, 2.0, 3.0])
    err = tf.train_evaluate(short)
    assert "error" in err

    series = np.array([2.0, 3.0, 1.0, 4.0, 2.0, 3.0, 2.0, 5.0, 3.0, 2.0, 4.0, 3.0])
    res = tf.forecast(steps=5, ts_series=series, validation_metrics={"MAE": 1.0})
    assert res["model_used"] == "timesfm_3.0"
    assert len(res["forecast"]) == 5
    assert all(isinstance(v, float) and v >= 0.0 for v in res["forecast"])
    assert len(res["confidence_intervals"]) == 5
    assert all(len(ci) == 2 and ci[0] <= ci[1] for ci in res["confidence_intervals"])


def test_fallback_mean_no_fabricated_intervals(monkeypatch):
    import timesfm
    def _missing_checkpoint(*args, **kwargs):
        raise FileNotFoundError("Local checkpoint not found")
    monkeypatch.setattr(timesfm.TimesFM3Forecaster, "from_pretrained", _missing_checkpoint)
    tf = TrendForecaster(local_files_only=True)
    assert tf.timesfm_forecaster is None
    series = np.array([2.0, 3.0, 1.0, 4.0, 2.0, 3.0, 2.0, 5.0, 3.0, 2.0, 4.0, 3.0])
    res = tf.forecast(steps=5, ts_series=series, validation_metrics={})
    assert res["model_used"] == "fallback_mean"
    assert res["confidence_intervals"] is None
    assert len(res["forecast"]) == 5


def test_direct_handlers_forecast_contract():
    db = SessionLocal()
    try:
        ok = get_findings(page=1, limit=5, db=db)
        assert len(ok["items"]) <= 5

        desc = get_descriptive_trends(db=db)
        assert isinstance(desc["dates"], list)
        assert len(desc["dates"]) > 0

        data = get_trend_forecast(db=db)
        assert len(data["forecast_dates"]) == 30
        assert len(data["forecast_values"]) == 30
        assert data["model_used"] in ("timesfm_3.0", "fallback_mean")
    finally:
        db.close()


def test_d9_structured_forecast_disjoint_dates():
    d9_path = BACKEND_DIR.parent / "docs" / "d9_structured_forecast.json"
    d9 = json.loads(d9_path.read_text(encoding="utf-8"))
    assert d9["evaluation_type"] == "retrospective_holdout_backtest"
    assert set(d9["historical_dates"]).isdisjoint(set(d9["forecast_dates"]))
