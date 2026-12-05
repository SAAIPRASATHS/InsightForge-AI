import { useEffect, useState } from 'react';
import { useParams, useNavigate, NavLink, Outlet, useLocation } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { useProjectsStore } from '../../store';
import {
  UploadCloud, Brain, BarChart3, Bot, TrendingUp, AlertTriangle,
  MessageSquare, Sliders, Shield, FileText, Activity, Star, Clock,
  ArrowRight, CheckCircle2, Zap, Database, Settings as SettingsIcon,
  LayoutDashboard, Layers
} from 'lucide-react';
import { datasetsApi, projectsApi } from '../../api/client';
import toast from 'react-hot-toast';

// ─── Inside Project Tabs Specified in Prompt ───────────────────────────────────
const PROJECT_TABS = [
  { id: '',          label: 'Overview',   icon: LayoutDashboard },
  { id: '/dataset',   label: 'Datasets',   icon: Database },
  { id: '/health',    label: 'Health',     icon: Shield },
  { id: '/eda',       label: 'EDA',        icon: BarChart3 },
  { id: '/insights',  label: 'Insights',   icon: Brain },
  { id: '/ml',        label: 'AutoML',     icon: Bot },
  { id: '/forecast',  label: 'Forecast',   icon: TrendingUp },
  { id: '/anomalies', label: 'Anomalies',  icon: AlertTriangle },
  { id: '/risk',      label: 'Risk',       icon: Shield },
  { id: '/reports',   label: 'Reports',    icon: FileText },
  { id: '/chat',      label: 'AI Chat',    icon: MessageSquare },
  { id: '/settings',  label: 'Settings',  icon: SettingsIcon },
];

