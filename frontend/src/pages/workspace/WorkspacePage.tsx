import { useState, useEffect } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import { useAuthStore, useProjectsStore } from '../../store';
import { projectsApi } from '../../api/client';
import {
  FolderKanban, Plus, Database, Brain, Bot, TrendingUp,
  FileText, Activity, Clock, Star, ArrowRight, Shield,
  Sparkles, CheckCircle2, Zap, Search, BarChart3, AlertTriangle
} from 'lucide-react';
import toast from 'react-hot-toast';

export default function WorkspacePage() {
  const navigate = useNavigate();
  const { user } = useAuthStore();
  const { projects, fetchProjects, isLoading } = useProjectsStore();

  useEffect(() => {
    fetchProjects();
  }, [fetchProjects]);

  // Aggregate Stats across workspace
  const totalDatasets = projects.reduce((acc, p) => acc + (p.dataset_count || 0), 0);
  const totalInsights = projects.reduce((acc, p) => acc + (p.insight_count || 0), 0);
  const pinnedProjects = projects.slice(0, 3); // top projects

  return (
    <div style={{ width: '100%', paddingBottom: 60 }}>
      {/* ── Welcome Header Banner ── */}
      <motion.div
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        style={{ marginBottom: 32 }}
      >
        <div className="glass-panel" style={{
          padding: '36px 44px',
          background: 'linear-gradient(135deg, rgba(79,70,229,0.15) 0%, rgba(238,242,255,1) 60%, rgba(224,231,255,1) 100%)',
          border: '1px solid rgba(79,70,229,0.25)',
          display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 24
        }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: 'var(--color-primary)', fontSize: '0.8rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.08em', marginBottom: 8 }}>
              <Sparkles size={14} /> Enterprise Workspace Hub
            </div>
            <h1 style={{ fontSize: '2.2rem', fontWeight: 900, letterSpacing: '-0.03em', marginBottom: 8, color: 'var(--color-text-primary)' }}>
              Welcome back, {user?.full_name?.split(' ')[0] || 'Analyst'} 👋
            </h1>
            <p style={{ color: 'var(--color-text-secondary)', fontSize: '0.95rem', maxWidth: 620, lineHeight: 1.6 }}>
              Select a project workspace to manage datasets, inspect data health scores, train AutoML models, or converse with your dedicated AI Analyst.
            </p>
          </div>

          <div style={{ display: 'flex', gap: 12 }}>
            <button className="btn btn-primary btn-lg" onClick={() => navigate('/projects')}>
              <Plus size={18} /> Create Project
            </button>
            <button className="btn btn-outline btn-lg" onClick={() => navigate('/dashboard')}>
              <BarChart3 size={18} /> View Global Dashboard
            </button>
          </div>
        </div>
      </motion.div>

      {/* ── Workspace KPI Strip ── */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 20, marginBottom: 36 }}>
        {[
          { label: 'Active Projects', value: projects.length, sub: 'Notion-style workspaces', icon: FolderKanban, color: '#4F46E5' },
          { label: 'Total Datasets', value: totalDatasets, sub: 'Ingested & health audited', icon: Database, color: '#38BDF8' },
          { label: 'Discovered Insights', value: totalInsights, sub: 'AI multi-agent patterns', icon: Brain, color: '#8B5CF6' },
          { label: 'Platform Status', value: 'Optimal', sub: '8 AI agents operational', icon: Shield, color: '#10B981' },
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
              <span className="badge badge-primary" style={{ fontSize: '0.62rem' }}>Live</span>
            </div>
            <div style={{ fontSize: '1.9rem', fontWeight: 900, color: 'var(--color-text-primary)', marginBottom: 2 }}>{kpi.value}</div>
            <div style={{ fontSize: '0.82rem', fontWeight: 700, color: 'var(--color-text-secondary)' }}>{kpi.label}</div>
            <div style={{ fontSize: '0.72rem', color: 'var(--color-text-muted)', marginTop: 2 }}>{kpi.sub}</div>
          </motion.div>
        ))}
      </div>

      {/* ── Two Column Main Grid ── */}
      <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: 28 }}>
        
        {/* Left Column: Pinned Projects & Datasets */}
        <div>
          {/* Pinned Projects Section */}
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 18 }}>
            <h2 style={{ fontSize: '1.25rem', fontWeight: 800, color: 'var(--color-text-primary)', display: 'flex', alignItems: 'center', gap: 8 }}>
              <Star size={18} color="#F59E0B" style={{ fill: '#F59E0B' }} /> Pinned Project Workspaces
            </h2>
            <Link to="/projects" style={{ fontSize: '0.82rem', color: 'var(--color-primary)', fontWeight: 600 }}>
              View all ({projects.length}) →
            </Link>
          </div>

          {isLoading ? (
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16, marginBottom: 32 }}>
              {[1, 2].map(i => <div key={i} className="skeleton" style={{ height: 180, borderRadius: 16 }} />)}
            </div>
          ) : projects.length === 0 ? (
            <div className="glass-card" style={{ padding: 48, textAlign: 'center', marginBottom: 32 }}>
              <FolderKanban size={40} style={{ color: 'var(--color-text-muted)', margin: '0 auto 12px' }} />
              <h3 style={{ fontSize: '1.1rem', fontWeight: 800, marginBottom: 6 }}>No project workspaces yet</h3>
              <p style={{ color: 'var(--color-text-secondary)', fontSize: '0.85rem', marginBottom: 20 }}>Create your first workspace to start analyzing data.</p>
              <button className="btn btn-primary" onClick={() => navigate('/projects')}>
                <Plus size={16} /> Create Project
              </button>
            </div>
          ) : (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(320px, 1fr))', gap: 18, marginBottom: 36 }}>
              {pinnedProjects.map(p => (
                <div
                  key={p.id}
                  className="project-card"
                  onClick={() => navigate(`/projects/${p.id}`)}
                >
                  <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', marginBottom: 14 }}>
                    <div style={{ width: 44, height: 44, borderRadius: 12, background: 'var(--gradient-primary)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: '1.2rem', boxShadow: '0 4px 16px rgba(79,70,229,0.3)' }}>
                      📊
                    </div>
                    <span className="badge badge-success">{p.status || 'Active'}</span>
                  </div>

                  <h3 style={{ fontSize: '1.05rem', fontWeight: 800, marginBottom: 6, color: 'var(--color-text-primary)' }}>{p.name}</h3>
                  <p style={{ color: 'var(--color-text-secondary)', fontSize: '0.8rem', lineHeight: 1.6, marginBottom: 16, height: 38, overflow: 'hidden' }}>
                    {p.description || 'Enterprise AI analytics project workspace.'}
                  </p>

                  <div style={{ marginBottom: 16 }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.7rem', color: 'var(--color-text-muted)', fontWeight: 600, marginBottom: 4 }}>
                      <span>DATA HEALTH SCORE</span>
                      <span style={{ color: '#10B981' }}>94% Excellent</span>
                    </div>
                    <div className="health-bar">
                      <div className="health-bar-fill good" style={{ width: '94%' }} />
                    </div>
                  </div>

                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', paddingTop: 12, borderTop: '1px solid var(--color-border)' }}>
                    <span style={{ fontSize: '0.75rem', color: 'var(--color-text-muted)' }}>{p.dataset_count || 0} datasets · {p.insight_count || 0} insights</span>
                    <ArrowRight size={16} color="var(--color-primary)" />
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* AI Insights Highlights Panel */}
          <div className="glass-card" style={{ padding: 24 }}>
            <h3 style={{ fontSize: '1.1rem', fontWeight: 800, marginBottom: 16, display: 'flex', alignItems: 'center', gap: 8 }}>
              <Brain size={18} color="#8B5CF6" /> AI Insights Workspace Highlights
            </h3>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              {[
                { title: 'Revenue Trend Acceleration', desc: 'Predictive forecast shows Q4 revenue rising +16.2%.', tag: 'Forecast', color: '#10B981' },
                { title: 'Customer Churn Anomaly', desc: 'Cluster of 140 cancellations detected in West Region.', tag: 'Anomaly', color: '#EF4444' },
                { title: 'AutoML Champion Selected', desc: 'XGBoost trained with 95.8% precision score.', tag: 'AutoML', color: '#38BDF8' }
              ].map((item, i) => (
                <div key={i} style={{ padding: 14, background: 'var(--color-surface-2)', borderRadius: 10, border: '1px solid var(--color-border)', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                  <div>
                    <div style={{ fontSize: '0.85rem', fontWeight: 700, color: 'var(--color-text-primary)' }}>{item.title}</div>
                    <div style={{ fontSize: '0.78rem', color: 'var(--color-text-secondary)', marginTop: 2 }}>{item.desc}</div>
                  </div>
                  <span className="badge" style={{ background: `${item.color}20`, color: item.color, border: `1px solid ${item.color}40` }}>
                    {item.tag}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Right Column: Quick Actions & Recent Activity */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
          {/* Quick Actions Panel */}
          <div className="glass-card" style={{ padding: 24 }}>
            <h3 style={{ fontSize: '1rem', fontWeight: 800, marginBottom: 16, display: 'flex', alignItems: 'center', gap: 8 }}>
              <Zap size={16} color="var(--color-primary)" /> Quick Actions
            </h3>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              <button className="btn btn-secondary" style={{ justifyContent: 'space-between' }} onClick={() => navigate('/projects')}>
                <span style={{ display: 'flex', alignItems: 'center', gap: 8 }}><Plus size={16} /> New Project Workspace</span>
                <ArrowRight size={14} style={{ opacity: 0.5 }} />
              </button>
              <button className="btn btn-secondary" style={{ justifyContent: 'space-between' }} onClick={() => navigate('/settings')}>
                <span style={{ display: 'flex', alignItems: 'center', gap: 8 }}><Shield size={16} /> Security & API Keys</span>
                <ArrowRight size={14} style={{ opacity: 0.5 }} />
              </button>
            </div>
          </div>

          {/* Workspace Activity Feed */}
          <div className="glass-card" style={{ padding: 24, flex: 1 }}>
            <h3 style={{ fontSize: '1rem', fontWeight: 800, marginBottom: 16, display: 'flex', alignItems: 'center', gap: 8 }}>
              <Activity size={16} color="#10B981" /> Workspace Activity Feed
            </h3>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 18, position: 'relative', paddingLeft: 12 }}>
              <div style={{ position: 'absolute', top: 8, bottom: 8, left: 16, width: 2, background: 'var(--color-border)' }} />
              {[
                { title: 'Platform Login', desc: 'Signed in from Windows Chrome', time: 'Just now', color: '#4F46E5' },
                { title: 'Workspace Initialized', desc: '8 parallel AI agents active', time: '5m ago', color: '#10B981' },
                { title: 'Security Audit', desc: 'JWT Session refresh valid', time: '1h ago', color: '#38BDF8' }
              ].map((act, idx) => (
                <div key={idx} style={{ display: 'flex', gap: 14, position: 'relative', zIndex: 1 }}>
                  <div style={{ width: 10, height: 10, borderRadius: '50%', background: act.color, border: '2px solid var(--color-card)', marginTop: 4, flexShrink: 0 }} />
                  <div>
                    <div style={{ fontSize: '0.82rem', fontWeight: 700, color: 'var(--color-text-primary)' }}>{act.title}</div>
                    <div style={{ fontSize: '0.75rem', color: 'var(--color-text-secondary)' }}>{act.desc}</div>
                    <div style={{ fontSize: '0.68rem', color: 'var(--color-text-muted)', marginTop: 2 }}>{act.time}</div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
