import { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import Plot from '../../components/common/SafePlot';
import { healthApi, datasetsApi } from '../../api/client';
import {
  Shield, CheckCircle2, AlertTriangle, AlertCircle, RefreshCw,
  Sparkles, Layers, ArrowRight, Download, Info, Loader2
} from 'lucide-react';
import toast from 'react-hot-toast';

interface HealthData {
  overall_score: number;
  completeness: number;
  accuracy: number;
  consistency: number;
  uniqueness: number;
  validity: number;
  bias_risk: number;
  privacy_risk: number;
  grade: string;
  suggestions: string[];
  critical_issues: string[];
  missing_pct?: number;
  duplicate_rows?: number;
}

export default function DataHealthPage() {
  const { id } = useParams<{ id: string }>();
  const [datasets, setDatasets] = useState<any[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<number | null>(null);
  const [healthData, setHealthData] = useState<HealthData | null>(null);
  const [loading, setLoading] = useState(true);

  const fetchProjectDatasets = async () => {
    if (!id) return;
    try {
      setLoading(true);
      const dsRes = await datasetsApi.list(Number(id));
      setDatasets(dsRes.data);
      if (dsRes.data && dsRes.data.length > 0) {
        const firstDsId = dsRes.data[0].id;
        setSelectedDatasetId(firstDsId);
        await fetchHealthScore(firstDsId);
      } else {
        setLoading(false);
      }
    } catch (err: any) {
      console.error(err);
      setLoading(false);
    }
  };

  const fetchHealthScore = async (dsId: number) => {
    try {
      setLoading(true);
      const res = await healthApi.score(dsId);
      setHealthData(res.data);
    } catch (err: any) {
      console.error(err);
      toast.error('Failed to compute data health score');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchProjectDatasets();
  }, [id]);

  const handleDatasetChange = async (dsId: number) => {
    setSelectedDatasetId(dsId);
    await fetchHealthScore(dsId);
  };

  const handleReaudit = async () => {
    if (selectedDatasetId) {
      await fetchHealthScore(selectedDatasetId);
      toast.success('Data Health re-audit completed! 🛡️');
    }
  };

  const overallScore = healthData?.overall_score || 0;

  const dimensions = healthData ? [
    { label: 'Completeness', score: healthData.completeness, status: healthData.completeness > 90 ? 'Optimal' : 'Needs Review', desc: `${(100 - healthData.completeness).toFixed(1)}% missing values detected.` },
    { label: 'Accuracy', score: healthData.accuracy, status: healthData.accuracy > 90 ? 'High' : 'Fair', desc: 'Numeric range and statistical outlier conformance.' },
    { label: 'Consistency', score: healthData.consistency, status: healthData.consistency > 90 ? 'Good' : 'Medium', desc: 'Column formatting and capitalization uniformity.' },
    { label: 'Uniqueness', score: healthData.uniqueness, status: healthData.uniqueness > 90 ? 'Optimal' : 'Duplicates Found', desc: `${healthData.duplicate_rows || 0} duplicate rows detected.` },
    { label: 'Validity', score: healthData.validity, status: healthData.validity > 90 ? 'High' : 'Fair', desc: 'Datatype matching and regex pattern validation.' },
  ] : [];

  return (
    <div style={{ width: '100%', paddingBottom: 60 }}>
      {/* Header */}
      <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} style={{ marginBottom: 28 }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 16 }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: 'var(--color-success)', fontSize: '0.8rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.08em', marginBottom: 6 }}>
              <Shield size={14} /> 6-Dimensional Quality Audit
            </div>
            <h1 className="heading-1" style={{ marginBottom: 4, color: 'var(--color-text-primary)' }}>
              Data Health & Integrity Radar
            </h1>
            <p style={{ color: 'var(--color-text-secondary)', fontSize: '0.88rem' }}>
              Automated data quality scoring, anomaly detection, missing value audit & cleansing recommendations
            </p>
          </div>

          <div style={{ display: 'flex', gap: 12, alignItems: 'center', flexWrap: 'wrap' }}>
            {datasets.length > 0 && (
              <select className="input" value={selectedDatasetId || ''} onChange={e => handleDatasetChange(Number(e.target.value))} style={{ width: 200 }}>
                {datasets.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}
              </select>
            )}
            <button className="btn btn-secondary" onClick={handleReaudit} disabled={loading}>
              <RefreshCw size={16} className={loading ? 'animate-spin' : ''} /> Re-Audit Dataset
            </button>
          </div>
        </div>
      </motion.div>

      {loading ? (
        <div style={{ padding: 60, textAlign: 'center', color: 'var(--color-text-muted)' }}>
          <Loader2 className="animate-spin" size={32} style={{ margin: '0 auto 12px' }} />
          Computing 6-dimensional data health score...
        </div>
      ) : healthData ? (
        <>
          {/* Health Score Overview Cards Grid */}
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: 24, marginBottom: 36 }}>
            {/* Left: Circular Health Score Gauge */}
            <div className="glass-panel" style={{ padding: 32, textAlign: 'center', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center' }}>
              <div style={{ position: 'relative', width: 160, height: 160, marginBottom: 20 }}>
                <svg width="160" height="160" viewBox="0 0 160 160">
                  <circle cx="80" cy="80" r="68" stroke="var(--color-surface-3)" strokeWidth="12" fill="none" />
                  <circle
                    cx="80" cy="80" r="68"
                    stroke="url(#healthGradient)"
                    strokeWidth="12" fill="none"
                    strokeDasharray="427"
                    strokeDashoffset={427 - (427 * overallScore) / 100}
                    strokeLinecap="round"
                    style={{ transition: 'stroke-dashoffset 1s ease-out', transform: 'rotate(-90deg)', transformOrigin: '50% 50%' }}
                  />
                  <defs>
                    <linearGradient id="healthGradient" x1="0%" y1="0%" x2="100%" y2="100%">
                      <stop offset="0%" stopColor="#10B981" />
                      <stop offset="100%" stopColor="#38BDF8" />
                    </linearGradient>
                  </defs>
                </svg>
                <div style={{ position: 'absolute', inset: 0, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center' }}>
                  <div style={{ fontSize: '2.4rem', fontWeight: 900, color: 'var(--color-text-primary)' }}>{overallScore}%</div>
                  <div style={{ fontSize: '0.7rem', color: '#10B981', fontWeight: 800, textTransform: 'uppercase' }}>Grade {healthData.grade} Quality</div>
                </div>
              </div>

              <h3 style={{ fontSize: '1.1rem', fontWeight: 800, color: 'var(--color-text-primary)', marginBottom: 4 }}>
                {overallScore >= 90 ? 'Optimal Data Quality' : overallScore >= 75 ? 'Good Quality' : 'Needs Cleansing'}
              </h3>
              <p style={{ fontSize: '0.8rem', color: 'var(--color-text-secondary)', maxWidth: 260 }}>
                Calculated across 6 quality dimensions from real dataset records.
              </p>
            </div>

            {/* Right: 5 Quality Dimensions Grid */}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(220px, 1fr))', gap: 14 }}>
              {dimensions.map((dim, idx) => (
                <div key={idx} className="glass-card" style={{ padding: 18 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
                    <span style={{ fontSize: '0.82rem', fontWeight: 800, color: 'var(--color-text-primary)' }}>{dim.label}</span>
                    <span className={`badge ${dim.score >= 90 ? 'badge-success' : dim.score >= 70 ? 'badge-warning' : 'badge-danger'}`} style={{ fontSize: '0.62rem' }}>{dim.score}%</span>
                  </div>
                  <div className="health-bar" style={{ marginBottom: 10 }}>
                    <div className="health-bar-fill good" style={{ width: `${dim.score}%` }} />
                  </div>
                  <p style={{ fontSize: '0.74rem', color: 'var(--color-text-muted)', lineHeight: 1.5 }}>{dim.desc}</p>
                </div>
              ))}
            </div>
          </div>

          {/* 5-Dimension Quality Radar Chart */}
          <div className="glass-card" style={{ padding: 24, marginBottom: 32 }}>
            <h3 style={{ fontSize: '1.05rem', fontWeight: 800, color: 'var(--color-text-primary)', marginBottom: 16, display: 'flex', alignItems: 'center', gap: 8 }}>
              <Shield size={18} color="#10B981" /> 5-Dimension Data Quality Radar Plot
            </h3>
            <div style={{ height: 320 }}>
              <Plot
                data={[{
                  type: 'scatterpolar',
                  r: [
                    healthData.completeness,
                    healthData.accuracy,
                    healthData.consistency,
                    healthData.uniqueness,
                    healthData.validity,
                    healthData.completeness,
                  ],
                  theta: ['Completeness', 'Accuracy', 'Consistency', 'Uniqueness', 'Validity', 'Completeness'],
                  fill: 'toself',
                  fillcolor: 'rgba(16,185,129,0.25)',
                  line: { color: '#10B981', width: 3 },
                  marker: { size: 8, color: '#10B981' },
                }]}
                layout={{
                  autosize: true,
                  polar: {
                    radialaxis: { visible: true, range: [0, 100], color: '#64748B' },
                    angularaxis: { color: '#1E293B', font: { size: 12, family: 'Inter', weight: 700 } },
                    bgcolor: 'transparent',
                  },
                  paper_bgcolor: 'transparent',
                  plot_bgcolor: 'transparent',
                  margin: { t: 30, b: 30, l: 60, r: 60 },
                  font: { family: 'Inter', color: '#374151' },
                }}
                useResizeHandler style={{ width: '100%', height: '100%' }} config={{ displayModeBar: false }}
              />
            </div>
          </div>

          {/* AI Cleansing Recommendations */}
          <div className="glass-card" style={{ padding: 24 }}>
            <h3 style={{ fontSize: '1.05rem', fontWeight: 800, color: 'var(--color-text-primary)', marginBottom: 16, display: 'flex', alignItems: 'center', gap: 8 }}>
              <Sparkles size={18} color="#8B5CF6" /> Automated Cleansing Suggestions ({healthData.suggestions?.length || 0})
            </h3>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              {(healthData.suggestions || []).map((sug, idx) => (
                <div key={idx} style={{ padding: 14, background: 'var(--color-surface-2)', borderRadius: 10, border: '1px solid var(--color-border)', display: 'flex', alignItems: 'center', gap: 12 }}>
                  <CheckCircle2 size={18} color="#10B981" />
                  <span style={{ fontSize: '0.85rem', color: 'var(--color-text-primary)' }}>{sug}</span>
                </div>
              ))}
            </div>
          </div>
        </>
      ) : (
        <div className="glass-card" style={{ padding: 50, textAlign: 'center' }}>
          <AlertCircle size={40} style={{ color: 'var(--color-text-muted)', margin: '0 auto 12px' }} />
          <h3 style={{ fontSize: '1.1rem', color: 'var(--color-text-primary)', fontWeight: 800 }}>No Datasets Uploaded</h3>
          <p style={{ fontSize: '0.86rem', color: 'var(--color-text-secondary)' }}>Upload a dataset to run 6-dimensional health quality audit.</p>
        </div>
      )}
    </div>
  );
}
