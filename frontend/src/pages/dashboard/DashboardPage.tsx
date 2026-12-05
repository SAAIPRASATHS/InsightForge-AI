import { useEffect, useState, useCallback } from 'react';
import { useParams, Link } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { projectsApi } from '../../api/client';
import Plot from '../../components/common/SafePlot';
import {
  Database, Brain, Bot, TrendingUp, UploadCloud, RefreshCw,
  AlertTriangle, Sparkles, Trophy, Activity, BarChart2, Zap,
  Shield, Star, ArrowRight, CheckCircle2, Clock,
} from 'lucide-react';

// ─── Type definitions ──────────────────────────────────────────────────────────
interface DashboardData {
  dataset_count: number;
  ready_dataset_count: number;
  insight_count: number;
  model_count: number;
  forecast_count: number;
  avg_health_score: number | null;
  health_grade: string | null;
  best_model: {
    algorithm: string;
    task_type: string;
    target_column: string;
    accuracy?: number;
    f1?: number;
    r2?: number;
    rmse?: number;
    ai_explanation?: string;
  } | null;
  top_insights: Array<{
    id: number;
    title: string;
    summary: string;
    insight_type: string;
    severity: string;
    confidence_score?: number;
    impact_score?: number;
    recommendation?: string;
  }>;
  latest_forecast: {
    target_column: string;
    algorithm: string;
    mape?: number;
    historical_dates: string[];
    historical_values: number[];
    forecast_dates: string[];
    forecast_values: number[];
    forecast_upper: number[];
    forecast_lower: number[];
    ai_interpretation?: string;
  } | null;
  eda_charts: Array<{
    type: string;
    title: string;
    data: Record<string, any>;
    ai_explanation?: string;
  }>;
  latest_dataset: {
    id: number;
    name: string;
    row_count?: number;
    column_count?: number;
    health_score?: number;
  } | null;
  has_data: boolean;
}

const SEVERITY_COLORS: Record<string, string> = {
  critical: '#ef4444', high: '#f97316', medium: '#f59e0b', low: '#10b981', info: '#4F46E5',
};

const INSIGHT_ICONS: Record<string, string> = {
  trend: '📈', anomaly: '⚠️', correlation: '🔗', opportunity: '💡',
  risk: '🚨', seasonality: '🌊', customer_behavior: '👥', general: '💎',
  revenue_leak: '💸', forecast: '🔮',
};

const GRADE_COLORS: Record<string, string> = {
  A: '#10b981', B: '#22d3ee', C: '#f59e0b', D: '#f97316', F: '#ef4444',
};

