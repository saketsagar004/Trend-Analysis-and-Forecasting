import json
import os
import sqlite3
import warnings
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from statsmodels.tsa.arima.model import ARIMA

from ml_models.trend_forecaster import TrendForecaster

warnings.filterwarnings("ignore")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "cyber_audit.db")
DOCS_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "docs"))
PLOTS_DIR = os.path.join(DOCS_DIR, "plots")
os.makedirs(PLOTS_DIR, exist_ok=True)


def compute_wape(y_true: np.ndarray, y_pred: np.ndarray, eps: float = 1e-8) -> float:
    """Weighted Absolute Percentage Error with zero-denominator guard."""
    denom = float(np.sum(np.abs(y_true)))
    if denom < eps:
        return 0.0 if float(np.sum(np.abs(y_pred))) < eps else 100.0
    return float(np.sum(np.abs(y_true - y_pred)) / (denom + eps) * 100.0)


def compute_mae(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.mean(np.abs(y_true - y_pred)))


def compute_rmse(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.sqrt(np.mean((y_true - y_pred) ** 2)))


def naive_forecast(train: np.ndarray, steps: int) -> np.ndarray:
    return np.full(steps, float(train[-1]))


def seasonal_naive_forecast(train: np.ndarray, steps: int, season_len: int) -> np.ndarray:
    if len(train) < season_len:
        return naive_forecast(train, steps)
    last_season = train[-season_len:]
    reps = int(np.ceil(steps / season_len))
    return np.tile(last_season, reps)[:steps].astype(float)


def arima_forecast(train: np.ndarray, steps: int, order=(1, 0, 1)) -> np.ndarray:
    try:
        model = ARIMA(train, order=order)
        fit = model.fit()
        fc = fit.forecast(steps=steps)
        return np.maximum(0.0, np.asarray(fc, dtype=float))
    except Exception:
        return naive_forecast(train, steps)


def prepare_time_series(db_path: str):
    conn = sqlite3.connect(db_path)
    findings = pd.read_sql("SELECT * FROM findings", conn)
    reports = pd.read_sql("SELECT * FROM reports", conn)
    conn.close()

    findings["discovery_date"] = pd.to_datetime(findings["discovery_date"])
    full_days = pd.date_range(findings["discovery_date"].min(), findings["discovery_date"].max(), freq="D")

    daily_total = findings.groupby("discovery_date").size().reindex(full_days, fill_value=0)
    daily_total.name = "total_findings"

    high_crit = findings[findings["severity_label"].isin(["High", "Critical"])]
    daily_hc = high_crit.groupby("discovery_date").size().reindex(full_days, fill_value=0)
    daily_hc.name = "high_critical_findings"

    weekly_total = daily_total.resample("W-MON").sum()
    weekly_hc = daily_hc.resample("W-MON").sum()

    return {
        "findings": findings,
        "reports": reports,
        "daily_total": daily_total,
        "daily_hc": daily_hc,
        "weekly_total": weekly_total,
        "weekly_hc": weekly_hc,
    }


def evaluate_models_on_series(
    series: pd.Series,
    test_size: int,
    horizons: list,
    season_len: int,
    timesfm_model: TrendForecaster,
    arima_order=(1, 0, 1),
):
    values = series.values.astype(float)
    dates = series.index
    train = values[:-test_size]
    test = values[-test_size:]
    test_dates = dates[-test_size:]

    preds = {
        "Naive": naive_forecast(train, test_size),
        "Seasonal-Naive": seasonal_naive_forecast(train, test_size, season_len),
        "ARIMA": arima_forecast(train, test_size, order=arima_order),
    }

    # TimesFM 3.0 zero-shot forecast on train context
    timesfm_model.train_evaluate(train, validation_splits=2)
    tf_res = timesfm_model.forecast(steps=test_size)
    preds["TimesFM-3.0"] = np.asarray(tf_res["forecast"], dtype=float)
    tf_ci = tf_res.get("confidence_intervals", {})

    rows = []
    for h in horizons:
        if h > test_size:
            continue
        y_t = test[:h]
        for m_name, y_p_full in preds.items():
            y_p = y_p_full[:h]
            rows.append({
                "horizon": h,
                "model": m_name,
                "WAPE": round(compute_wape(y_t, y_p), 2),
                "MAE": round(compute_mae(y_t, y_p), 3),
                "RMSE": round(compute_rmse(y_t, y_p), 3),
            })

    return {
        "train": train,
        "test": test,
        "train_dates": dates[:-test_size],
        "test_dates": test_dates,
        "preds": preds,
        "timesfm_ci": tf_ci,
        "metrics": pd.DataFrame(rows),
    }


