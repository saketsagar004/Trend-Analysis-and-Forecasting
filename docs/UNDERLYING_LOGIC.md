# Cybersecurity Audit Analytics Platform — Underlying Logic & Architecture

This document provides a comprehensive technical breakdown of every metric, machine learning model, statistical algorithm, and mathematical formula displayed on the Cybersecurity Audit Analytics Platform UI.

---

## 1. Executive Summary Metrics

At the top of the dashboard, three key aggregated metrics are displayed:

### 1.1 Total Reports Processed
* **Source:** SQL query `SELECT COUNT(*) FROM reports;`
* **Current Value:** `100` reports.
* **Underlying Logic:** Represents the number of distinct organizational cybersecurity audit reports ingested across different government and commercial agencies (Agencies 1 through 10) and sectors (Healthcare, Energy, Finance, Government, Education).

### 1.2 Average Report Quality Score
* **Source Column:** `reports.report_quality_score`
* **Formula:**
  $$\text{Avg Quality Score} = \frac{1}{N} \sum_{i=1}^{N} Q_i$$
  where $Q_i \in [0, 100]$ is the synthetic audit report quality score derived from:
  - Completeness of evidentiary references (`evidence_quality_score` $\times 0.5$)
  - Actionability of remediation guidance (`recommendation_quality_score` $\times 0.3$)
  - Timeliness of report publication (`timeliness_score` $\times 0.2$)
  - Penalized by the number of subsequent auditor corrections (`correction_count` $\times -2.5$)
* **Current Value:** `75.3 / 100`

### 1.3 Average Benchmark Score
* **Source Column:** `reports.benchmark_score`
* **Formula:**
  $$\text{Avg Benchmark Score} = \frac{1}{N} \sum_{i=1}^{N} B_i$$
  where $B_i \in [0, 100]$ represents compliance against baseline cybersecurity control frameworks (e.g., NIST CSF, ISO 27001, CIS Controls).
* **Current Value:** `79.9 / 100`

---

## 2. Time-Series Trends & Google TimesFM 3.0 Forecaster

### 2.1 Historical Vulnerability Trends
* **Data Aggregation:** Findings are grouped by their discovery date:
  $$Y_t = \sum_{j \in \text{Findings}} \mathbb{I}(\text{discovery\_date}_j = t)$$
* **3-Day Rolling Mean:** Smooths short-term daily volatility and audit batch spikes:
  $$\text{Rolling\_3}_t = \frac{Y_t + Y_{t-1} + Y_{t-2}}{3}$$
* **Period-over-Period (PoP) Growth Rate:**
  $$\text{Growth Rate}_t = \frac{Y_t - Y_{t-1}}{Y_{t-1} + \epsilon}$$

### 2.2 Google TimesFM 3.0 Architecture
The platform utilizes **Google TimesFM 3.0** (`TimesFM3Forecaster` with PyTorch weights), a zero-shot foundation model developed by Google Research pretrained on over 100 billion real-world time-series observations.

#### Empirical Evaluation on `cyber_audit.db`:
* **Validation Methodology:** Walk-Forward / Expanding-Window cross-validation across 3 historical temporal splits.
* **Mean Absolute Error (MAE):** `1.369 findings/day` (on average, forecasts deviate by $\approx 1.3$ findings from the ground truth count).
* **Root Mean Squared Error (RMSE):** `1.738`
* **Symmetric Mean Absolute Percentage Error (sMAPE):** `50.26%` (standard for low-count discrete event data where daily arrivals range between 0 and 3 findings).

#### Mathematical Formulation:
1. **Transformer Context Conditioning:**
   Given historical finding counts $\mathbf{y}_{1:t}$, TimesFM applies patchified multi-head self-attention:
   $$\hat{Y}_{t+1:t+H} = \text{TimesFM3}(\mathbf{y}_{1:t})$$
2. **Quantile Uncertainty Bounds:**
   Uncertainty bands are obtained directly from the model's native attention quantiles:
   - **Lower Bound:** 10th percentile quantile ($q_{0.10}$)
   - **Upper Bound:** 90th percentile quantile ($q_{0.90}$)

---

## 3. Severity & Risk Assessment AI