export default function DashboardPage() {
  const { id } = useParams<{ id: string }>();
  const [dash, setDash] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lastRefresh, setLastRefresh] = useState<Date>(new Date());
  const [activeProjectId, setActiveProjectId] = useState<number | null>(id ? Number(id) : null);
  const [noProjects, setNoProjects] = useState(false);

  const load = useCallback(async () => {
    let targetId = id ? Number(id) : activeProjectId;
    try {
      if (!targetId) {
        const { data: projects } = await projectsApi.list();
        if (projects && projects.length > 0) {
          targetId = projects[0].id;
          setActiveProjectId(targetId);
        } else {
          setNoProjects(true);
          setLoading(false);
          return;
        }
      }
      const { data } = await projectsApi.dashboard(targetId as number);
      setDash(data);
      setLastRefresh(new Date());
      setError(null);
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to load dashboard data');
    } finally {
      setLoading(false);
    }
  }, [id, activeProjectId]);

  useEffect(() => { load(); }, [load]);

  // Poll every 15s if pipeline is likely running
  useEffect(() => {
    if (!dash?.has_data) {
      const interval = setInterval(load, 15000);
      return () => clearInterval(interval);
    }
  }, [dash?.has_data, load]);

  if (loading) return <DashboardSkeleton />;

  if (error) {
    return (
      <div className="glass-card" style={{ padding: '60px 32px', textAlign: 'center' }}>
        <AlertTriangle size={48} style={{ color: '#ef4444', margin: '0 auto 16px', display: 'block' }} />
        <h3 style={{ fontWeight: 700, marginBottom: 8 }}>Dashboard Error</h3>
        <p style={{ color: 'var(--color-text-secondary)', marginBottom: 20 }}>{error}</p>
        <button className="btn btn-primary" onClick={load}>Retry</button>
      </div>
    );
  }

  // ── No projects yet ─────────────────────────────────────────────────────────
  if (noProjects) {
    return (
      <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }}>
        <div className="glass-card" style={{ padding: '80px 32px', textAlign: 'center', maxWidth: 600, margin: '0 auto' }}>
          <div style={{ width: 80, height: 80, borderRadius: '50%', background: 'rgba(79,70,229,0.1)', border: '1px solid rgba(79,70,229,0.2)', display: 'flex', alignItems: 'center', justifyContent: 'center', margin: '0 auto 28px' }}>
            <Database size={40} style={{ color: 'var(--color-primary)' }} />
          </div>
          <h2 style={{ fontSize: '1.8rem', fontWeight: 800, marginBottom: 12, letterSpacing: '-0.02em' }}>
            Welcome to InsightForge AI
          </h2>
          <p style={{ color: 'var(--color-text-secondary)', lineHeight: 1.7, fontSize: '0.95rem', marginBottom: 32 }}>
            You don't have any projects yet. Create your first project to start uploading datasets and generating AI insights.
          </p>
          <div style={{ display: 'flex', gap: 12, justifyContent: 'center' }}>
            <Link to="/projects" className="btn btn-primary" style={{ display: 'inline-flex', alignItems: 'center', gap: 8 }}>
              <Database size={16} /> Go to Projects
            </Link>
          </div>
        </div>
      </motion.div>
    );
  }

  // ── No data uploaded yet ───────────────────────────────────────────────────
  if (!dash || !dash.has_data) {
    return <EmptyDashboard projectId={activeProjectId!} onRefresh={load} />;
  }

  return (
    <div style={{ width: '100%', paddingBottom: 60 }}>
      <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }}>

        {/* Header */}
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 32 }}>
          <div>
            <h1 style={{ fontSize: '2rem', fontWeight: 800, letterSpacing: '-0.02em' }}>
              Analytics Dashboard
            </h1>
            <p style={{ color: 'var(--color-text-secondary)', fontSize: '0.85rem', marginTop: 4 }}>
              Live data from your uploaded datasets · Last updated {lastRefresh.toLocaleTimeString()}
            </p>
          </div>
          <button
            onClick={load}
            className="btn btn-secondary"
            style={{ display: 'flex', alignItems: 'center', gap: 8 }}
          >
            <RefreshCw size={16} /> Refresh
          </button>
        </div>

        {/* ── KPI Cards — all from real DB data ─────────────────────────────── */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 20, marginBottom: 32 }}>
          <KpiCard
            icon={<Database size={22} color="white" />}
            label="Datasets"
            value={`${dash.dataset_count}`}
            sub={`${dash.ready_dataset_count} ready for analysis`}
            color="#4F46E5"
            gradient="linear-gradient(135deg, #4F46E5, #4f46e5)"
          />
          <KpiCard
            icon={<Brain size={22} color="white" />}
            label="AI Insights"
            value={`${dash.insight_count}`}
            sub="Generated from uploaded data"
            color="#8b5cf6"
            gradient="linear-gradient(135deg, #8b5cf6, #7c3aed)"
          />
          <KpiCard
            icon={<Bot size={22} color="white" />}
            label="ML Models"
            value={`${dash.model_count}`}
            sub={dash.best_model ? `Best: ${dash.best_model.algorithm}` : 'No models trained yet'}
            color="#06b6d4"
            gradient="linear-gradient(135deg, #06b6d4, #0284c7)"
          />
          <KpiCard
            icon={<Shield size={22} color="white" />}
            label="Data Health"
            value={dash.avg_health_score !== null ? `${dash.avg_health_score}` : '—'}
            sub={dash.health_grade ? `Grade ${dash.health_grade} · Across ${dash.dataset_count} dataset(s)` : 'Upload data to compute'}
            color={dash.health_grade ? GRADE_COLORS[dash.health_grade] : '#64748b'}
            gradient={`linear-gradient(135deg, ${dash.health_grade ? GRADE_COLORS[dash.health_grade] : '#475569'}, #374151)`}
          />
        </div>

        {/* ── Main Content ────────────────────────────────────────────────────── */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 360px', gap: 24 }}>

          {/* Left column */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>

            {/* ── Forecast Chart (real data) ──────────────────────────────── */}
            {dash.latest_forecast ? (
              <motion.div className="glass-card" style={{ padding: 28 }}
                initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 20 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                    <TrendingUp size={20} style={{ color: '#4F46E5' }} />
                    <h3 style={{ fontWeight: 800, fontSize: '1.1rem' }}>
                      {dash.latest_forecast.target_column} Forecast
                    </h3>
                    <span className="badge badge-info" style={{ fontSize: '0.65rem' }}>
                      {dash.latest_forecast.algorithm.toUpperCase()}
                    </span>
                    {dash.latest_forecast.mape !== null && dash.latest_forecast.mape !== undefined && (
                      <span className="badge badge-success" style={{ fontSize: '0.65rem' }}>
                        MAPE: {dash.latest_forecast.mape.toFixed(2)}%
                      </span>
                    )}
                  </div>
                  <Link to={`/project/${activeProjectId}/forecasting`} className="btn btn-secondary"
                    style={{ fontSize: '0.75rem', padding: '6px 14px' }}>
                    View Full Forecast
                  </Link>
                </div>

                {(dash.latest_forecast.historical_dates?.length > 0 || dash.latest_forecast.forecast_dates?.length > 0) ? (
                  <div style={{ height: 320, background: 'var(--color-surface-2)', borderRadius: 14, overflow: 'hidden', border: '1px solid var(--color-border)', padding: 16 }}>
                    <Plot
                      data={[
                        {
                          x: dash.latest_forecast.historical_dates,
                          y: dash.latest_forecast.historical_values,
                          type: 'scatter',
                          mode: 'lines',
                          name: 'Historical',
                          line: { color: '#06b6d4', width: 2 },
                        },
                        {
                          x: dash.latest_forecast.forecast_dates,
                          y: dash.latest_forecast.forecast_upper,
                          type: 'scatter',
                          mode: 'lines',
                          fill: 'tonexty',
                          fillcolor: 'rgba(79,70,229,0.1)',
                          line: { color: 'transparent' },
                          showlegend: false,
                          hoverinfo: 'skip',
                        },
                        {
                          x: dash.latest_forecast.forecast_dates,
                          y: dash.latest_forecast.forecast_lower,
                          type: 'scatter',
                          mode: 'lines',
                          fill: 'tonexty',
                          fillcolor: 'rgba(79,70,229,0.1)',
                          line: { color: 'transparent' },
                          name: '95% Confidence',
                        },
                        {
                          x: dash.latest_forecast.forecast_dates,
                          y: dash.latest_forecast.forecast_values,
                          type: 'scatter',
                          mode: 'lines',
                          name: 'Forecast',
                          line: { color: '#4F46E5', width: 3, dash: 'dash' },
                        },
                      ]}
                      layout={{
                        autosize: true,
                        margin: { t: 10, b: 36, l: 50, r: 10 },
                        paper_bgcolor: 'transparent',
                        plot_bgcolor: 'transparent',
                        font: { color: '#374151', family: 'Inter', size: 13 },
                        xaxis: { showgrid: false, zeroline: false },
                        yaxis: { gridcolor: 'rgba(229,231,235,1)', zeroline: false },
                        legend: { orientation: 'h', y: -0.2, x: 0.5, xanchor: 'center' },
                        hovermode: 'x unified',
                      }}
                      useResizeHandler style={{ width: '100%', height: '100%' }}
                      config={{ displayModeBar: false }}
                    />
                  </div>
                ) : (
                  <div style={{ padding: '40px 0', textAlign: 'center', color: 'var(--color-text-muted)', fontSize: '0.85rem' }}>
                    Forecast data is being processed…
                  </div>
                )}

                {dash.latest_forecast.ai_interpretation && (
                  <div style={{ marginTop: 16, padding: '12px 16px', background: 'rgba(79,70,229,0.06)', borderRadius: 10, border: '1px solid rgba(79,70,229,0.12)' }}>
                    <p style={{ fontSize: '0.8rem', color: 'var(--color-text-secondary)', lineHeight: 1.6 }}>
                      <Sparkles size={12} style={{ color: '#4F46E5', display: 'inline', marginRight: 4 }} />
                      {dash.latest_forecast.ai_interpretation}
                    </p>
                  </div>
                )}
              </motion.div>
            ) : dash.forecast_count === 0 ? (
              <EmptyCard
                icon={<TrendingUp size={32} style={{ color: '#4F46E5', opacity: 0.4 }} />}
                title="No Forecasts Yet"
                description="Run a time-series forecast to see predictions here."
                linkTo={`/project/${activeProjectId}/forecasting`}
                linkLabel="Run Forecast"
              />
            ) : null}

            {/* ── EDA Charts (real data from pipeline) ─────────────────────── */}
            {dash.eda_charts?.length > 0 ? (
              <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.1 }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 16 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <BarChart2 size={18} style={{ color: '#22d3ee' }} />
                    <h3 style={{ fontWeight: 800, fontSize: '1rem' }}>
                      Data Distribution
                      <span style={{ fontSize: '0.75rem', color: 'var(--color-text-muted)', fontWeight: 400, marginLeft: 8 }}>
                        — {dash.latest_dataset?.name}
                      </span>
                    </h3>
                  </div>
                  <Link to={`/project/${activeProjectId}/eda`} className="btn btn-secondary"
                    style={{ fontSize: '0.75rem', padding: '6px 14px' }}>
                    Full EDA <ArrowRight size={12} />
                  </Link>
                </div>

                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(300px, 1fr))', gap: 16 }}>
                  {dash.eda_charts.slice(0, 4).map((chart, i) => (
                    <EDAChartCard key={i} chart={chart} index={i} />
                  ))}
                </div>
              </motion.div>
            ) : null}

            {/* ── Best ML Model info ──────────────────────────────────────── */}
            {dash.best_model && (
              <motion.div className="glass-card" style={{ padding: 24 }}
                initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.15 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 18 }}>
                  <Trophy size={20} style={{ color: '#f59e0b' }} />
                  <h3 style={{ fontWeight: 800, fontSize: '1rem' }}>Best ML Model</h3>
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr 1fr', gap: 14 }}>
                  {[
                    { label: 'Algorithm', value: dash.best_model.algorithm },
                    { label: 'Task', value: dash.best_model.task_type },
                    { label: 'Target', value: dash.best_model.target_column },
                    ...(dash.best_model.accuracy != null
                      ? [{ label: 'Accuracy', value: `${(dash.best_model.accuracy * 100).toFixed(1)}%` }]
                      : dash.best_model.r2 != null
                      ? [{ label: 'R²', value: dash.best_model.r2.toFixed(4) }]
                      : []),
                    ...(dash.best_model.f1 != null
                      ? [{ label: 'F1 Score', value: `${(dash.best_model.f1 * 100).toFixed(1)}%` }]
                      : dash.best_model.rmse != null
                      ? [{ label: 'RMSE', value: dash.best_model.rmse.toFixed(4) }]
                      : []),
                  ].map(({ label, value }) => (
                    <div key={label} style={{ background: 'var(--color-surface-2)', padding: '10px 14px', borderRadius: 10 }}>
                      <div style={{ fontSize: '0.68rem', color: 'var(--color-text-muted)', textTransform: 'uppercase', fontWeight: 600, marginBottom: 4 }}>{label}</div>
                      <div style={{ fontSize: '0.95rem', fontWeight: 800 }}>{value}</div>
                    </div>
                  ))}
                </div>
                {dash.best_model.ai_explanation && (
                  <p style={{ marginTop: 16, fontSize: '0.8rem', color: 'var(--color-text-secondary)', lineHeight: 1.6, padding: '10px 14px', background: 'rgba(79,70,229,0.06)', borderRadius: 10 }}>
                    <Sparkles size={12} style={{ color: '#4F46E5', display: 'inline', marginRight: 4 }} />
                    {dash.best_model.ai_explanation}
                  </p>
                )}
              </motion.div>
            )}
          </div>

          {/* Right Sidebar */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>

            {/* Dataset info */}
            {dash.latest_dataset && (
              <motion.div className="glass-card" style={{ padding: 20 }}
                initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 16 }}>
                  <Database size={16} style={{ color: 'var(--color-primary)' }} />
                  <span style={{ fontWeight: 800, fontSize: '0.9rem' }}>Latest Dataset</span>
                </div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                  <div style={{ fontWeight: 700, fontSize: '0.95rem', color: 'var(--color-text-primary)' }}>
                    {dash.latest_dataset.name}
                  </div>
                  {[
                    { label: 'Rows', value: dash.latest_dataset.row_count?.toLocaleString() ?? '—' },
                    { label: 'Columns', value: dash.latest_dataset.column_count ?? '—' },
                    { label: 'Health', value: dash.latest_dataset.health_score != null ? `${dash.latest_dataset.health_score}/100` : '—' },
                  ].map(({ label, value }) => (
                    <div key={label} style={{ display: 'flex', justifyContent: 'space-between', padding: '7px 0', borderBottom: '1px solid var(--color-border)' }}>
                      <span style={{ fontSize: '0.78rem', color: 'var(--color-text-muted)' }}>{label}</span>
                      <span style={{ fontSize: '0.78rem', fontWeight: 700 }}>{value}</span>
                    </div>
                  ))}
                </div>
                <Link to={`/project/${activeProjectId}/eda`} className="btn btn-secondary"
                  style={{ width: '100%', justifyContent: 'center', marginTop: 14, fontSize: '0.8rem' }}>
                  Explore Data
                </Link>
              </motion.div>
            )}

            {/* ── Top Insights (real, from DB) ────────────────────────────── */}
            <motion.div className="glass-card" style={{ padding: 20 }}
              initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.05 }}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 16 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <Brain size={16} style={{ color: '#8b5cf6' }} />
                  <span style={{ fontWeight: 800, fontSize: '0.9rem' }}>Top Insights</span>
                </div>
                <Link to={`/project/${activeProjectId}/insights`} style={{ fontSize: '0.75rem', color: 'var(--color-primary)' }}>
                  View all {dash.insight_count}
                </Link>
              </div>

              {dash.top_insights.length === 0 ? (
                <div style={{ textAlign: 'center', padding: '24px 0', color: 'var(--color-text-muted)', fontSize: '0.8rem' }}>
                  <Brain size={28} style={{ opacity: 0.3, display: 'block', margin: '0 auto 8px' }} />
                  AI insights will appear once the pipeline completes
                </div>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                  {dash.top_insights.slice(0, 5).map((insight, i) => (
                    <motion.div
                      key={insight.id}
                      initial={{ opacity: 0, x: 10 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ delay: i * 0.06 }}
                      style={{
                        padding: '10px 12px',
                        background: 'var(--color-surface-2)',
                        borderRadius: 10,
                        border: `1px solid ${SEVERITY_COLORS[insight.severity] || '#4F46E5'}18`,
                        borderLeft: `3px solid ${SEVERITY_COLORS[insight.severity] || '#4F46E5'}`,
                      }}
                    >
                      <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 5 }}>
                        <span style={{ fontSize: '0.9rem' }}>
                          {INSIGHT_ICONS[insight.insight_type] || '💎'}
                        </span>
                        <span style={{ fontSize: '0.75rem', fontWeight: 700, color: 'var(--color-text-primary)', lineHeight: 1.3 }}>
                          {insight.title}
                        </span>
                      </div>
                      <p style={{ fontSize: '0.7rem', color: 'var(--color-text-secondary)', lineHeight: 1.5, margin: 0 }}>
                        {insight.summary.slice(0, 100)}{insight.summary.length > 100 ? '…' : ''}
                      </p>
                      {insight.confidence_score && (
                        <div style={{ marginTop: 6, fontSize: '0.65rem', color: 'var(--color-text-muted)' }}>
                          Confidence: <strong style={{ color: 'var(--color-text-primary)' }}>{Math.round(insight.confidence_score * 100)}%</strong>
                          {insight.impact_score && (
                            <> · Impact: <strong style={{ color: 'var(--color-text-primary)' }}>{Math.round(insight.impact_score * 100)}%</strong></>
                          )}
                        </div>
                      )}
                    </motion.div>
                  ))}
                </div>
              )}
            </motion.div>

            {/* ── Quick Stats ─────────────────────────────────────────────── */}
            <motion.div className="glass-card" style={{ padding: 20 }}
              initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.1 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 14 }}>
                <Activity size={16} style={{ color: '#10b981' }} />
                <span style={{ fontWeight: 800, fontSize: '0.9rem' }}>Project Activity</span>
              </div>
              {[
                { icon: <Database size={14} />, label: 'Datasets uploaded', value: dash.dataset_count, color: '#4F46E5' },
                { icon: <Brain size={14} />, label: 'Insights discovered', value: dash.insight_count, color: '#8b5cf6' },
                { icon: <Bot size={14} />, label: 'Models trained', value: dash.model_count, color: '#06b6d4' },
                { icon: <TrendingUp size={14} />, label: 'Forecasts generated', value: dash.forecast_count, color: '#10b981' },
              ].map(({ icon, label, value, color }) => (
                <div key={label} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '8px 0', borderBottom: '1px solid var(--color-border)' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: 'var(--color-text-secondary)', fontSize: '0.78rem' }}>
                    <span style={{ color }}>{icon}</span> {label}
                  </div>
                  <span style={{ fontWeight: 800, fontSize: '0.9rem', color }}>{value}</span>
                </div>
              ))}
            </motion.div>

          </div>
        </div>

      </motion.div>
    </div>
  );
}

