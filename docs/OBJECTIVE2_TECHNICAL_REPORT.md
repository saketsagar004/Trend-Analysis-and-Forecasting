# Objective 2: Trend Analysis and Forecasting — Technical Report (D1–D11)

## D1. Brief Review of Time-Series Forecasting Approaches
Cybersecurity audit finding counts arrive as discrete, low-volume event counts (`0–8` findings/day) with irregular batch-audit spikes.
* **Naïve & Seasonal-Naïve Baselines:** Essential reference benchmarks; Naïve ($\hat{y}_{t+h} = y_t$) is sensitive to single-day spikes, while Seasonal-Naïve ($\hat{y}_{t+h} = y_{t+h-m}$) captures weekly ($m=7$ daily) or monthly ($m=4$ weekly) audit cycles.
* **ARIMA (`ARIMA(1,0,1)`):** Classical parametric autoregressive moving-average model suited to stationary or mean-reverting count series with short-term autocorrelation.
* **Google TimesFM 3.0 (`google/timesfm-3.0-pytorch`):** Pretrained zero-shot time-series foundation model using patched transformer attention and native quantile outputs ($q_{0.10}$–$q_{0.90}$), requiring no dataset-specific gradient training.

---

## D2 & D3. Data Exploration, Quality Issues & Time-Series Preparation
* **Source:** `cyber_audit.db` (`reports`: 100 rows; `findings`: 1,053 rows; `predictions`: 0 rows).
* **Time Coverage:** `findings.discovery_date` spans `2022-12-09` to `2023-12-25` (382 calendar days, 349 unique dates with findings). `reports.audit_date` spans `2023-01-07` to `2023-12-26` (90 unique dates).
* **Data Quality & Missingness:**
  * **Duplicate rows:** `0` in both `reports` and `findings`.
  * **Nulls in `findings`:** `cve_id` (346), `cvss_base_score` (314), `remediation_date` (540). None of these affect `discovery_date` aggregation.
  * **Missing Calendar Dates:** 33 calendar days have no recorded findings. Reindexing onto a complete daily grid (`D`) and filling missing counts with `0` is justified because `0` represents zero findings logged on that date rather than missing sensor telemetry.
* **Selected Indicators & Aggregation:**
  1. `total_findings` (Daily `D`, 382 observations) — supports 30-day operational forecasting.
  2. `total_findings` (Weekly `W-MON`, 55 observations) — smooths daily sparsity for medium-term planning.
  3. `high_critical_findings` (Weekly `W-MON`, 55 observations) — tracks `High` (297) + `Critical` (100) risk volume.