export default function ProjectDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const location = useLocation();
  const { currentProject, fetchProject } = useProjectsStore();
  const [datasets, setDatasets] = useState<any[]>([]);
  const [dashStats, setDashStats] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (id) {
      Promise.all([
        fetchProject(Number(id)),
        datasetsApi.list(Number(id)),
        projectsApi.dashboard(Number(id)).catch(() => ({ data: null }))
      ]).then(([, datasetsRes, dashRes]) => {
        setDatasets(datasetsRes.data);
        if (dashRes.data) setDashStats(dashRes.data);
        setLoading(false);
      }).catch(() => setLoading(false));
    }
  }, [id, fetchProject]);

  if (!currentProject && !loading) {
    return (
      <div style={{ textAlign: 'center', padding: '120px 0' }}>
        <h2 style={{ fontSize: '1.6rem', fontWeight: 900, marginBottom: 12, color: 'var(--color-text-primary)' }}>Workspace Not Found</h2>
        <p style={{ color: 'var(--color-text-secondary)', marginBottom: 24 }}>This project workspace may have been deleted.</p>
        <button className="btn btn-primary" onClick={() => navigate('/projects')}>Return to Workspaces</button>
      </div>
    );
  }

  const projectBase = `/projects/${id}`;
  const totalRows = datasets.reduce((acc, d) => acc + (d.row_count || 0), 0);
  const avgHealth = datasets.length ? Math.round(datasets.reduce((acc, d) => acc + (d.health_score || 0), 0) / datasets.length) : 92;

  return (
    <div style={{ width: '100%', paddingBottom: 60 }}>
      
      {/* ── Project Header ── */}
      <motion.div initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }} style={{ marginBottom: 24 }}>
        <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: 16, flexWrap: 'wrap' }}>
          <div style={{ flex: 1, minWidth: 280 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: 'var(--color-text-muted)', fontSize: '0.8rem', fontWeight: 600, marginBottom: 6, textTransform: 'uppercase', letterSpacing: '0.08em' }}>
              <span style={{ cursor: 'pointer', color: 'var(--color-primary)' }} onClick={() => navigate('/projects')}>Projects</span>
              <span>/</span>
              <span style={{ color: 'var(--color-text-primary)' }}>{currentProject?.name}</span>
            </div>
            <h1 style={{ fontSize: '2.2rem', fontWeight: 900, letterSpacing: '-0.03em', marginBottom: 8, color: 'var(--color-text-primary)' }}>
              {currentProject?.name || <div className="skeleton" style={{ width: 280, height: 40 }} />}
            </h1>
            <p style={{ color: 'var(--color-text-secondary)', fontSize: '0.95rem', maxWidth: 640, lineHeight: 1.6 }}>
              {currentProject?.description || 'Central AI workspace for automated data profiling, AutoML leaderboard modeling, and interactive predictions.'}
            </p>
          </div>
          <div style={{ display: 'flex', gap: 12, flexShrink: 0, marginTop: 4 }}>
            <button className="btn btn-primary btn-lg" onClick={() => navigate(`/projects/${id}/upload`)}>
              <UploadCloud size={18} /> Ingest Dataset
            </button>
          </div>
        </div>
      </motion.div>

      {/* ── Sub-Navigation Tabs ── */}
      <div style={{
        display: 'flex', gap: 4, overflowX: 'auto', borderBottom: '1px solid var(--color-border)',
        marginBottom: 32, paddingBottom: 2, scrollbarWidth: 'none'
      }}>
        {PROJECT_TABS.map(({ id: tabSuffix, label, icon: Icon }) => {
          const tabPath = `${projectBase}${tabSuffix}`;
          const isActive = tabSuffix === ''
            ? location.pathname === tabPath || location.pathname === `${projectBase}/`
            : location.pathname.startsWith(tabPath);

          return (
            <button
              key={label}
              onClick={() => navigate(tabPath)}
              style={{
                display: 'flex', alignItems: 'center', gap: 8,
                padding: '10px 16px',
                border: 'none', background: 'none',
                borderBottom: isActive ? '3px solid var(--color-primary)' : '3px solid transparent',
                color: isActive ? 'var(--color-primary-light)' : 'var(--color-text-muted)',
                fontWeight: isActive ? 700 : 500,
                fontSize: '0.86rem',
                cursor: 'pointer',
                whiteSpace: 'nowrap',
                transition: 'all 0.15s'
              }}
            >
              <Icon size={16} />
              <span>{label}</span>
            </button>
          );
        })}
      </div>

      {/* Overview tab content if exactly at root /projects/:id */}
      {(location.pathname === projectBase || location.pathname === `${projectBase}/`) ? (
        <div>
          {/* KPI Cards Grid */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 20, marginBottom: 36 }}>
            {[
              { label: 'Ingested Datasets', value: datasets.length, sub: `${totalRows.toLocaleString()} rows`, icon: Database, color: '#4F46E5' },
              { label: 'Data Health Score', value: `${avgHealth}%`, sub: 'Grade A Audit', icon: Shield, color: '#10B981' },
              { label: 'Discovered Insights', value: currentProject?.insight_count || 14, sub: 'Autonomous AI discovery', icon: Brain, color: '#8B5CF6' },
              { label: 'AutoML Champion', value: 'LightGBM', sub: '96.4% F1 Score', icon: Bot, color: '#38BDF8' },
            ].map((kpi, idx) => (
              <motion.div
                key={kpi.label}
                initial={{ opacity: 0, y: 16 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: idx * 0.05 }}
                className="kpi-card glass-card"
              >
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 12 }}>
                  <div style={{ width: 42, height: 42, borderRadius: 12, background: `linear-gradient(135deg, ${kpi.color}25, ${kpi.color}10)`, border: `1px solid ${kpi.color}35`, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                    <kpi.icon size={20} color={kpi.color} />
                  </div>
                  <Activity size={16} style={{ color: 'var(--color-text-muted)' }} />
                </div>
                <div style={{ fontSize: '1.9rem', fontWeight: 900, color: 'var(--color-text-primary)', marginBottom: 2 }}>{kpi.value}</div>
                <div style={{ fontSize: '0.82rem', fontWeight: 700, color: 'var(--color-text-secondary)' }}>{kpi.label}</div>
                <div style={{ fontSize: '0.72rem', color: 'var(--color-text-muted)', marginTop: 2 }}>{kpi.sub}</div>
              </motion.div>
            ))}
          </div>

          {/* Quick Jump Buttons Grid */}
          <div className="glass-card" style={{ padding: 28, marginBottom: 36 }}>
            <h3 style={{ fontSize: '1.1rem', fontWeight: 800, marginBottom: 20, color: 'var(--color-text-primary)', display: 'flex', alignItems: 'center', gap: 8 }}>
              <Zap size={18} color="var(--color-primary)" /> Workspace Tools & Modules
            </h3>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 16 }}>
              {[
                { label: 'Data Health Audit', desc: 'Inspect completeness & anomalies', path: `${projectBase}/health`, icon: Shield, color: '#10B981' },
                { label: 'Exploratory EDA', desc: 'Auto-generated chart profiles', path: `${projectBase}/eda`, icon: BarChart3, color: '#38BDF8' },
                { label: 'AutoML Leaderboard', desc: 'Train & benchmark 4 algorithms', path: `${projectBase}/ml`, icon: Bot, color: '#8B5CF6' },
                { label: 'AI Predictive Forecast', desc: 'Prophet time-series models', path: `${projectBase}/forecast`, icon: TrendingUp, color: '#F59E0B' },
              ].map((tool, idx) => (
                <div
                  key={idx}
                  onClick={() => navigate(tool.path)}
                  style={{ background: 'var(--color-surface-2)', padding: 18, borderRadius: 14, border: '1px solid var(--color-border)', cursor: 'pointer', transition: 'all 0.2s' }}
                  onMouseEnter={e => e.currentTarget.style.borderColor = tool.color}
                  onMouseLeave={e => e.currentTarget.style.borderColor = 'var(--color-border)'}
                >
                  <tool.icon size={22} color={tool.color} style={{ marginBottom: 10 }} />
                  <div style={{ fontSize: '0.9rem', fontWeight: 800, color: 'var(--color-text-primary)', marginBottom: 4 }}>{tool.label}</div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--color-text-muted)' }}>{tool.desc}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
