import { Fragment, useEffect, useMemo, useState } from 'react';
import { useParams } from 'react-router-dom';
import { motion } from 'framer-motion';
import { anomalyApi, datasetsApi } from '../../api/client';
import {
  AlertTriangle, Activity, Play, Loader2,
  CheckCircle2, Info, Database, ChevronDown, ChevronRight,
  TrendingDown, Zap,
} from 'lucide-react';
import toast from 'react-hot-toast';

interface AnomalyResult {
  method: string;
  total_rows: number;
  anomaly_count: number;
  anomaly_rate_pct: number;
  anomaly_row_indices: number[];
  anomaly_rows: Record<string, unknown>[];
  columns_used: string[];
  anomaly_scores: Record<string, number>;
  feature_contributions: Record<string, Record<string, number>>;
  feature_anomaly_counts: Record<string, number>;
}

const METHODS = [
  { value: 'isolation_forest', label: 'Isolation Forest' },
  { value: 'dbscan', label: 'DBSCAN' },
  { value: 'one_class_svm', label: 'One-Class SVM' },
];

/** Severity label from the relative anomaly score (lower = more anomalous). */
function scoreLabel(score: number | undefined, allScores: number[]): { label: string; color: string } {
  if (score === undefined) return { label: '—', color: 'var(--color-text-muted)' };
  if (allScores.length === 0) return { label: 'Anomaly', color: '#EF4444' };
  const min = Math.min(...allScores);
  const max = Math.max(...allScores);
  if (max === min) return { label: 'Anomaly', color: '#EF4444' };
  const rank = (score - min) / (max - min); // 0 = most anomalous
  if (rank < 0.25) return { label: 'Critical', color: '#DC2626' };
  if (rank < 0.5) return { label: 'High', color: '#EF4444' };
  if (rank < 0.75) return { label: 'Medium', color: '#F59E0B' };
  return { label: 'Low', color: '#10B981' };
}

