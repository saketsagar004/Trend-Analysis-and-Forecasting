import logging
import os
import pandas as pd
import numpy as np
from sklearn.metrics import mean_absolute_error, mean_squared_error

logger = logging.getLogger(__name__)

# Load official Google TimesFM 3.0 model
try:
    import timesfm
    _OFFICIAL_TIMESFM_AVAILABLE = True
except Exception as exc:
    logger.warning("Failed to import timesfm: %s", exc)
    _OFFICIAL_TIMESFM_AVAILABLE = False


class TrendForecaster:
    """
    Time-Series Forecaster for Cybersecurity Findings Trends using Google TimesFM 3.0.
    Utilizes TimesFM3Forecaster with native Transformer 10th-90th percentile (80%) quantile intervals.
    """

    def __init__(self, device: str = None, local_files_only: bool = True):
        self.device = device or os.getenv("TIMESFM_DEVICE", "cpu")
        self.local_files_only = local_files_only
        self.timesfm_forecaster = None
        self.history_series = None
        self.validation_metrics = {}

        if _OFFICIAL_TIMESFM_AVAILABLE:
            try:
                if self.local_files_only:
                    os.environ["HF_HUB_OFFLINE"] = "1"
                    try:
                        import huggingface_hub.constants as hf_constants
                        hf_constants.HF_HUB_OFFLINE = True
                    except Exception:
                        pass
                self.timesfm_forecaster = timesfm.TimesFM3Forecaster.from_pretrained(
                    device=self.device
                )
            except Exception as exc:
                logger.error("Failed to initialize TimesFM3Forecaster: %s", exc)
                self.timesfm_forecaster = None

    def smape(self, y_true, y_pred):
        y_true, y_pred = np.array(y_true, dtype=float), np.array(y_pred, dtype=float)
        denominator = (np.abs(y_true) + np.abs(y_pred)) / 2.0
        denominator = np.where(denominator == 0, 1e-8, denominator)
        return float(np.mean(np.abs(y_true - y_pred) / denominator) * 100)

    def feature_engineering(self, df):
        """
        Descriptive time-series feature engineering for trend monitoring.
        """
        df = df.copy()
        if "total_findings" in df.columns:
            df["critical_ratio"] = df.get("critical_findings", 0) / df["total_findings"].replace(0, 1)
            df["total_rolling_3"] = df["total_findings"].rolling(window=3, min_periods=1).mean()
            df["total_rolling_6"] = df["total_findings"].rolling(window=6, min_periods=1).mean()
            df["total_pop_change"] = df["total_findings"].pct_change().replace([np.inf, -np.inf], 0).fillna(0)
        return df

    def _predict(self, context_series: np.ndarray, horizon: int = 30):
        """
        Run inference using Google TimesFM 3.0.
        Returns: (forecast_values, confidence_intervals, model_used)
        """
        c = np.array(context_series, dtype=float)
        if self.timesfm_forecaster is not None:
            try:
                out = self.timesfm_forecaster.predict(
                    context=c,
                    horizon=horizon,
                    return_quantiles=True,
                    make_positive=True,
                )
                mean_fc = np.asarray(out.forecast, dtype=float)
                quantiles = np.asarray(out.quantiles, dtype=float)
                if quantiles.ndim != 2 or quantiles.shape[0] != len(mean_fc) or quantiles.shape[1] < 2:
                    raise ValueError(f"Unexpected quantiles shape: {quantiles.shape}")

                q_lower = np.minimum(quantiles[:, 0], quantiles[:, -1])
                q_upper = np.maximum(quantiles[:, 0], quantiles[:, -1])
                ci = [[round(float(l), 2), round(float(u), 2)] for l, u in zip(q_lower, q_upper)]
                return [round(float(v), 2) for v in mean_fc], ci, "timesfm_3.0"
            except Exception as exc:
                logger.error("TimesFM 3.0 inference failed, using fallback_mean: %s", exc)

        # Fallback estimation if model weights are unavailable (no fabricated uncertainty intervals)
        step_val = max(0.0, float(np.mean(c[-5:]))) if len(c) > 0 else 1.5
        preds = [round(step_val, 2) for _ in range(horizon)]
        return preds, None, "fallback_mean"

    def train_evaluate(self, ts_series, validation_splits: int = 3):
        """
        Walk-forward expanding window cross-validation using Google TimesFM 3.0.
        """
        series = np.array(ts_series, dtype=float)
        self.history_series = series.tolist()
        n = len(series)

        if n < 10:
            self.validation_metrics = {"error": "Insufficient data points for time-series validation."}
            return self.validation_metrics

        split_size = n // (validation_splits + 1)
        timesfm_metrics = []

        for i in range(1, validation_splits + 1):
            train = series[: i * split_size]
            test = series[i * split_size : (i + 1) * split_size]
            steps = len(test)

            tfm_vals, _, _ = self._predict(train, steps)
            timesfm_metrics.append({
                "MAE": mean_absolute_error(test, tfm_vals),
                "RMSE": np.sqrt(mean_squared_error(test, tfm_vals)),
                "sMAPE": self.smape(test, tfm_vals),
            })

        metrics = {
            "MAE": round(float(np.mean([m["MAE"] for m in timesfm_metrics])), 3),
            "RMSE": round(float(np.mean([m["RMSE"] for m in timesfm_metrics])), 3),
            "sMAPE": round(float(np.mean([m["sMAPE"] for m in timesfm_metrics])), 2),
        }
        self.validation_metrics = metrics
        return metrics

    def forecast(self, steps: int = 30, ts_series=None, validation_metrics=None):
        """
        Generate N-step forecast and 10th-90th percentile (80%) quantile intervals.
        """
        series_arr = np.array(ts_series if ts_series is not None else self.history_series, dtype=float)
        if series_arr.size == 0 or (ts_series is None and self.history_series is None):
            raise Exception("Forecaster must be initialized with data before predicting.")

        t_vals, t_ci, model_used = self._predict(series_arr, steps)
        return {
            "model_used": model_used,
            "forecast": t_vals,
            "confidence_intervals": t_ci,
            "validation_metrics": validation_metrics if validation_metrics is not None else self.validation_metrics,
        }