The AI module computes two distinct risk tiers: **Inherent Risk** (before classification) and **Final Risk** (adjusted by the ML-predicted severity).

```mermaid
flowchart LR
    A[Vulnerability Inputs<br/>Exploitability, Impact, Remediation] --> B[XGBoost Classifier]
    A --> C[Inherent Risk Formula]
    D[Asset Criticality & Recurring Flag] --> C
    B -->|Predicted Severity| E[Final Risk Adjustment]
    C -->|Inherent Score| E
    E --> F[Final Risk Score & Band]
```

### 3.1 Inherent Risk Calculation
Inherent risk measures the raw operational threat posed by the vulnerability before any machine learning adjustment, computed exactly as implemented in `backend/ml_models/risk_calculator.py`:

$$\text{Base Score} = (0.40 \times \text{Exploitability}) + (0.50 \times \text{Impact}) + (-0.10 \times \text{Remediation Complexity})$$

$$\text{Risk Score} = \text{Base Score} \times \left(\frac{\text{Asset Criticality}}{5.0}\right) \times 1.5 \times 1.2$$

$$\text{If is\_recurring is True: } \text{Risk Score} = \text{Risk Score} + 2.0$$

$$\mathbf{\text{Inherent Risk Score}} = \max(0, \min(100, \text{Risk Score}))$$

#### Inherent Risk Categorization Bands:
| Score Range | Inherent Risk Band |
| :--- | :--- |
| $[0.0, 40.0)$ | **Low** |
| $[40.0, 70.0)$ | **Medium** |
| $[70.0, 100.0]$ | **High** |

---

### 3.2 Machine Learning Severity Prediction (XGBoost v1.1.0)
* **Model Architecture:** Extreme Gradient Boosting (`XGBClassifier`)
  - Trees (`n_estimators`): 150
  - Learning Rate (`learning_rate`): 0.05
  - Max Tree Depth (`max_depth`): 4
  - Objective: `multi:softprob` (`eval_metric='mlogloss'`)
* **Feature Matrix (Strictly Leakage-Free):**
  Only 3 input technical attributes are fed into the model:
  1. `exploitability_score` (Range: 1.0 – 10.0)
  2. `impact_score` (Range: 1.0 – 10.0)
  3. `remediation_complexity` (Range: 1.0 – 10.0)
  *(Notice: `asset_criticality` is intentionally excluded from ML training to prevent target leakage, because criticality is an organizational asset attribute, not a vulnerability attribute).*
* **Critical Class Weight Penalty (20x):**
  $$\text{Sample Weight}_i = \begin{cases} 20.0 & \text{if } y_i = \text{'Critical'} \\ 1.0 & \text{otherwise} \end{cases}$$
  This heavy penalty ensures the model prioritizes identifying severe threats and significantly boosts recall on critical vulnerabilities. As with all automated audit tools, manual validation is recommended for all critical findings.

### 3.3 Explainability (Feature Importances)
The relative contribution weights shown in the UI are extracted directly from the trained XGBoost tree split gain importances:
$$\text{Weight}_f = \frac{\text{Gain}_f}{\sum_{k} \text{Gain}_k}$$
Typically:
- `impact_score`: $\sim 45.7\%$ weight
- `exploitability_score`: $\sim 36.2\%$ weight
- `remediation_complexity`: $\sim 18.1\%$ weight

---

### 3.4 Final Risk Calculation
The final risk score combines the inherent risk with the AI's predicted severity tier:

$$\mathbf{\text{Final Risk Score}} = \max(0, \min(100, \text{Inherent Risk Score} \times \text{Severity Multiplier}))$$

Where $\text{Severity Multiplier}$ is defined in code as:
$$\text{Severity Multiplier} = \begin{cases}
0.8 & \text{if Predicted Severity} = \text{Low} \\
1.0 & \text{if Predicted Severity} = \text{Medium} \\
1.2 & \text{if Predicted Severity} = \text{High} \\
1.5 & \text{if Predicted Severity} = \text{Critical}
\end{cases}$$

#### Final Risk Categorization Bands:
| Score Range | Final Risk Band |
| :--- | :--- |
| $[0.0, 45.0)$ | **Low** |
| $[45.0, 75.0)$ | **Medium** |
| $[75.0, 100.0]$ | **High** |