// ── Sub-components ──────────────────────────────────────────────────────────────

function KpiCard({ icon, label, value, sub, color, gradient }: any) {
  return (
    <motion.div
      className="glass-card"
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      style={{ padding: 22, position: 'relative', overflow: 'hidden' }}
      whileHover={{ y: -3 }}
    >
      <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', marginBottom: 16 }}>
        <div style={{ width: 44, height: 44, borderRadius: 13, background: gradient, display: 'flex', alignItems: 'center', justifyContent: 'center', boxShadow: `0 4px 16px ${color}30` }}>
          {icon}
        </div>
        <CheckCircle2 size={14} style={{ color, opacity: 0.5 }} />
      </div>
      <div style={{ fontSize: '2rem', fontWeight: 900, letterSpacing: '-0.03em', color: 'var(--color-text-primary)', marginBottom: 4 }}>
        {value}
      </div>
      <div style={{ fontSize: '0.8rem', fontWeight: 700, color: 'var(--color-text-secondary)', marginBottom: 4 }}>{label}</div>
      <div style={{ fontSize: '0.7rem', color: 'var(--color-text-muted)' }}>{sub}</div>
      {/* Subtle gradient glow */}
      <div style={{ position: 'absolute', bottom: -30, right: -30, width: 100, height: 100, borderRadius: '50%', background: gradient, opacity: 0.06, pointerEvents: 'none' }} />
    </motion.div>
  );
}

