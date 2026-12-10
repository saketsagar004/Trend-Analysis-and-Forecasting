import { useState, useEffect } from 'react';
import axios from 'axios';
import './App.css';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip as RechartsTooltip, Legend, ResponsiveContainer, ComposedChart, Area } from 'recharts';
import { ShieldAlert, TrendingUp, Search, Database, ListFilter, BookOpen, X } from 'lucide-react';

const API_BASE = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000/api';
const DB_VIEWER_URL = import.meta.env.VITE_DB_URL || 'http://127.0.0.1:8080';

function App() {
  const [summary, setSummary] = useState(null);
  const [trends, setTrends] = useState(null);
  const [forecast, setForecast] = useState(null);
  const [forecastMetrics, setForecastMetrics] = useState(null);
  const [forecastLoading, setForecastLoading] = useState(false);
  const [forecastError, setForecastError] = useState('');
  const [showLogicModal, setShowLogicModal] = useState(false);
  
  // Findings Explorer State
  const [findings, setFindings] = useState([]);
  const [findingsTotal, setFindingsTotal] = useState(0);
  const [findingsPage, setFindingsPage] = useState(1);
  const [findingsSeverity, setFindingsSeverity] = useState('All');
  const [findingsTarget, setFindingsTarget] = useState('observed'); // 'observed' vs 'oracle'
  const [findingsSearch, setFindingsSearch] = useState('');
  const [findingsLoading, setFindingsLoading] = useState(false);
  
  const [predictForm, setPredictForm] = useState({
    finding_id: 'FIND_TEST',
    exploitability_score: 5.0,
    impact_score: 5.0,
    remediation_complexity: 5.0,
    asset_criticality: 5.0,
    is_recurring: false
  });
  const [prediction, setPrediction] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    fetchDashboardData();
  }, []);

  useEffect(() => {
    fetchFindings(findingsPage, findingsSeverity, findingsTarget, findingsSearch);
  }, [findingsPage, findingsSeverity, findingsTarget]);

  const fetchFindings = async (page = 1, severity = 'All', target = 'observed', search = '') => {
    try {
      setFindingsLoading(true);
      const res = await axios.get(`${API_BASE}/findings`, {
        params: {
          page,
          limit: 10,
          severity: severity !== 'All' ? severity : undefined,
          filter_target: target,
          search: search.trim() || undefined
        }
      });
      setFindings(res.data.items);
      setFindingsTotal(res.data.total);
    } catch (err) {
      console.error('Failed to fetch findings:', err);
    } finally {
      setFindingsLoading(false);
    }
  };

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    setFindingsPage(1);
    fetchFindings(1, findingsSeverity, findingsTarget, findingsSearch);
  };

  const loadFindingIntoPredictor = (f) => {
    setPredictForm({
      finding_id: f.finding_id,
      exploitability_score: f.exploitability_score,
      impact_score: f.impact_score,
      remediation_complexity: f.remediation_complexity,
      asset_criticality: f.asset_criticality,
      is_recurring: f.is_recurring
    });
    // Scroll smoothly to predictor
    const element = document.getElementById('predictor-section');
    if (element) {
      element.scrollIntoView({ behavior: 'smooth' });
    }
  };

  const fetchForecast = async () => {
    try {
      setForecastLoading(true);
      setForecastError('');
      const castRes = await axios.get(`${API_BASE}/trends/forecast`);
      const intervals = castRes.data.confidence_intervals;
      const dates = castRes.data.forecast_dates || [];
      const forecastData = (castRes.data.forecast_steps || []).map((step, i) => ({
        date: dates[i] || `Forecast ${step}`,
        value: castRes.data.forecast_values[i],
        ci_lower: intervals && intervals[i] ? intervals[i][0] : null,
        ci_upper: intervals && intervals[i] ? intervals[i][1] : null
      }));
      setForecast(forecastData);
      setForecastMetrics(castRes.data.validation_metrics);
    } catch (err) {
      console.error('Failed to fetch forecast:', err);
      setForecast(null);
      setForecastError(err.response?.data?.detail || 'Failed to load forecast data.');
    } finally {
      setForecastLoading(false);
    }
  };

  const fetchDashboardData = async () => {
    try {
      setLoading(true);
      setError('');
      const [sumRes, trRes] = await Promise.all([
        axios.get(`${API_BASE}/reports/summary`),
        axios.get(`${API_BASE}/trends/descriptive`)
      ]);
      setSummary(sumRes.data);
      
      const trendData = trRes.data.dates.map((date, i) => ({
        date,
        total_findings: trRes.data.total_findings[i],
        rolling_3_mean: trRes.data.rolling_3_mean[i]
      }));
      setTrends(trendData);
      
      await fetchForecast();
    } catch (err) {
      console.error(err);
      setError('Failed to fetch dashboard data. Ensure the backend is running.');
    } finally {
      setLoading(false);
    }
  };

  const handlePredict = async (e) => {
    e.preventDefault();
    try {
      const res = await axios.post(`${API_BASE}/severity/predict`, predictForm);
      setPrediction(res.data);
    } catch (err) {
      console.error(err);
      alert('Prediction failed. Check console for details.');
    }
  };

  return (
    <div className="dashboard-container">
      <header className="dashboard-header" style={{display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '1rem'}}>
        <div>
          <h1>Cybersecurity Audit Analytics Platform</h1>
          <p className="subtitle">AI-assisted reporting, quality benchmarking, and continuous monitoring</p>
        </div>
        <div style={{display: 'flex', gap: '0.75rem', flexWrap: 'wrap'}}>
          <button 
            onClick={() => setShowLogicModal(true)}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '0.5rem',
              padding: '0.65rem 1.25rem',
              background: '#475569',
              color: 'white',
              borderRadius: '0.5rem',
              border: 'none',
              fontWeight: 600,
              fontSize: '0.875rem',
              cursor: 'pointer',
              boxShadow: '0 2px 4px rgba(71, 85, 105, 0.25)',
              transition: 'background 0.2s'
            }}
          >
            <BookOpen size={18} /> Underlying Logic & Architecture
          </button>

          <a 
            href={DB_VIEWER_URL} 
            target="_blank" 
            rel="noreferrer"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '0.5rem',
              padding: '0.65rem 1.25rem',
              background: '#0284c7',
              color: 'white',
              borderRadius: '0.5rem',
              textDecoration: 'none',
              fontWeight: 600,
              fontSize: '0.875rem',
              boxShadow: '0 2px 4px rgba(2, 132, 199, 0.25)',
              transition: 'background 0.2s'
            }}
          >
            <Database size={18} /> View Database (sqlite-web)
          </a>
        </div>
      </header>

      {error && <div className="error-banner">{error}</div>}

      <main className="dashboard-main">
        {loading && !summary ? (
          <div className="loading-state">Loading dashboard data...</div>
        ) : (
          <>
            <section className="summary-section">
              <div className="card">
                <h3>Total Reports Processed</h3>
                <div className="metric">{summary?.total_reports || 0}</div>
              </div>
              <div className="card">
                <h3>Avg Report Quality</h3>
                <div className="metric">{(summary?.average_quality_score || 0).toFixed(1)} / 100</div>
              </div>
              <div className="card">
                <h3>Avg Benchmark Score</h3>
                <div className="metric">{(summary?.average_benchmark_score || 0).toFixed(1)} / 100</div>
              </div>
            </section>

            <section className="charts-section">
              <div className="chart-card">
                <h3><TrendingUp size={20} /> Vulnerability Trends (Historical)</h3>
                <div className="chart-wrapper">
                  <ResponsiveContainer width="100%" height={300}>
                    <LineChart data={trends || []}>
                      <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                      <XAxis dataKey="date" tick={{fontSize: 12}} />
                      <YAxis />
                      <RechartsTooltip />
                      <Legend />
                      <Line type="monotone" dataKey="total_findings" name="Daily Findings" stroke="#3b82f6" strokeWidth={2} dot={false} />
                      <Line type="monotone" dataKey="rolling_3_mean" name="3-Day Rolling Mean" stroke="#ef4444" strokeWidth={2} dot={false} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="chart-card">
                <div className="forecast-card-header">
                  <h3><TrendingUp size={20} /> 30-Day Trend Forecaster (Google TimesFM 3.0)</h3>
                  <div style={{display: 'inline-flex', alignItems: 'center', background: '#eff6ff', color: '#1e40af', border: '1px solid #bfdbfe', padding: '4px 10px', borderRadius: '6px', fontSize: '0.78rem', fontWeight: 600}}>
                    🌐 Foundation Model
                  </div>
                </div>

                {forecastMetrics && (
                  <div className="forecast-metrics-pill">
                    <span>Validation (TimesFM 3.0):</span>
                    <span>MAE: <strong>{forecastMetrics.MAE}</strong></span>
                    <span>•</span>
                    <span>RMSE: <strong>{forecastMetrics.RMSE}</strong></span>
                    <span>•</span>
                    <span>sMAPE: <strong>{forecastMetrics.sMAPE}%</strong></span>
                  </div>
                )}

                {forecastError && (
                  <div style={{ color: '#dc2626', fontSize: '0.875rem', marginBottom: '0.5rem' }}>
                    {forecastError}
                  </div>
                )}

                <div className="chart-wrapper">
                  <ResponsiveContainer width="100%" height={280}>
                    <ComposedChart data={forecast || []}>
                      <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                      <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                      <YAxis />
                      <RechartsTooltip />
                      <Legend />
                      <Area type="monotone" dataKey="ci_upper" fill="#cbd5e1" stroke="none" fillOpacity={0.4} />
                      <Area type="monotone" dataKey="ci_lower" fill="#f8fafc" stroke="none" fillOpacity={1} />
                      <Line type="monotone" dataKey="value" name="Predicted Volume" stroke="#10b981" strokeWidth={2} dot={false} />
                    </ComposedChart>
                  </ResponsiveContainer>
                  <p className="chart-note">
                    * Powered by Google TimesFM 3.0 PyTorch Foundation Model with native Transformer attention quantiles (10th to 90th percentile bounds).
                  </p>
                </div>
              </div>
            </section>

            <section id="predictor-section" className="predictor-section">
              <div className="predictor-card">
                <div className="predictor-form-col">
                  <h3><Search size={20}/> Severity & Risk Assessment AI</h3>
                  <form onSubmit={handlePredict} className="predict-form">
                    <div className="form-group">
                      <label>Exploitability Score (1-10)</label>
                      <input type="number" step="0.1" value={predictForm.exploitability_score} onChange={e => setPredictForm({...predictForm, exploitability_score: parseFloat(e.target.value)})} required />
                    </div>
                    <div className="form-group">
                      <label>Impact Score (1-10)</label>
                      <input type="number" step="0.1" value={predictForm.impact_score} onChange={e => setPredictForm({...predictForm, impact_score: parseFloat(e.target.value)})} required />
                    </div>
                    <div className="form-group">
                      <label>Remediation Complexity (1-10)</label>
                      <input type="number" step="0.1" value={predictForm.remediation_complexity} onChange={e => setPredictForm({...predictForm, remediation_complexity: parseFloat(e.target.value)})} required />
                    </div>
                    <div className="form-group">
                      <label>Asset Criticality (1-10)</label>
                      <input type="number" step="0.1" value={predictForm.asset_criticality} onChange={e => setPredictForm({...predictForm, asset_criticality: parseFloat(e.target.value)})} required />
                    </div>
                    <div className="form-checkbox">
                      <label>
                        <input type="checkbox" checked={predictForm.is_recurring} onChange={e => setPredictForm({...predictForm, is_recurring: e.target.checked})} />
                        Is Recurring Finding
                      </label>
                    </div>
                    <button type="submit" className="predict-btn">Assess Risk & Severity</button>
                  </form>
                </div>
                
                <div className="predictor-result-col">
                  {prediction ? (
                    <div className="prediction-results">
                      <h4>Assessment Results</h4>
                      <div className="result-grid">
                        <div className="res-item">
                          <span className="res-label">Predicted Severity:</span>
                          <span className={`res-val severity-${prediction.predicted_severity.toLowerCase()}`}>{prediction.predicted_severity}</span>
                        </div>
                        <div className="res-item">
                          <span className="res-label">AI Confidence:</span>
                          <span className="res-val">{(prediction.confidence_score * 100).toFixed(1)}%</span>
                        </div>
                        <div className="res-item">
                          <span className="res-label">Inherent Risk:</span>
                          <span className={`res-val band-${prediction.inherent_risk_band.toLowerCase()}`}>{prediction.inherent_risk_score.toFixed(1)} ({prediction.inherent_risk_band})</span>
                        </div>
                        <div className="res-item">
                          <span className="res-label">Final Risk:</span>
                          <span className={`res-val band-${prediction.final_risk_band.toLowerCase()}`}>{prediction.final_risk_score.toFixed(1)} ({prediction.final_risk_band})</span>
                        </div>
                      </div>
                      
                      <div className="explainability-box">
                        <h5>Explainability (XGBoost Feature Importances)</h5>
                        <ul>
                          {Object.entries(prediction.explanation).map(([feat, val]) => (
                            <li key={feat}><strong>{feat}:</strong> {val.toFixed(3)} weight</li>
                          ))}
                        </ul>
                      </div>
                      
                      <div className="traceability-footer">
                        <small>Model Version: {prediction.model_version} | Dataset: {prediction.dataset_version}</small><br/>
                        <small>Prediction Time: {new Date(prediction.prediction_timestamp).toLocaleString()}</small>
                        <p className="limitation-note">Note: Powered by XGBoost with class-weighted penalties to prioritize high-risk detection. Always perform manual review on critical findings.</p>
                      </div>
                    </div>
                  ) : (
                    <div className="empty-results">
                      Enter vulnerability features to generate an AI assessment, or click <strong>Test in AI</strong> on any finding below!
                    </div>
                  )}
                </div>
              </div>
            </section>

            {/* Findings Database Explorer Section */}
            <section className="findings-section">
              <div className="findings-card">
                <div className="findings-header">
                  <div>
                    <h3><ListFilter size={20} /> Audit Vulnerability Findings</h3>
                    <p className="findings-subtitle">Showing actual vulnerability records stored in <code>cyber_audit.db</code> ({findingsTotal.toLocaleString()} total findings)</p>
                  </div>
                  
                  <div className="findings-controls">
                    <form onSubmit={handleSearchSubmit} className="findings-search-form">
                      <input 
                        type="text" 
                        placeholder="Search CVE, name, asset..." 
                        value={findingsSearch}
                        onChange={e => setFindingsSearch(e.target.value)}
                        className="findings-search-input"
                      />
                      <button type="submit" className="findings-search-btn">Search</button>
                    </form>

                    <div className="findings-filter">
                      <label>Filter Target:</label>
                      <select 
                        value={findingsTarget} 
                        onChange={e => { setFindingsTarget(e.target.value); setFindingsPage(1); }}
                        className="findings-select"
                        title="Choose whether to filter by what auditors observed or the mathematically computed oracle ground truth"
                      >
                        <option value="observed">Observed (Auditor)</option>
                        <option value="oracle">Real (Oracle Truth)</option>
                      </select>
                    </div>

                    <div className="findings-filter">
                      <label>Severity:</label>
                      <select 
                        value={findingsSeverity} 
                        onChange={e => { setFindingsSeverity(e.target.value); setFindingsPage(1); }}
                        className="findings-select"
                      >
                        <option value="All">All Severities</option>
                        <option value="Critical">Critical</option>
                        <option value="High">High</option>
                        <option value="Medium">Medium</option>
                        <option value="Low">Low</option>
                      </select>
                    </div>
                  </div>
                </div>

                <div className="table-responsive">
                  <table className="findings-table">
                    <thead>
                      <tr>
                        <th>Finding ID</th>
                        <th>Vulnerability Name</th>
                        <th>CVE ID</th>
                        <th>Affected Asset</th>
                        <th>CVSS Base</th>
                        <th>Observed Severity</th>
                        <th>Oracle Truth</th>
                        <th>Discovery Date</th>
                        <th>Action</th>
                      </tr>
                    </thead>
                    <tbody>
                      {findingsLoading ? (
                        <tr>
                          <td colSpan="9" className="table-loading">Loading findings...</td>
                        </tr>
                      ) : findings.length === 0 ? (
                        <tr>
                          <td colSpan="9" className="table-empty">No findings match the current filters.</td>
                        </tr>
                      ) : (
                        findings.map((f) => (
                          <tr key={f.finding_id}>
                            <td className="font-mono">{f.finding_id}</td>
                            <td className="font-semibold">{f.vulnerability_name}</td>
                            <td><span className="cve-tag">{f.cve_id}</span></td>
                            <td>{f.affected_asset}</td>
                            <td><strong>{f.cvss_base_score !== null ? f.cvss_base_score.toFixed(1) : 'N/A'}</strong></td>
                            <td>
                              <span className={`badge severity-${f.severity_label.toLowerCase()}`}>
                                {f.severity_label}
                              </span>
                            </td>
                            <td>
                              <span className={`badge severity-${f.oracle_severity.toLowerCase()}`}>
                                {f.oracle_severity}
                              </span>
                            </td>
                            <td>{f.discovery_date}</td>
                            <td>
                              <button 
                                onClick={() => loadFindingIntoPredictor(f)}
                                className="test-ai-btn"
                                title="Load vulnerability features into Severity & Risk AI"
                              >
                                Test in AI
                              </button>
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>

                <div className="findings-pagination">
                  <span className="pagination-info">
                    Page {findingsPage} of {Math.max(Math.ceil(findingsTotal / 10), 1)} ({findingsTotal} findings)
                  </span>
                  <div className="pagination-buttons">
                    <button 
                      disabled={findingsPage <= 1 || findingsLoading} 
                      onClick={() => setFindingsPage(p => Math.max(p - 1, 1))}
                      className="page-btn"
                    >
                      Previous
                    </button>
                    <button 
                      disabled={findingsPage >= Math.ceil(findingsTotal / 10) || findingsLoading} 
                      onClick={() => setFindingsPage(p => p + 1)}
                      className="page-btn"
                    >
                      Next
                    </button>
                  </div>
                </div>
              </div>
            </section>
          </>
        )}
      </main>

      {/* Underlying Logic Documentation Modal */}
      {showLogicModal && (
        <div className="modal-backdrop" onClick={() => setShowLogicModal(false)}>
          <div className="modal-content" onClick={e => e.stopPropagation()}>
            <div className="modal-header">
              <div style={{display: 'flex', alignItems: 'center', gap: '0.5rem'}}>
                <BookOpen size={22} color="#0284c7" />
                <h2>Underlying Logic & Mathematical Architecture</h2>
              </div>
              <button className="modal-close-btn" onClick={() => setShowLogicModal(false)}>
                <X size={20} />
              </button>
            </div>

            <div className="modal-body">
              <div className="logic-callout">
                All logic, formulas, and machine learning components running behind the UI are fully documented in detail in:
                <br/>
                <code>scratch/cyber-audit-platform/docs/UNDERLYING_LOGIC.md</code>
              </div>

              <section className="logic-block">
                <h3>1. Executive Summary Metrics</h3>
                <ul>
                  <li>
                    <strong>Total Reports Processed:</strong> Ingestion of 100 historical audit reports across 10 government & commercial agencies and 5 sectors.
                  </li>
                  <li>
                    <strong>Average Report Quality Score:</strong> Derived from evidentiary completeness (50%), recommendation actionability (30%), publication timeliness (20%), and penalized by auditor corrections (-2.5 per correction).
                  </li>
                  <li>
                    <strong>Average Benchmark Score:</strong> Average organizational compliance against standard cybersecurity control frameworks (NIST CSF / ISO 27001).
                  </li>
                </ul>
              </section>

              <section className="logic-block">
                <h3>2. Time-Series Trends & Google TimesFM 3.0 Forecaster</h3>
                <ul>
                  <li>
                    <strong>Historical Daily Findings:</strong> Aggregated vulnerability discovery counts over time.
                  </li>
                  <li>
                    <strong>3-Day Rolling Mean:</strong> <code>(Day[t] + Day[t-1] + Day[t-2]) / 3</code> to smooth out short-term fluctuations.
                  </li>
                  <li>
                    <strong>Google TimesFM 3.0 Foundation Model:</strong> Deep learning Transformer model developed by Google Research, pretrained on over 100 billion real-world time-series points. It performs zero-shot context conditioning on historical audit findings to predict future finding arrival rates without task-specific training.
                  </li>
                  <li>
                    <strong>Validation Performance on Dataset:</strong> Walk-forward expanding-window validation produces <strong>MAE: 1.369 findings/day</strong>, <strong>RMSE: 1.738</strong>, and <strong>sMAPE: 50.26%</strong>.
                  </li>
                  <li>
                    <strong>Quantile Uncertainty Bounds:</strong> Derived natively from TimesFM's attention quantiles (10th percentile lower bound to 90th percentile upper bound).
                  </li>
                </ul>
              </section>

              <section className="logic-block">
                <h3>3. Severity & Risk Assessment AI</h3>
                <div className="formula-box">
                  <strong>1. Inherent Risk Formula (from backend RiskCalculator):</strong>
                  <div className="formula-line">
                    <span className="param">Base_Score</span> = (<span className="param">Exploitability</span> × <span className="num">0.4</span>) + (<span className="param">Impact</span> × <span className="num">0.5</span>) + (<span className="param">Remediation_Complexity</span> × <span className="num">-0.1</span>)
                  </div>
                  <div className="formula-line">
                    <span className="param">Inherent_Risk</span> = <span className="param">Base_Score</span> × (<span className="param">Asset_Criticality</span> / <span className="num">5.0</span>) × <span className="num">1.5</span> × <span className="num">1.2</span>
                  </div>
                  <div className="formula-line">
                    <span className="op">If is_recurring:</span> <span className="param">Inherent_Risk</span> += <span className="num">2.0</span>  |  <span className="op">Clamped:</span> max(0, min(score, 100))
                  </div>
                  <span className="formula-bands">Bands: Low (&lt; 40) | Medium (40 – 69.9) | High (≥ 70)</span>
                </div>

                <div className="formula-box">
                  <strong>2. Final Risk Adjustment:</strong>
                  <div className="formula-line">
                    <span className="param">Final_Risk_Score</span> = min(100, <span className="param">Inherent_Risk</span> × <span className="param">Severity_Multiplier</span>)
                  </div>
                  <div className="formula-line">
                    <span className="param">Severity Multipliers:</span> Critical (<span className="num">1.5×</span>) | High (<span className="num">1.2×</span>) | Medium (<span className="num">1.0×</span>) | Low (<span className="num">0.8×</span>)
                  </div>
                  <span className="formula-bands">Bands: Low (&lt; 45) | Medium (45 – 74.9) | High (≥ 75)</span>
                </div>

                <div style={{marginTop: '0.85rem'}}>
                  <strong>XGBoost Model Architecture & Recall Optimization:</strong>
                  <ul>
                    <li>Model: <code>XGBClassifier(n_estimators=150, learning_rate=0.05, max_depth=4)</code></li>
                    <li>Leakage-Free Features: Only <code>exploitability_score</code>, <code>impact_score</code>, <code>remediation_complexity</code> are used. <em>Asset Criticality is intentionally excluded from ML training to prevent target leakage.</em></li>
                    <li><strong>20x Critical Class Weight Penalty:</strong> Applied during training to penalize false negatives on severe vulnerabilities and maximize critical sensitivity.</li>
                    <li><strong>Explainability Weights:</strong> Extracted directly from XGBoost tree split gain importances (Impact: ~45.7%, Exploitability: ~36.2%, Remediation: ~18.1%).</li>
                  </ul>
                </div>
              </section>

              <section className="logic-block">
                <h3>4. Observed Severity vs. Real Oracle Ground Truth</h3>
                <table className="mini-logic-table">
                  <thead>
                    <tr>
                      <th>Dimension</th>
                      <th>Observed Severity</th>
                      <th>Real Oracle Truth</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr>
                      <td><strong>Origin</strong></td>
                      <td>Human auditor field annotations</td>
                      <td>Mathematical CVSS vectors</td>
                    </tr>
                    <tr>
                      <td><strong>Characteristic</strong></td>
                      <td>Subjective & noisy (114 audit errors)</td>
                      <td>Deterministic ground truth</td>
                    </tr>
                    <tr>
                      <td><strong>Critical Count</strong></td>
                      <td>100 findings</td>
                      <td>66 true findings</td>
                    </tr>
                  </tbody>
                </table>
              </section>

              <section className="logic-block">
                <h3>5. Governance & Vulnerability Attributes: CVSS Base & Recurring Findings</h3>
                <ul>
                  <li>
                    <strong>CVSS Base Score (Industry Standard 0.0 – 10.0):</strong>
                    Quantifies the intrinsic technical severity of known vulnerabilities from NIST NVD / CVE records (Low: 0.1–3.9, Medium: 4.0–6.9, High: 7.0–8.9, Critical: 9.0–10.0).
                    <br/>
                    <em>Database Distribution:</em> <strong>739 findings</strong> have published scores (average: 5.59). <strong>314 findings show N/A</strong>, representing internal misconfigurations, proprietary application flaws, or zero-days without a public CVE.
                  </li>
                  <li style={{marginTop: '0.6rem'}}>
                    <strong>Recurring Findings (<code>is_recurring</code>):</strong>
                    Indicates vulnerabilities discovered in a previous audit cycle that the organization failed to remediate (repeat audit deficiency).
                    <br/>
                    <em>Database Distribution:</em> Exactly <strong>172 findings (~16.3%)</strong> are recurring (vs 881 non-recurring).
                    <br/>
                    <em>Risk Impact:</em> Injects an immediate <strong>+2.0 point penalty</strong> directly into Inherent Risk (<code>risk_score += 2.0</code>) because prolonged exposure escalates operational risk.
                  </li>
                  <li style={{marginTop: '0.6rem'}}>
                    <strong>CVSS Base vs. Platform Risk Distinction:</strong>
                    CVSS Base is universal and static in a vacuum. The Platform's Inherent and Final Risk scores are organization-aware, dynamically scaling with <code>Asset Criticality</code> (1–10) and audit governance history (<code>is_recurring</code>).
                  </li>
                </ul>
              </section>
            </div>

            <div className="modal-footer">
              <button className="page-btn" onClick={() => setShowLogicModal(false)}>Close</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;