---

## 4. Observed Severity vs. Real Oracle Ground Truth

The platform distinguishes between two different severity labels stored in `cyber_audit.db`:

| Aspect | Observed Severity (`severity_label`) | Oracle Severity (`oracle_severity`) |
| :--- | :--- | :--- |
| **Origin** | Recorded by human security auditors in field reports | Programmatic mathematical ground truth |
| **Nature** | Contains human variance, fatigue, and inconsistency (114 audit inconsistencies detected) | Purely deterministic based on CVSS scoring standards |
| **Purpose** | Demonstrates real-world noisy auditor behavior | Serves as absolute evaluation ground-truth benchmark |
| **Database Count** | 100 Critical, 297 High, 416 Medium, 240 Low | 66 Critical, 303 High, 428 Medium, 256 Low |

---

## 5. Governance & Vulnerability Attributes: CVSS Base Score & Recurring Findings

### 5.1 CVSS Base Score (`cvss_base_score`)
* **Standard:** Common Vulnerability Scoring System (FIRST / NIST NVD v3.x standard, scale $0.0$ to $10.0$).
* **Severity Tiers:**
  - Low: $0.1 - 3.9$
  - Medium: $4.0 - 6.9$
  - High: $7.0 - 8.9$
  - Critical: $9.0 - 10.0$
* **Dataset Characteristics (`cyber_audit.db`):**
  - **739 findings** contain a valid published CVSS Base score (Mean: $5.59$, Std: $2.61$, Range: $1.00 - 9.97$).
  - **314 findings show `N/A` (Missing CVSS):** In real-world enterprise cybersecurity audits, 20% to 30% of findings stem from internal security misconfigurations, policy violations, proprietary code bugs, or zero-days that do not have an assigned public CVE ID or official NVD CVSS score.
* **Why Excluded from ML Training:** Because 30% of real audit findings lack public CVSS scores, the machine learning model strictly uses fundamental technical primitives (`exploitability_score`, `impact_score`, `remediation_complexity`) which are available for 100% of findings.

### 5.2 Recurring Findings (`is_recurring`)
* **Definition:** A vulnerability or compliance deficiency identified in the current audit that was previously flagged in an earlier audit cycle and never remediated (repeat finding).
* **Dataset Distribution:** Exactly **172 findings (~16.3%)** are recurring, while **881 findings (~83.7%)** are first-time discoveries.
* **Operational & Risk Penalty:**
  In `RiskCalculator`, recurring findings incur an immediate **$+2.0$ point penalty** to Inherent Risk:
  $$\text{If is\_recurring is True: } \text{Inherent Risk} = \text{Inherent Risk} + 2.0$$
  This directly elevates the final operational risk because prolonged vulnerability lifecycles give threat actors an ongoing window of exploitation and indicate organizational remediation failure.

### 5.3 CVSS Base Score vs. Platform Inherent/Final Risk Score Comparison
| Attribute | CVSS Base Score | Platform Inherent / Final Risk |
| :--- | :--- | :--- |
| **Context** | Universal & static in isolation | Organization- and environment-specific |
| **Asset Criticality** | Ignored (treats a dev sandbox and core bank database identically) | Directly scaled by `asset_criticality` (1.0 to 10.0) |
| **Governance History** | Ignored | Penalized via `is_recurring` (+2.0 points) |
| **Coverage** | Missing for internal findings (70% coverage) | Calculated for 100% of audit findings |

---

## 6. Audit Vulnerability Findings Table

* **Database Table:** `findings` in `cyber_audit.db` (1,053 records).
* **Live Query API:** `GET /api/findings`
* **Filter Capabilities:**
  - **Filter Target:** `observed` (Auditor label) vs. `oracle` (Real ground truth)
  - **Severity Filter:** `All`, `Critical`, `High`, `Medium`, `Low`
  - **Full-Text ILIKE Search:** Searches across `finding_id`, `vulnerability_name`, `affected_asset`, and `cve_id`.
  - **Pagination:** 10 records per page, server-side offset.
* **"Test in AI" Interactivity:** Copies the row's `exploitability_score`, `impact_score`, `remediation_complexity`, `asset_criticality`, and `is_recurring` into the assessment form to evaluate the ML model's inference live.