function EDAChartCard({ chart, index }: { chart: any; index: number }) {
  const isHistogram = chart.type === 'histogram';
  const isBar = chart.type === 'bar';
  const isBox = chart.type === 'box';
  const isHeatmap = chart.type === 'heatmap';
  const isLine = chart.type === 'line';

  let plotData: any[] = [];
  let plotLayout: any = {
    autosize: true,
    margin: { t: 10, b: 30, l: 40, r: 10 },
    paper_bgcolor: 'transparent',
    plot_bgcolor: 'transparent',
    font: { color: '#374151', family: 'Inter', size: 13 },
    showlegend: false,
    xaxis: { showgrid: false, zeroline: false },
    yaxis: { gridcolor: 'rgba(229,231,235,1)', zeroline: false },
  };

  const hue = (index * 60 + 200) % 360;
  const color = `hsl(${hue}, 70%, 60%)`;

  if (isHeatmap && chart.data) {
    const cols = chart.columns || chart.data.x || chart.data.y || [];
    plotData = [{
      type: 'heatmap',
      x: chart.data.x || cols,
      y: chart.data.y || cols,
      z: chart.data.z || [],
      colorscale: 'Viridis',
      hoverongaps: false,
    }];
    plotLayout.margin = { t: 10, b: 40, l: 50, r: 10 };
  } else if (isHistogram && chart.data?.bin_edges && chart.data?.counts) {
    const { bin_edges, counts } = chart.data;
    const x = bin_edges.slice(0, -1).map((v: number, i: number) => (v + bin_edges[i + 1]) / 2);
    plotData = [{ type: 'bar', x, y: counts, marker: { color } }];
  } else if (isHistogram && chart.data?.values) {
    plotData = [{ type: 'histogram', x: chart.data.values.slice(0, 500), marker: { color }, nbinsx: 20 }];
  } else if (isBar && chart.data?.categories && chart.data?.counts) {
    plotData = [{ type: 'bar', x: chart.data.categories.slice(0, 10), y: chart.data.counts.slice(0, 10), marker: { color } }];
    plotLayout.xaxis = { ...plotLayout.xaxis, tickangle: -30 };
  } else if (isBox && chart.data) {
    const { min: mn, q1, median, q3, max: mx, outliers } = chart.data;
    plotData = [{
      type: 'box',
      q1: [q1], median: [median], q3: [q3],
      lowerfence: [mn], upperfence: [mx],
      y: outliers?.length ? outliers : undefined,
      boxpoints: outliers?.length ? 'outliers' : false,
      marker: { color },
    }];
  } else if (isLine && chart.data) {
    plotData = [{
      type: 'scatter',
      mode: 'lines',
      x: chart.data.dates || [],
      y: chart.data.values || [],
      line: { color, width: 2 },
    }];
  } else if (chart.data?.x || chart.data?.y) {
    plotData = [{
      type: chart.type || 'bar',
      x: chart.data.x || [],
      y: chart.data.y || [],
      marker: { color },
    }];
  }

  if (plotData.length === 0) return null;

  return (
    <motion.div
      className="glass-card"
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.07 }}
      style={{ padding: '16px 18px' }}
    >
      <div style={{ fontWeight: 700, fontSize: '0.8rem', marginBottom: 12, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <span>{chart.title}</span>
        <span className="badge" style={{ background: `${color}20`, color, border: `1px solid ${color}30`, fontSize: '0.6rem' }}>
          {chart.type}
        </span>
      </div>
      <div style={{ height: 140 }}>
        <Plot
          data={plotData}
          layout={plotLayout}
          useResizeHandler
          style={{ width: '100%', height: '100%' }}
          config={{ displayModeBar: false }}
        />
      </div>
      {chart.ai_explanation && (
        <p style={{ fontSize: '0.68rem', color: 'var(--color-text-muted)', marginTop: 8, lineHeight: 1.5 }}>
          🧠 {chart.ai_explanation}
        </p>
      )}
    </motion.div>
  );
}