def plot_d4_exploratory(data: dict):
    fig, axes = plt.subplots(2, 1, figsize=(12, 8), sharex=False)

    daily = data["daily_total"]
    rolling_7 = daily.rolling(7, min_periods=1).mean()
    axes[0].plot(daily.index, daily.values, alpha=0.45, color="#64748b", label="Daily Findings")
    axes[0].plot(rolling_7.index, rolling_7.values, color="#2563eb", linewidth=2, label="7-Day Rolling Mean")
    axes[0].set_title("D4: Daily Cybersecurity Findings & 7-Day Rolling Mean (2022-12 to 2023-12)")
    axes[0].set_ylabel("Findings Count")
    axes[0].legend()
    axes[0].grid(alpha=0.25)

    weekly_tot = data["weekly_total"]
    weekly_hc = data["weekly_hc"]
    axes[1].plot(weekly_tot.index, weekly_tot.values, marker="o", markersize=4, color="#0f172a", label="Weekly Total Findings")
    axes[1].plot(weekly_hc.index, weekly_hc.values, marker="s", markersize=4, color="#dc2626", label="Weekly High+Critical Findings")
    axes[1].set_title("D4: Weekly Aggregated Findings (Total vs. High+Critical)")
    axes[1].set_ylabel("Weekly Findings")
    axes[1].legend()
    axes[1].grid(alpha=0.25)

    plt.tight_layout()
    out_path = os.path.join(PLOTS_DIR, "d4_exploratory_trends.png")
    plt.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def plot_d8_comparison(daily_eval: dict, weekly_eval: dict):
    fig, axes = plt.subplots(2, 1, figsize=(12, 8))

    # Daily 30-day horizon
    h_d = 30
    td = daily_eval["test_dates"][:h_d]
    axes[0].plot(td, daily_eval["test"][:h_d], color="#0f172a", linewidth=2, marker="o", markersize=3, label="Actual")
    colors = {"Naive": "#94a3b8", "Seasonal-Naive": "#f59e0b", "ARIMA": "#10b981", "TimesFM-3.0": "#2563eb"}
    for m_name, y_p in daily_eval["preds"].items():
        axes[0].plot(td, y_p[:h_d], linestyle="--" if m_name != "TimesFM-3.0" else "-", linewidth=1.8, color=colors[m_name], label=m_name)
    axes[0].set_title("D8: Daily Findings — Actual vs. Forecast (30-Day Holdout)")
    axes[0].set_ylabel("Findings / Day")
    axes[0].legend(ncol=3)
    axes[0].grid(alpha=0.25)

    # Weekly 12-week horizon
    tw = weekly_eval["test_dates"]
    axes[1].plot(tw, weekly_eval["test"], color="#0f172a", linewidth=2, marker="o", markersize=4, label="Actual")
    for m_name, y_p in weekly_eval["preds"].items():
        axes[1].plot(tw, y_p, linestyle="--" if m_name != "TimesFM-3.0" else "-", linewidth=1.8, color=colors[m_name], label=m_name)
    axes[1].set_title("D8: Weekly Findings — Actual vs. Forecast (12-Week Holdout)")
    axes[1].set_ylabel("Findings / Week")
    axes[1].legend(ncol=3)
    axes[1].grid(alpha=0.25)

    plt.tight_layout()
    out_path = os.path.join(PLOTS_DIR, "d8_forecast_comparison.png")
    plt.savefig(out_path, dpi=150)
    plt.close(fig)

    # Residuals plot for Daily 30-day
    fig2, ax = plt.subplots(figsize=(12, 4))
    for m_name in ["Naive", "ARIMA", "TimesFM-3.0"]:
        res = daily_eval["test"][:h_d] - daily_eval["preds"][m_name][:h_d]
        ax.plot(td, res, marker="o", markersize=3, label=f"{m_name} Residual (Actual - Pred)")
    ax.axhline(0, color="#0f172a", linestyle=":", linewidth=1)
    ax.set_title("D8: Forecast Residuals Over 30-Day Holdout (Daily Findings)")
    ax.set_ylabel("Residual Error")
    ax.legend()
    ax.grid(alpha=0.25)
    plt.tight_layout()
    res_path = os.path.join(PLOTS_DIR, "d8_residuals_analysis.png")
    plt.savefig(res_path, dpi=150)
    plt.close(fig2)

    return out_path, res_path


