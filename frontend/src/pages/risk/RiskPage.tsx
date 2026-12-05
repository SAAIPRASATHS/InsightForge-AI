import { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { motion } from 'framer-motion';
import Plot from '../../components/common/SafePlot';
import { riskApi } from '../../api/client';
import { Shield, AlertTriangle, CheckCircle2, RefreshCw, Activity, Loader2 } from 'lucide-react';
import toast from 'react-hot-toast';

interface RiskCategory {
  score: number;
  level: string;
  indicators: string[];
}

interface RiskAssessment {
  fraud_risk?: RiskCategory;
  revenue_risk?: RiskCategory;
  churn_risk?: RiskCategory;
  operational_risk?: RiskCategory;
  overall_risk_score?: number;
  executive_summary?: string;
}

export default function RiskPage() {
  const { id } = useParams<{ id: string }>();
  const [assessment, setAssessment] = useState<RiskAssessment | null>(null);
  const [loading, setLoading] = useState(true);

  const fetchRiskData = async () => {
    if (!id) return;
    try {
      setLoading(true);
      const res = await riskApi.assess(Number(id));
      setAssessment(res.data);
    } catch (err: any) {
      console.error(err);
      toast.error('Failed to load risk assessment');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchRiskData();
  }, [id]);

  const riskCategories = assessment ? [
    { title: 'Fraud Risk Exposure', data: assessment.fraud_risk, icon: '🛡️' },
    { title: 'Revenue Vulnerability Risk', data: assessment.revenue_risk, icon: '📉' },
    { title: 'Customer Churn Risk', data: assessment.churn_risk, icon: '👥' },
    { title: 'Operational Risk Vector', data: assessment.operational_risk, icon: '⚙️' },
  ].filter(c => c.data !== undefined) : [];

  return (
    <div style={{ width: '100%', paddingBottom: 60 }}>
      {/* Header */}
      <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} style={{ marginBottom: 28 }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 16 }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: '#EF4444', fontSize: '0.8rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.08em', marginBottom: 6 }}>
              <Shield size={14} /> Enterprise Risk Radar
            </div>
            <h1 className="heading-1" style={{ marginBottom: 4, color: 'var(--color-text-primary)' }}>
              Risk Matrix & Mitigation Engine
            </h1>
            <p style={{ color: 'var(--color-text-secondary)', fontSize: '0.88rem' }}>
              Continuous AI evaluation of financial, operational, fraud, and customer retention vulnerability vectors.
            </p>
          </div>

          <button className="btn btn-secondary" onClick={fetchRiskData} disabled={loading}>
            {loading ? <Loader2 size={16} className="animate-spin" /> : <RefreshCw size={16} />} Re-assess Risk
          </button>
        </div>
      </motion.div>

      {/* Overall Score Summary Banner */}
      {assessment && assessment.overall_risk_score !== undefined && (
        <div className="glass-panel" style={{
          padding: 28, marginBottom: 32,
          background: 'linear-gradient(135deg, rgba(239,68,68,0.12) 0%, rgba(224,231,255,1) 100%)',
          border: '1px solid rgba(239,68,68,0.3)',
          display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 20
        }}>
          <div>
            <div style={{ fontSize: '0.75rem', fontWeight: 800, color: '#EF4444', textTransform: 'uppercase', marginBottom: 4 }}>
              COMPREHENSIVE PROJECT RISK INDEX
            </div>
            <h2 style={{ fontSize: '2rem', fontWeight: 900, color: 'var(--color-text-primary)', marginBottom: 4 }}>
              Overall Risk Score: {assessment.overall_risk_score}/100
            </h2>
            <div style={{ fontSize: '0.88rem', color: 'var(--color-text-secondary)' }}>
              {assessment.executive_summary || 'Overall risk assessment computed from project datasets and AI insights.'}
            </div>
          </div>

          <span className={`badge ${assessment.overall_risk_score > 60 ? 'badge-danger' : assessment.overall_risk_score > 30 ? 'badge-warning' : 'badge-success'}`} style={{ fontSize: '1rem', padding: '8px 16px' }}>
            {assessment.overall_risk_score > 60 ? 'HIGH RISK' : assessment.overall_risk_score > 30 ? 'MEDIUM RISK' : 'LOW RISK'}
          </span>
        </div>
      )}

      {/* Risk Radar Chart */}
      {assessment && (
        <div className="glass-card" style={{ padding: 24, marginBottom: 32 }}>
          <h3 style={{ fontSize: '1.05rem', fontWeight: 800, color: 'var(--color-text-primary)', marginBottom: 16, display: 'flex', alignItems: 'center', gap: 8 }}>
            <Activity size={18} color="#EF4444" /> Enterprise Risk Vector Radar Chart
          </h3>
          <div style={{ height: 320 }}>
            <Plot
              data={[{
                type: 'scatterpolar',
                r: [
                  assessment.fraud_risk?.score || 15,
                  assessment.revenue_risk?.score || 25,
                  assessment.churn_risk?.score || 35,
                  assessment.operational_risk?.score || 20,
                  assessment.fraud_risk?.score || 15,
                ],
                theta: ['Fraud Risk', 'Revenue Risk', 'Churn Risk', 'Operational Risk', 'Fraud Risk'],
                fill: 'toself',
                fillcolor: 'rgba(239,68,68,0.20)',
                line: { color: '#EF4444', width: 3 },
                marker: { size: 8, color: '#EF4444' },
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
      )}

      {/* Risk Category Cards */}
      {loading ? (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: 20 }}>
          {[1, 2, 3, 4].map(i => <div key={i} className="skeleton" style={{ height: 200, borderRadius: 16 }} />)}
        </div>
      ) : riskCategories.length > 0 ? (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: 20 }}>
          {riskCategories.map((r, idx) => {
            const cat = r.data;
            if (!cat) return null;
            const lvl = cat.level || 'low';
            return (
              <div key={idx} className="glass-card" style={{ padding: 24, borderTop: `3px solid ${lvl === 'high' || lvl === 'critical' ? '#EF4444' : lvl === 'medium' ? '#F59E0B' : '#10B981'}` }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
                  <span style={{ fontSize: '0.95rem', fontWeight: 800, color: 'var(--color-text-primary)' }}>{r.icon} {r.title}</span>
                  <span className={lvl === 'high' || lvl === 'critical' ? 'badge badge-danger' : lvl === 'medium' ? 'badge badge-warning' : 'badge badge-success'}>
                    {lvl.toUpperCase()} RISK
                  </span>
                </div>
                <div style={{ fontSize: '1.6rem', fontWeight: 900, color: 'var(--color-text-primary)', marginBottom: 6 }}>{cat.score}/100</div>
                
                <div style={{ marginTop: 12 }}>
                  <div style={{ fontSize: '0.78rem', color: 'var(--color-text-muted)', fontWeight: 700, marginBottom: 6 }}>RISK INDICATORS:</div>
                  <ul style={{ paddingLeft: 18, margin: 0, fontSize: '0.82rem', color: 'var(--color-text-secondary)', lineHeight: 1.6 }}>
                    {(cat.indicators || []).map((ind, iidx) => (
                      <li key={iidx}>{ind}</li>
                    ))}
                  </ul>
                </div>
              </div>
            );
          })}
        </div>
      ) : (
        <div className="glass-card" style={{ padding: 50, textAlign: 'center' }}>
          <Shield size={40} style={{ color: 'var(--color-text-muted)', margin: '0 auto 12px' }} />
          <h3 style={{ fontSize: '1.1rem', color: 'var(--color-text-primary)', fontWeight: 800 }}>No Risk Data</h3>
          <p style={{ fontSize: '0.86rem', color: 'var(--color-text-secondary)' }}>Upload datasets to generate risk assessments.</p>
        </div>
      )}
    </div>
  );
}