export default function AnomalyPage() {
  const { id } = useParams<{ id: string }>();
  const projectId = Number(id);

  const [datasets, setDatasets] = useState<any[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<number | null>(null);
  const [method, setMethod] = useState('isolation_forest');
  const [contamination, setContamination] = useState(0.05);
  const [result, setResult] = useState<AnomalyResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [expandedRow, setExpandedRow] = useState<number | null>(null);

  const loadDatasets = async () => {
    if (!projectId) return;
    try {
      setLoading(true);
      const res = await datasetsApi.list(projectId);
      setDatasets(res.data || []);
      if (res.data && res.data.length > 0) {
        const dsId = res.data[0].id;
        setSelectedDatasetId(dsId);
        await runDetection(dsId, method, contamination);
      }
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Failed to load datasets');
    } finally {
      setLoading(false);
    }
  };

  const runDetection = async (dsId: number, m: string, c: number) => {
    try {
      setRunning(true);
      const res = await anomalyApi.detect(dsId, m, c);
      setResult(res.data);
      setExpandedRow(null);
    } catch (err: any) {
      setResult(null);
      toast.error(err.response?.data?.detail || 'Anomaly detection failed');
    } finally {
      setRunning(false);
    }
  };

  useEffect(() => {
    loadDatasets();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projectId]);

  const handleRun = () => {
    if (!selectedDatasetId) {
      toast.error('Please select a dataset first');
      return;
    }
    runDetection(selectedDatasetId, method, contamination);
  };

  const anomalyColumns = result?.anomaly_rows?.length
    ? Object.keys(result.anomaly_rows[0])
    : [];

  // Flatten all anomaly scores for relative severity ranking
  const allScores = useMemo(
    () => (result ? Object.values(result.anomaly_scores) : []),
    [result],
  );

  // Feature anomaly frequency sorted descending (for the bar chart)
  const featureFreqSorted = useMemo(() => {
    if (!result?.feature_anomaly_counts) return [];
    return Object.entries(result.feature_anomaly_counts)
      .filter(([, v]) => v > 0)
      .sort((a, b) => b[1] - a[1]);
  }, [result]);

  const maxFreq = featureFreqSorted[0]?.[1] || 1;

  return (
    <div style={{ width: '100%', paddingBottom: 60 }}>
      {/* Header */}
      <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} style={{ marginBottom: 28 }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 16 }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: '#EF4444', fontSize: '0.8rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.08em', marginBottom: 6 }}>
              <AlertTriangle size={14} /> Anomaly Detection Engine
            </div>
            <h1 className="heading-1" style={{ marginBottom: 4, color: 'var(--color-text-primary)' }}>
              Explainable Outlier Detection
            </h1>
            <p style={{ color: 'var(--color-text-secondary)', fontSize: '0.88rem' }}>
              Detect anomalous records and see exactly which features drive each outlier.
            </p>
          </div>
        </div>
      </motion.div>

      {loading ? (
        <div className="glass-card" style={{ padding: 48, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 14 }}>
          <Loader2 size={32} className="animate-spin" style={{ color: 'var(--color-primary)' }} />
          <span style={{ color: 'var(--color-text-secondary)', fontSize: '0.88rem' }}>Loading datasets…</span>
        </div>
      ) : datasets.length === 0 ? (
        <div className="glass-card" style={{ padding: 48, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 12, textAlign: 'center' }}>
          <Database size={40} style={{ color: 'var(--color-text-muted)' }} />
          <h3 style={{ fontWeight: 800, fontSize: '1.1rem' }}>No datasets available</h3>
          <p style={{ color: 'var(--color-text-secondary)', fontSize: '0.85rem', maxWidth: 420 }}>
            Upload a dataset to this project before running anomaly detection.
          </p>
        </div>
      ) : (
        <>
          {/* Controls */}
          <div className="glass-card" style={{ padding: 24, marginBottom: 24 }}>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 18, alignItems: 'end' }}>
              <div>
                <label style={{ display: 'block', marginBottom: 6, fontSize: '0.78rem', fontWeight: 600, color: 'var(--color-text-secondary)' }}>
                  Dataset
                </label>
                <select className="input" value={selectedDatasetId || ''} onChange={e => setSelectedDatasetId(Number(e.target.value))}>
                  {datasets.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}
                </select>
              </div>

              <div>
                <label style={{ display: 'block', marginBottom: 6, fontSize: '0.78rem', fontWeight: 600, color: 'var(--color-text-secondary)' }}>
                  Detection Method
                </label>
                <select className="input" value={method} onChange={e => setMethod(e.target.value)}>
                  {METHODS.map(m => <option key={m.value} value={m.value}>{m.label}</option>)}
                </select>
              </div>

              <div>
                <label style={{ display: 'block', marginBottom: 6, fontSize: '0.78rem', fontWeight: 600, color: 'var(--color-text-secondary)' }}>
                  Contamination ({(contamination * 100).toFixed(1)}%)
                </label>
                <input
                  type="range" min="0.01" max="0.3" step="0.01" value={contamination}
                  onChange={e => setContamination(Number(e.target.value))}
                  style={{ width: '100%', accentColor: 'var(--color-primary)' }}
                />
              </div>

              <div>
                <button className="btn btn-primary" onClick={handleRun} disabled={running} style={{ width: '100%' }}>
                  {running ? <Loader2 size={16} className="animate-spin" /> : <Play size={16} />}
                  {running ? 'Running…' : 'Run Detection'}
                </button>
              </div>
            </div>
          </div>

          {/* Results */}
          {result && (
            <>
              {/* Stat cards */}
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 18, marginBottom: 24 }}>
                <div className="glass-card" style={{ padding: 20 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: 'var(--color-text-muted)', fontSize: '0.75rem', fontWeight: 700, textTransform: 'uppercase', marginBottom: 8 }}>
                    <Activity size={14} /> Total Records
                  </div>
                  <div style={{ fontSize: '1.8rem', fontWeight: 800, color: 'var(--color-text-primary)' }}>{result.total_rows.toLocaleString()}</div>
                </div>

                <div className="glass-card" style={{ padding: 20 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: '#EF4444', fontSize: '0.75rem', fontWeight: 700, textTransform: 'uppercase', marginBottom: 8 }}>
                    <AlertTriangle size={14} /> Anomalies Detected
                  </div>
                  <div style={{ fontSize: '1.8rem', fontWeight: 800, color: '#EF4444' }}>{result.anomaly_count.toLocaleString()}</div>
                </div>

                <div className="glass-card" style={{ padding: 20 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: 'var(--color-text-muted)', fontSize: '0.75rem', fontWeight: 700, textTransform: 'uppercase', marginBottom: 8 }}>
                    <CheckCircle2 size={14} /> Anomaly Rate
                  </div>
                  <div style={{ fontSize: '1.8rem', fontWeight: 800, color: '#F59E0B' }}>{result.anomaly_rate_pct}%</div>
                </div>

                <div className="glass-card" style={{ padding: 20 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: 'var(--color-text-muted)', fontSize: '0.75rem', fontWeight: 700, textTransform: 'uppercase', marginBottom: 8 }}>
                    <Info size={14} /> Method
                  </div>
                  <div style={{ fontSize: '1.05rem', fontWeight: 800, color: 'var(--color-text-primary)', textTransform: 'capitalize' }}>
                    {result.method.replace(/_/g, ' ')}
                  </div>
                </div>
              </div>

              {/* Feature Anomaly Frequency chart */}
              {featureFreqSorted.length > 0 && (
                <div className="glass-card" style={{ padding: 24, marginBottom: 24 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 4 }}>
                    <TrendingDown size={16} style={{ color: 'var(--color-primary)' }} />
                    <h3 style={{ fontSize: '1rem', fontWeight: 800, color: 'var(--color-text-primary)', margin: 0 }}>
                      Feature Anomaly Frequency
                    </h3>
                  </div>
                  <p style={{ fontSize: '0.78rem', color: 'var(--color-text-muted)', margin: '4px 0 18px 0' }}>
                    Number of outliers each feature contributes to (sorted by impact).
                  </p>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                    {featureFreqSorted.map(([col, count]) => (
                      <div key={col} style={{ display: 'grid', gridTemplateColumns: '160px 1fr 50px', alignItems: 'center', gap: 12 }}>
                        <div style={{ fontSize: '0.8rem', fontWeight: 600, color: 'var(--color-text-secondary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={col}>
                          {col}
                        </div>
                        <div style={{ height: 10, background: 'var(--color-border)', borderRadius: 6, overflow: 'hidden' }}>
                          <div
                            style={{
                              width: `${(count / maxFreq) * 100}%`,
                              height: '100%',
                              background: 'linear-gradient(90deg, #6366F1, #EF4444)',
                              borderRadius: 6,
                              transition: 'width 0.3s ease',
                            }}
                          />
                        </div>
                        <div style={{ fontSize: '0.8rem', fontWeight: 700, color: 'var(--color-text-primary)', textAlign: 'right' }}>
                          {count}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Anomalous records table */}
              <div className="glass-card" style={{ padding: 24 }}>
                <h3 style={{ fontSize: '1rem', fontWeight: 800, color: 'var(--color-text-primary)', marginBottom: 4 }}>
                  Anomalous Records ({result.anomaly_rows.length} shown, ranked by severity)
                </h3>
                <p style={{ fontSize: '0.78rem', color: 'var(--color-text-muted)', marginBottom: 16 }}>
                  Analyzed across {result.columns_used.length} numeric column(s): {result.columns_used.join(', ')}
                  <br />Click a row to see which features make it anomalous.
                </p>

                {result.anomaly_rows.length === 0 ? (
                  <div style={{ textAlign: 'center', padding: '32px 0', color: 'var(--color-text-muted)', fontSize: '0.85rem' }}>
                    No anomalies detected at this contamination level.
                  </div>
                ) : (
                  <div style={{ overflowX: 'auto' }}>
                    <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.78rem' }}>
                      <thead>
                        <tr>
                          <th style={{ textAlign: 'left', padding: '8px 10px', borderBottom: '1px solid var(--color-border)', color: 'var(--color-text-muted)', fontWeight: 700 }}></th>
                          <th style={{ textAlign: 'left', padding: '8px 10px', borderBottom: '1px solid var(--color-border)', color: 'var(--color-text-muted)', fontWeight: 700 }}>#</th>
                          <th style={{ textAlign: 'left', padding: '8px 10px', borderBottom: '1px solid var(--color-border)', color: 'var(--color-text-muted)', fontWeight: 700 }}>Severity</th>
                          <th style={{ textAlign: 'left', padding: '8px 10px', borderBottom: '1px solid var(--color-border)', color: 'var(--color-text-muted)', fontWeight: 700 }}>Score</th>
                          {anomalyColumns.map(col => (
                            <th key={col} style={{ textAlign: 'left', padding: '8px 10px', borderBottom: '1px solid var(--color-border)', color: 'var(--color-text-muted)', fontWeight: 700, whiteSpace: 'nowrap' }}>
                              {col}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {result.anomaly_rows.map((row, i) => {
                          const realIdx = result.anomaly_row_indices[i];
                          const score = result.anomaly_scores[String(realIdx)];
                          const { label, color } = scoreLabel(score, allScores);
                          const contribs = result.feature_contributions[String(realIdx)] || {};
                          const isOpen = expandedRow === i;
                          return (
                            <Fragment key={i}>
                              <tr
                                onClick={() => setExpandedRow(isOpen ? null : i)}
                                style={{ cursor: 'pointer' }}
                              >
                                <td style={{ padding: '8px 10px', borderBottom: '1px solid var(--color-border)', color: 'var(--color-text-muted)' }}>
                                  {isOpen ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
                                </td>
                                <td style={{ padding: '8px 10px', borderBottom: '1px solid var(--color-border)', color: 'var(--color-text-muted)' }}>{i + 1}</td>
                                <td style={{ padding: '8px 10px', borderBottom: '1px solid var(--color-border)', fontWeight: 700, color }}>
                                  {label}
                                </td>
                                <td style={{ padding: '8px 10px', borderBottom: '1px solid var(--color-border)', fontFamily: 'monospace', color: 'var(--color-text-secondary)' }}>
                                  {score !== undefined ? score.toFixed(3) : '—'}
                                </td>
                                {anomalyColumns.map(col => (
                                  <td key={col} style={{ padding: '8px 10px', borderBottom: '1px solid var(--color-border)', color: 'var(--color-text-secondary)', whiteSpace: 'nowrap' }}>
                                    {row[col] === null || row[col] === undefined ? '—' : String(row[col])}
                                  </td>
                                ))}
                              </tr>
                              {isOpen && (
                                <tr>
                                  <td colSpan={anomalyColumns.length + 4} style={{ padding: '12px 16px', background: 'rgba(99,102,241,0.05)', borderBottom: '1px solid var(--color-border)' }}>
                                    <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 10 }}>
                                      <Zap size={14} style={{ color: 'var(--color-primary)' }} />
                                      <span style={{ fontSize: '0.82rem', fontWeight: 700, color: 'var(--color-text-primary)' }}>
                                        Why is this row anomalous? — Top contributing features
                                      </span>
                                    </div>
                                    {Object.keys(contribs).length === 0 ? (
                                      <span style={{ fontSize: '0.8rem', color: 'var(--color-text-muted)' }}>
                                        No dominant feature deviation detected.
                                      </span>
                                    ) : (
                                      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
                                        {Object.entries(contribs).map(([feat, dev]) => (
                                          <span
                                            key={feat}
                                            style={{
                                              display: 'inline-flex',
                                              alignItems: 'center',
                                              gap: 8,
                                              padding: '6px 12px',
                                              borderRadius: 8,
                                              background: 'var(--color-bg-secondary, rgba(255,255,255,0.5))',
                                              border: '1px solid var(--color-border)',
                                              fontSize: '0.78rem',
                                            }}
                                          >
                                            <span style={{ fontWeight: 700, color: 'var(--color-text-primary)' }}>{feat}</span>
                                            <span style={{ color: 'var(--color-text-muted)' }}>dev</span>
                                            <span style={{ fontFamily: 'monospace', fontWeight: 600, color: dev > 2 ? '#EF4444' : dev > 1 ? '#F59E0B' : '#10B981' }}>
                                              {dev.toFixed(2)}σ
                                            </span>
                                          </span>
                                        ))}
                                      </div>
                                    )}
                                  </td>
                                </tr>
                              )}
                            </Fragment>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </>
          )}
        </>
      )}
    </div>
  );
}
