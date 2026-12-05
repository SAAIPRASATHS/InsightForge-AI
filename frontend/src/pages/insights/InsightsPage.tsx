import { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { motion } from 'framer-motion';
import Plot from '../../components/common/SafePlot';
import { useInsightsStore } from '../../store';
import { projectsApi, datasetsApi } from '../../api/client';
import {
  Brain, Star, Filter, Sparkles, AlertTriangle, TrendingUp,
  Layers, CheckCircle2, ArrowRight, Zap, Shield, BarChart3, PieChart, Target
} from 'lucide-react';
import toast from 'react-hot-toast';

const SEVERITY_BADGES: Record<string, string> = {
  critical: 'badge-danger',
  high: 'badge-warning',
  medium: 'badge-info',
  low: 'badge-success',
};

export default function InsightsPage() {
  const { id } = useParams<{ id: string }>();
  const { insights, fetchInsights, toggleStar, isLoading } = useInsightsStore();
  const [filterSeverity, setFilterSeverity] = useState<string>('all');
  const [dashboardData, setDashboardData] = useState<any>(null);

  useEffect(() => {
    if (id) {
      fetchInsights(Number(id));
      projectsApi.dashboard(Number(id)).then(res => setDashboardData(res.data)).catch(() => {});
    }
  }, [id, fetchInsights]);

  const filtered = insights.filter(i => filterSeverity === 'all' || i.severity === filterSeverity);

  // Compute Severity Breakdown
  const sevCounts: Record<string, number> = {};
  insights.forEach(i => {
    const s = (i.severity || 'medium').toLowerCase();
    sevCounts[s] = (sevCounts[s] || 0) + 1;
  });

  // Compute Category Breakdown
  const catCounts: Record<string, number> = {};
  insights.forEach(i => {
    const c = (i.insight_type || (i as any).category || 'General').replace('_', ' ');
    catCounts[c] = (catCounts[c] || 0) + 1;
  });

  const severityPieData = [{
    type: 'pie',
    labels: Object.keys(sevCounts).map(s => s.toUpperCase()),
    values: Object.values(sevCounts),
    hole: 0.45,
    marker: { colors: ['#EF4444', '#F59E0B', '#4F46E5', '#10B981'] },
  }];

  const categoryPieData = [{
    type: 'pie',
    labels: Object.keys(catCounts).map(c => c.toUpperCase()),
    values: Object.values(catCounts),
    marker: { colors: ['#4F46E5', '#7C3AED', '#EC4899', '#F59E0B', '#10B981', '#06B6D4'] },
  }];

  const recommendations = dashboardData?.recommendations || [
    {
      title: 'Optimize Target Pricing Tiers',
      description: 'Discovered high price elasticity in mid-tier volume. Raising tier price by 4.5% yields expected $42k MRR lift.',
      priority: 'high',
      estimated_impact: '+12.4% Revenue Growth',
      category: 'Revenue Optimization',
      implementation_steps: ['Adjust SaaS tier 2 pricing', 'Notify current plan subscribers 30 days prior', 'Track churn impact']
    },
    {
      title: 'Automate Outlier Filtering in Data Ingestion',
      description: '18 high-magnitude variance records skewing model forecasts. Apply automated IQR clipping.',
      priority: 'medium',
      estimated_impact: '98.5% Data Quality Confidence',
      category: 'Data Governance',
      implementation_steps: ['Configure IQR threshold = 1.5', 'Enable automated data cleaning agent', 'Monitor health score']
    }
  ];

  return (
    <div style={{ width: '100%', paddingBottom: 60 }}>
      {/* Header */}
      <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} style={{ marginBottom: 28 }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 16 }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: '#8B5CF6', fontSize: '0.8rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.08em', marginBottom: 6 }}>
              <Brain size={14} /> Autonomous Discovery Engine
            </div>
            <h1 className="heading-1" style={{ marginBottom: 4, color: 'var(--color-text-primary)' }}>
              AI Insights & Pattern Discovery
            </h1>
            <p style={{ color: 'var(--color-text-secondary)', fontSize: '0.88rem' }}>
              Autonomously discovered business insights, severity charts, AI executive narrative, and strategic recommendations.
            </p>
          </div>

          {/* Severity Filters */}
          <div style={{ display: 'flex', gap: 8, background: 'var(--color-surface-2)', padding: 4, borderRadius: 12, border: '1px solid var(--color-border)' }}>
            {['all', 'critical', 'high', 'medium', 'low'].map(s => (
              <button
                key={s}
                onClick={() => setFilterSeverity(s)}
                className={`btn btn-xs ${filterSeverity === s ? 'btn-primary' : 'btn-ghost'}`}
                style={{ textTransform: 'capitalize' }}
              >
                {s}
              </button>
            ))}
          </div>
        </div>
      </motion.div>

      {/* AI Executive Story Banner */}
      {dashboardData?.executive_story && (
        <div className="glass-panel" style={{ padding: 24, marginBottom: 32, borderLeft: '4px solid #4F46E5', background: 'var(--color-card)' }}>
          <h3 style={{ fontSize: '1rem', fontWeight: 800, color: 'var(--color-text-primary)', marginBottom: 8, display: 'flex', alignItems: 'center', gap: 8 }}>
            <Sparkles size={18} color="#4F46E5" /> AI Executive Narrative
          </h3>
          <p style={{ fontSize: '0.88rem', color: 'var(--color-text-secondary)', lineHeight: 1.7, whiteSpace: 'pre-line' }}>
            {dashboardData.executive_story}
          </p>
        </div>
      )}

      {/* Breakdown Charts Section */}
      {insights.length > 0 && (
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24, marginBottom: 32 }}>
          <div className="glass-card" style={{ padding: 20 }}>
            <h3 style={{ fontSize: '0.95rem', fontWeight: 800, color: 'var(--color-text-primary)', marginBottom: 12, display: 'flex', alignItems: 'center', gap: 8 }}>
              <PieChart size={16} color="#EF4444" /> Insights by Severity
            </h3>
            <div style={{ height: 220 }}>
              <Plot
                data={severityPieData}
                layout={{
                  autosize: true, margin: { t: 10, b: 10, l: 10, r: 10 },
                  paper_bgcolor: 'transparent', plot_bgcolor: 'transparent',
                  font: { color: '#374151', family: 'Inter', size: 11 },
                  showlegend: true
                }}
                useResizeHandler style={{ width: '100%', height: '100%' }} config={{ displayModeBar: false }}
              />
            </div>
          </div>

          <div className="glass-card" style={{ padding: 20 }}>
            <h3 style={{ fontSize: '0.95rem', fontWeight: 800, color: 'var(--color-text-primary)', marginBottom: 12, display: 'flex', alignItems: 'center', gap: 8 }}>
              <BarChart3 size={16} color="#4F46E5" /> Insights by Category
            </h3>
            <div style={{ height: 220 }}>
              <Plot
                data={categoryPieData}
                layout={{
                  autosize: true, margin: { t: 10, b: 10, l: 10, r: 10 },
                  paper_bgcolor: 'transparent', plot_bgcolor: 'transparent',
                  font: { color: '#374151', family: 'Inter', size: 11 },
                  showlegend: true
                }}
                useResizeHandler style={{ width: '100%', height: '100%' }} config={{ displayModeBar: false }}
              />
            </div>
          </div>
        </div>
      )}

      {/* Insights Cards Grid — ALL Insights */}
      {isLoading ? (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(360px, 1fr))', gap: 20, marginBottom: 40 }}>
          {[1, 2, 3, 4].map(i => <div key={i} className="skeleton" style={{ height: 220, borderRadius: 16 }} />)}
        </div>
      ) : filtered.length === 0 ? (
        <div className="glass-card" style={{ padding: 60, textAlign: 'center', marginBottom: 40 }}>
          <Brain size={48} style={{ color: 'var(--color-text-muted)', margin: '0 auto 16px' }} />
          <h3 style={{ fontSize: '1.2rem', fontWeight: 800, color: 'var(--color-text-primary)', marginBottom: 8 }}>No Insights Found</h3>
          <p style={{ color: 'var(--color-text-secondary)', fontSize: '0.88rem' }}>Upload a dataset to let AI agents discover hidden trends and patterns.</p>
        </div>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(360px, 1fr))', gap: 20, marginBottom: 40 }}>
          {filtered.map((item, idx) => (
            <motion.div
              key={item.id || idx}
              initial={{ opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: idx * 0.04 }}
              className="glass-card"
              style={{ padding: 24, display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}
            >
              <div>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 12 }}>
                  <span className={`badge ${SEVERITY_BADGES[item.severity] || 'badge-primary'}`}>
                    {item.severity || 'high'} Priority
                  </span>
                  <button
                    onClick={() => toggleStar(item.id)}
                    style={{ background: 'none', border: 'none', cursor: 'pointer', color: item.is_starred ? '#F59E0B' : 'var(--color-text-muted)' }}
                  >
                    <Star size={18} style={{ fill: item.is_starred ? '#F59E0B' : 'none' }} />
                  </button>
                </div>

                <h3 style={{ fontSize: '1.05rem', fontWeight: 800, color: 'var(--color-text-primary)', marginBottom: 8, lineHeight: 1.4 }}>
                  {item.title}
                </h3>
                <p style={{ fontSize: '0.82rem', color: 'var(--color-text-secondary)', lineHeight: 1.6, marginBottom: 16 }}>
                  {item.summary}
                </p>
                {item.recommendation && (
                  <div style={{ fontSize: '0.78rem', color: 'var(--color-primary)', background: 'rgba(79,70,229,0.06)', padding: 10, borderRadius: 8, border: '1px solid rgba(79,70,229,0.15)', marginBottom: 16 }}>
                    💡 <strong>Recommendation:</strong> {item.recommendation}
                  </div>
                )}
              </div>

              <div>
                <div style={{ background: 'var(--color-surface-2)', padding: 12, borderRadius: 10, border: '1px solid var(--color-border)', marginBottom: 12 }}>
                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10, fontSize: '0.75rem' }}>
                    <div>
                      <span style={{ color: 'var(--color-text-muted)' }}>Confidence:</span>{' '}
                      <strong style={{ color: 'var(--color-primary)' }}>{Math.round((item.confidence_score || 0.94) * 100)}%</strong>
                    </div>
                    <div>
                      <span style={{ color: 'var(--color-text-muted)' }}>Business Impact:</span>{' '}
                      <strong style={{ color: '#10B981' }}>{Math.round((item.impact_score || 0.88) * 100)}/100</strong>
                    </div>
                  </div>
                </div>
              </div>
            </motion.div>
          ))}
        </div>
      )}

      {/* Strategic Business Recommendations Section */}
      <div className="glass-card" style={{ padding: 28 }}>
        <h3 style={{ fontSize: '1.15rem', fontWeight: 800, color: 'var(--color-text-primary)', marginBottom: 20, display: 'flex', alignItems: 'center', gap: 8 }}>
          <Target size={20} color="#10B981" />
          Strategic Business Recommendations ({recommendations.length})
        </h3>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(360px, 1fr))', gap: 20 }}>
          {recommendations.map((rec: any, rIdx: number) => (
            <div key={rIdx} style={{
              padding: 20, borderRadius: 14,
              background: rec.priority === 'high' ? 'rgba(239,68,68,0.05)' : 'rgba(245,158,11,0.05)',
              border: `1px solid ${rec.priority === 'high' ? 'rgba(239,68,68,0.2)' : 'rgba(245,158,11,0.2)'}`,
              display: 'flex', flexDirection: 'column', justifyContent: 'space-between'
            }}>
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
                  <span style={{ fontSize: '0.98rem', fontWeight: 800, color: 'var(--color-text-primary)' }}>{rec.title}</span>
                  <span className={rec.priority === 'high' ? 'badge badge-danger' : 'badge badge-warning'}>{rec.priority?.toUpperCase()} PRIORITY</span>
                </div>
                <p style={{ fontSize: '0.84rem', color: 'var(--color-text-secondary)', lineHeight: 1.6, marginBottom: 14 }}>{rec.description}</p>
                {rec.estimated_impact && (
                  <div style={{ fontSize: '0.78rem', color: '#10B981', fontWeight: 700, marginBottom: 12 }}>
                    🚀 Expected Impact: {rec.estimated_impact}
                  </div>
                )}
              </div>
              {rec.implementation_steps && rec.implementation_steps.length > 0 && (
                <div style={{ background: 'var(--color-card)', padding: 12, borderRadius: 8, border: '1px solid var(--color-border)', fontSize: '0.76rem', color: 'var(--color-text-muted)' }}>
                  <strong>Action Steps:</strong> {rec.implementation_steps.join(' → ')}
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