function EmptyCard({ icon, title, description, linkTo, linkLabel }: any) {
  return (
    <div className="glass-card" style={{ padding: '48px 32px', textAlign: 'center' }}>
      <div style={{ display: 'flex', justifyContent: 'center', marginBottom: 16 }}>{icon}</div>
      <h3 style={{ fontWeight: 700, marginBottom: 8, fontSize: '1rem' }}>{title}</h3>
      <p style={{ color: 'var(--color-text-secondary)', fontSize: '0.85rem', marginBottom: 20 }}>{description}</p>
      {linkTo && (
        <Link to={linkTo} className="btn btn-primary" style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: '0.85rem' }}>
          <Zap size={14} /> {linkLabel}
        </Link>
      )}
    </div>
  );
}

function EmptyDashboard({ projectId, onRefresh }: { projectId: number; onRefresh: () => void }) {
  return (
    <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }}>
      <div className="glass-card" style={{ padding: '80px 32px', textAlign: 'center', maxWidth: 600, margin: '0 auto' }}>
        <div style={{ width: 80, height: 80, borderRadius: '50%', background: 'rgba(79,70,229,0.1)', border: '1px solid rgba(79,70,229,0.2)', display: 'flex', alignItems: 'center', justifyContent: 'center', margin: '0 auto 28px' }}>
          <UploadCloud size={40} style={{ color: 'var(--color-primary)' }} />
        </div>
        <h2 style={{ fontSize: '1.8rem', fontWeight: 800, marginBottom: 12, letterSpacing: '-0.02em' }}>
          No Data Yet
        </h2>
        <p style={{ color: 'var(--color-text-secondary)', lineHeight: 1.7, fontSize: '0.95rem', marginBottom: 32 }}>
          Upload a dataset to activate the full AI pipeline — health scoring,
          EDA charts, insight generation, and forecasting will all run automatically.
        </p>
        <div style={{ display: 'flex', gap: 12, justifyContent: 'center' }}>
          <Link to={`/project/${projectId}/datasets`} className="btn btn-primary" style={{ display: 'inline-flex', alignItems: 'center', gap: 8 }}>
            <UploadCloud size={16} /> Upload Dataset
          </Link>
          <button onClick={onRefresh} className="btn btn-secondary" style={{ display: 'inline-flex', alignItems: 'center', gap: 8 }}>
            <RefreshCw size={16} /> Check Again
          </button>
        </div>
      </div>
    </motion.div>
  );
}

function DashboardSkeleton() {
  return (
    <div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 20, marginBottom: 32 }}>
        {[1, 2, 3, 4].map(i => (
          <div key={i} className="skeleton glass-card" style={{ height: 120 }} />
        ))}
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 360px', gap: 24 }}>
        <div className="skeleton" style={{ height: 400, borderRadius: 16 }} />
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          <div className="skeleton" style={{ height: 160, borderRadius: 14 }} />
          <div className="skeleton" style={{ height: 280, borderRadius: 14 }} />
        </div>
      </div>
    </div>
  );
}
