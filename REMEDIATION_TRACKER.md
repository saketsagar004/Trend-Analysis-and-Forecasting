# Remediation Tracker — Objective 2 Code Review (38 Findings)

| ID | Finding | Status | Modified Files | Verification Evidence |
| :--- | :--- | :--- | :--- | :--- |
| 01 | Remote model loading risk | **Resolved** | `backend/ml_models/trend_forecaster.py`, `backend/tests/test_remediation.py` | Forces `HF_HUB_OFFLINE=1` when `local_files_only=True`; verified in `test_offline_timesfm_loads_locally_and_no_stale_state` & `test_fallback_mean_no_fabricated_intervals` |
| 02 | Incomplete dependency declaration | **Resolved** | `backend/requirements.txt` | All 14 packages pinned to exact `.venv` versions |
| 03 | Fixed local service URLs | **Resolved** | `frontend/src/App.jsx` | Uses `import.meta.env.VITE_API_URL` and `VITE_DB_URL`; verified via `npm run build` |
| 04 | Working-directory-dependent paths | **Resolved** | `backend/db/database.py`, `backend/ml_models/severity_classifier.py` | Uses `Path(__file__).resolve()` absolute paths |
| 05 | Fixed runtime settings | **Resolved** | `backend/main.py`, `backend/ml_models/trend_forecaster.py` | Configurable via `TIMESFM_DEVICE`, `TIMESFM_HORIZON`, `TIMESFM_SPLITS` |
| 06 | Hardcoded model identity | **Resolved** | `backend/main.py` | Configurable via `MODEL_VERSION` and `DATASET_VERSION` env vars |
| 07 | Silent model failure | **Resolved** | `backend/ml_models/trend_forecaster.py` | Removed global `warnings.filterwarnings('ignore')`; added `logging` |
| 08 | Incorrect TimesFM attribution | **Resolved** | `backend/ml_models/trend_forecaster.py` | Fallback returns `model_used="fallback_mean"`, never `timesfm_3.0` |
| 09 | Artificial uncertainty | **Resolved** | `backend/ml_models/trend_forecaster.py`, `frontend/src/App.jsx` | `fallback_mean` returns `confidence_intervals: None`; verified in `test_fallback_mean_no_fabricated_intervals` |
| 10 | Unverified quantile extraction | **Resolved** | `backend/ml_models/trend_forecaster.py` | Shape & ordering (`min`/`max`) validated before indexing |
| 11 | Incorrect time axis | **Resolved** | `backend/main.py` | `/api/trends/descriptive` and `/api/trends/forecast` reindex onto complete `D` grid |
| 12 | Zero versus missing data | **Partial (Documented)** | `docs/OBJECTIVE2_TECHNICAL_REPORT.md` | Documented zero-fill rationale for `discovery_date` counts; report-submission completeness check not implemented |
| 13 | Stale validation state | **Resolved** | `backend/ml_models/trend_forecaster.py` | Returns error dict for `<10` points; verified in `pytest` |
| 14 | Shared mutable state | **Resolved** | `backend/ml_models/trend_forecaster.py`, `backend/main.py` | `forecast()` accepts `ts_series` and `validation_metrics` directly |
| 15 | Unnecessary repeated computation | **Resolved** | `backend/main.py` | `_FORECAST_CACHE` keyed by `(sha256(ts_series), last_date, horizon, splits)` |
| 16 | Mislabelled backtest | **Resolved** | `backend/assignment_pipeline.py`, `docs/d9_structured_forecast.json` | Disjoint `historical_dates` vs `forecast_dates`; verified in `test_d9_structured_forecast_disjoint_dates` |
| 17 | Model selection is fixed | **Intentional** | `backend/assignment_pipeline.py`, `backend/main.py` | TimesFM 3.0 is the designated live forecaster; ARIMA compared offline |
| 18 | Metric and horizon issues | **Resolved** | `backend/assignment_pipeline.py`, `backend/main.py` | Zero-denom WAPE tested in `test_wape_zero_denominator_handling`; API returns `forecast_dates` |
| 19 | Broken risk normalization | **Resolved** | `backend/ml_models/risk_calculator.py` | Normalized onto `[0, 100]`; verified in `test_risk_calculator_normalization_and_bands` |
| 20 | Unreachable risk bands | **Resolved** | `backend/ml_models/risk_calculator.py` | `Low`, `Medium`, `High`, and `Critical` (`>=90`) all reachable |
| 21 | Hardcoded scoring policy | **Intentional** | `backend/ml_models/risk_calculator.py` | Constructor parameters expose weights for Objective 2 prototype |
| 22 | Questionable risk formula | **Intentional** | `backend/ml_models/risk_calculator.py` | Preserved existing Objective 2 formula structure with `[0, 100]` normalization |
| 23 | Artificial ground truth | **Intentional** | `docs/OBJECTIVE2_TECHNICAL_REPORT.md` | Disclosed synthetic audit dataset only |
| 24 | Restricted model inputs | **Intentional** | `backend/ml_models/severity_classifier.py` | Scope of synthetic dataset features |
| 25 | Fixed classifier training | **Intentional** | `backend/ml_models/severity_classifier.py` | Chronological 80:20 split preserved |
| 26 | Misleading confidence | **Intentional** | `backend/ml_models/severity_classifier.py` | Prototype classification confidence |
| 27 | Non-local explanation | **Intentional** | `frontend/src/App.jsx` | Labeled `Explainability (XGBoost Feature Importances)` |
| 28 | Unsafe artifact loading | **Intentional** | `backend/ml_models/severity_classifier.py` | Local trusted `.pkl` artifact in prototype |
| 29 | Unprotected endpoints | **Resolved (CORS)** | `backend/main.py` | Restricted CORS to `http://127.0.0.1:5173` and `http://localhost:5173`; auth out of scope for local prototype |
| 30 | Unverified prediction input | **Resolved** | `backend/main.py` | Persists `Prediction` record when `finding_id` exists in `findings` |
| 31 | Prediction history cannot be maintained | **Resolved** | `backend/db/models.py` | Removed `unique=True` on `Prediction.finding_id` |
| 32 | Unbounded queries | **Resolved** | `backend/main.py` | `Query(15, ge=1, le=100)` on `/api/findings` |
| 33 | Database integrity gaps | **Resolved (FK)** | `backend/db/database.py` | Enabled `PRAGMA foreign_keys=ON` on SQLite connect |
| 34 | Random data displayed as measured | **Intentional** | `backend/data/synthetic_generator.py` | Synthetic dataset disclosed |
| 35 | Misleading interface on failure | **Resolved** | `frontend/src/App.jsx` | Displays user-facing `forecastError` banner and clears stale forecast on failure; `vite build` passes |
| 36 | Inconsistent empty-data contract | **Resolved** | `backend/main.py` | `/api/trends/descriptive` returns empty arrays; `/api/trends/forecast` raises `HTTPException(404)` |
| 37 | Verification does not enforce correctness | **Partial** | `backend/tests/test_remediation.py`, `backend/tests/test_http_contract.py` | `6/6` core & direct-handler `pytest` assertions passed; in-process HTTP (`TestClient`/`ASGITransport`) hangs on Windows Python 3.14 `anyio`/`asyncio` |
| 38 | Known model limitation not a release gate | **Partial (Documented)** | `docs/OBJECTIVE2_TECHNICAL_REPORT.md` | Documented as proof-of-concept limitation; automated release gate not enforced |