def main():
    print("Preparing time series from cyber_audit.db...")
    data = prepare_time_series(DB_PATH)
    d4_path = plot_d4_exploratory(data)
    print("Saved D4 plot:", d4_path)

    timesfm_model = TrendForecaster()

    daily_eval = evaluate_models_on_series(
        data["daily_total"], test_size=30, horizons=[7, 14, 30], season_len=7, timesfm_model=timesfm_model
    )
    weekly_eval = evaluate_models_on_series(
        data["weekly_total"], test_size=12, horizons=[4, 8, 12], season_len=4, timesfm_model=timesfm_model
    )
    weekly_hc_eval = evaluate_models_on_series(
        data["weekly_hc"], test_size=12, horizons=[4, 8, 12], season_len=4, timesfm_model=timesfm_model
    )

    d8_comp, d8_res = plot_d8_comparison(daily_eval, weekly_eval)
    print("Saved D8 plots:", d8_comp, d8_res)

    print("\n=== DAILY TOTAL FINDINGS (WAPE & MAE) ===")
    print(daily_eval["metrics"].to_string(index=False))

    print("\n=== WEEKLY TOTAL FINDINGS (WAPE & MAE) ===")
    print(weekly_eval["metrics"].to_string(index=False))

    print("\n=== WEEKLY HIGH+CRITICAL FINDINGS (WAPE & MAE) ===")
    print(weekly_hc_eval["metrics"].to_string(index=False))

    # D9: Structured Forecast Output (retrospective holdout evaluation)
    d9_output = {
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "evaluation_type": "retrospective_holdout_backtest",
        "indicator": "total_findings",
        "frequency": "D",
        "model_name": "Google TimesFM 3.0",
        "historical_dates": [str(d.date()) for d in daily_eval["train_dates"][-30:]],
        "historical_values": [int(v) for v in daily_eval["train"][-30:]],
        "forecast_dates": [str(d.date()) for d in daily_eval["test_dates"]],
        "actual_holdout_values": [int(v) for v in daily_eval["test"]],
        "predicted_values": [round(float(v), 2) for v in daily_eval["preds"]["TimesFM-3.0"]],
        "evaluation_metrics": daily_eval["metrics"][daily_eval["metrics"]["model"] == "TimesFM-3.0"].to_dict(orient="records"),
    }
    d9_path = os.path.join(DOCS_DIR, "d9_structured_forecast.json")
    with open(d9_path, "w", encoding="utf-8") as f:
        json.dump(d9_output, f, indent=2)
    print("\nSaved D9 structured output:", d9_path)


if __name__ == "__main__":
    main()