* **Reproducible Code:** [assignment_pipeline.py](file:///c:/Users/saket/.gemini/antigravity-ide/scratch/cyber-audit-platform/backend/assignment_pipeline.py)

---

## D4. Exploratory Trend Visualizations
Generated in [d4_exploratory_trends.png](file:///c:/Users/saket/.gemini/antigravity-ide/scratch/cyber-audit-platform/docs/plots/d4_exploratory_trends.png).
* **Observations:** Daily findings fluctuate around a mean of ~2.76 findings/day with occasional batch-audit spikes (up to 8 findings/day). Weekly aggregation reduces zero-count sparsity and reveals clearer multi-week audit cycles.

---

## D5 & D6. Forecasting Models & Chronological Evaluation Setup
* **Chronological Split (No Shuffling / No Leakage):**
  * **Daily:** Train = first 352 days; Holdout Test = last 30 days (evaluated at $H \in \{7, 14, 30\}$).
  * **Weekly:** Train = first 43 weeks; Holdout Test = last 12 weeks (evaluated at $H \in \{4, 8, 12\}$).
* **Evaluation Metrics:**
  * **WAPE:** $\text{WAPE} = \frac{\sum_{t=1}^{H} |y_t - \hat{y}_t|}{\sum_{t=1}^{H} |y_t| + \epsilon} \times 100\%$, with $\epsilon = 10^{-8}$. If $\sum |y_t| < \epsilon$, WAPE is `0.0%` when predictions are also zero and `100.0%` otherwise.
  * **MAE:** $\frac{1}{H}\sum_{t=1}^{H} |y_t - \hat{y}_t|$

---

## D7. Empirical Results (WAPE, MAE, RMSE)

### Daily `total_findings`
| Horizon | Model | WAPE (%) | MAE | RMSE |
| :--- | :--- | :---: | :---: | :---: |
| 7d | Naive | 75.00 | 2.143 | 2.478 |
| 7d | Seasonal-Naive | 55.00 | 1.571 | 1.964 |
| 7d | **ARIMA(1,0,1)** | **25.91** | **0.740** | 1.260 |
| 7d | TimesFM-3.0 | 29.25 | 0.836 | **1.243** |
| 14d | Naive | 94.44 | 2.429 | 2.777 |
| 14d | Seasonal-Naive | 55.56 | 1.429 | 1.732 |
| 14d | **ARIMA(1,0,1)** | **39.23** | **1.009** | 1.402 |
| 14d | TimesFM-3.0 | 40.44 | 1.040 | **1.360** |
| 30d | Naive | 183.02 | 3.233 | 3.488 |
| 30d | Seasonal-Naive | 96.23 | 1.700 | 2.090 |
| 30d | ARIMA(1,0,1) | 81.20 | 1.434 | 1.708 |
| 30d | **TimesFM-3.0** | **72.85** | **1.287** | **1.500** |

### Weekly `total_findings`
| Horizon | Model | WAPE (%) | MAE | RMSE |
| :--- | :--- | :---: | :---: | :---: |
| 4w | **ARIMA(1,0,1)** | **38.02** | **6.369** | **7.029** |
| 4w | Seasonal-Naive | 52.24 | 8.750 | 10.259 |
| 4w | TimesFM-3.0 | 54.84 | 9.185 | 9.724 |
| 4w | Naive | 73.13 | 12.250 | 12.580 |
| 8w | **ARIMA(1,0,1)** | **27.20** | **4.794** | **5.908** |
| 8w | TimesFM-3.0 | 36.84 | 6.494 | 7.777 |
| 12w | **ARIMA(1,0,1)** | **37.68** | **5.903** | **7.293** |
| 12w | TimesFM-3.0 | 46.17 | 7.233 | 8.652 |

### Weekly `high_critical_findings`
| Horizon | Model | WAPE (%) | MAE | RMSE |
| :--- | :--- | :---: | :---: | :---: |
| 4w | **ARIMA(1,0,1)** | **17.77** | **1.244** | **1.490** |
| 4w | TimesFM-3.0 | 21.71 | 1.520 | 1.801 |
| 8w | **Seasonal-Naive** | **29.63** | **2.000** | 3.122 |
| 8w | ARIMA(1,0,1) | 30.12 | 2.033 | **2.434** |
| 8w | TimesFM-3.0 | 33.26 | 2.245 | 2.677 |
| 12w | **ARIMA(1,0,1)** | **51.38** | **2.869** | **3.573** |
| 12w | TimesFM-3.0 | 53.85 | 3.007 | 3.645 |

---

## D8. Error Analysis & Limitations
* **Plots:** [d8_forecast_comparison.png](file:///c:/Users/saket/.gemini/antigravity-ide/scratch/cyber-audit-platform/docs/plots/d8_forecast_comparison.png) and [d8_residuals_analysis.png](file:///c:/Users/saket/.gemini/antigravity-ide/scratch/cyber-audit-platform/docs/plots/d8_residuals_analysis.png).
* **Why Errors Occur:**
  1. **Batch-Audit Spikes:** Sudden surges occur when an agency logs multiple findings from a single audit report on one date; neither statistical nor zero-shot models can anticipate unscheduled administrative submissions.
  2. **Low-Count Denominator Sensitivity:** In the 30-day daily holdout, actual daily counts drop near zero, inflating WAPE (`72.85%`–`183.02%`) even when MAE is only `1.29` findings/day.
  3. **Limited History:** With ~1 year of data (382 days / 55 weeks), results should be treated as **proof-of-concept** rather than long-term seasonal guarantees.

---

## D9 & D10. Dashboard Integration & Recommendation
* **Structured Output:** [d9_structured_forecast.json](file:///c:/Users/saket/.gemini/antigravity-ide/scratch/cyber-audit-platform/docs/d9_structured_forecast.json)
* **Recommendation:** Use **Google TimesFM 3.0** for **30-day daily operational forecasting** (lowest 30-day WAPE `72.85%` and MAE `1.287`, plus native quantile uncertainty bands) and **ARIMA(1,0,1)** for **short-horizon (7–14 day) and weekly** reporting.

---

## D11. 5–10 Minute Presentation Outline
1. **Problem & Data (1.5 min):** `cyber_audit.db` structure, 382-day coverage, zero-fill missingness justification.
2. **Methodology (1.5 min):** Chronological splits, Naïve/Seasonal-Naïve baselines, ARIMA(1,0,1), TimesFM 3.0.
3. **Empirical Results (2.5 min):** WAPE/MAE tables across Daily & Weekly horizons; ARIMA vs. TimesFM 3.0 trade-offs.
4. **Error Analysis & Live Demo (2.0 min):** Batch-audit spikes, residual plots, and live dashboard walkthrough.
