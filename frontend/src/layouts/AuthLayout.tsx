import { Outlet, Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import { Zap, Brain, Bot, TrendingUp, Shield, CheckCircle2, ArrowLeft, BarChart3, Activity } from 'lucide-react';

const FEATURES = [
  { icon: Brain,      text: 'Autonomous multi-agent insight discovery' },
  { icon: Bot,        text: 'AutoML benchmark engine across 4 algorithms' },
  { icon: TrendingUp, text: 'Prophet + ARIMA predictive time-series forecasting' },
  { icon: Shield,     text: '6-dimensional enterprise data health scoring' },
];

export default function AuthLayout() {
  return (
    <div style={{ minHeight: '100vh', display: 'flex', flexWrap: 'wrap', background: 'var(--color-bg)', position: 'relative', overflowX: 'hidden' }}>

      {/* Ambient background glows */}
      <div style={{ position: 'absolute', top: '10%', left: '15%', width: 650, height: 650, background: 'radial-gradient(circle, rgba(99,102,241,0.14) 0%, transparent 70%)', pointerEvents: 'none' }} />
      <div style={{ position: 'absolute', bottom: '10%', right: '10%', width: 450, height: 450, background: 'radial-gradient(circle, rgba(56,189,248,0.1) 0%, transparent 70%)', pointerEvents: 'none' }} />
      <div className="hero-grid-bg" style={{ position: 'absolute', inset: 0, opacity: 0.5 }} />

      {/* ── Left Branding & Interactive Preview Panel ── */}
      <motion.div
        initial={{ opacity: 0, x: -30 }}
        animate={{ opacity: 1, x: 0 }}
        transition={{ duration: 0.55, ease: [0.0, 0, 0.2, 1] }}
        style={{
          flex: 1,
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'space-between',
          padding: '48px 60px',
          borderRight: '1px solid var(--color-border)',
          background: 'linear-gradient(135deg, rgba(17,24,39,0.95) 0%, rgba(15,23,42,0.95) 100%)',
          position: 'relative',
          minWidth: 480,
        }}
      >
        <div>
          {/* Back to Home Link */}
          <Link
            to="/"
            style={{ display: 'inline-flex', alignItems: 'center', gap: 8, color: 'var(--color-text-muted)', fontSize: '0.84rem', fontWeight: 600, textDecoration: 'none', transition: 'color 0.15s', marginBottom: 40 }}
            onMouseEnter={e => (e.currentTarget.style.color = 'var(--color-text-primary)')}
            onMouseLeave={e => (e.currentTarget.style.color = 'var(--color-text-muted)')}
          >
            <ArrowLeft size={15} /> Back to homepage
          </Link>

          {/* Logo */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 40 }}>
            <div style={{ width: 44, height: 44, borderRadius: 12, background: 'var(--gradient-primary)', display: 'flex', alignItems: 'center', justifyContent: 'center', boxShadow: '0 4px 16px rgba(79,70,229,0.35)' }}>
              <Zap size={22} color="white" />
            </div>
            <div>
              <div style={{ fontFamily: "'Plus Jakarta Sans',sans-serif", fontSize: '1.25rem', fontWeight: 900, letterSpacing: '-0.02em', color: '#F8FAFC' }}>
                InsightForge <span style={{ color: 'var(--color-primary-light)' }}>AI</span>
              </div>
              <div style={{ fontSize: '0.62rem', color: 'var(--color-text-muted)', fontWeight: 700, letterSpacing: '0.12em', textTransform: 'uppercase' }}>
                Enterprise AI BI Platform
              </div>
            </div>
          </div>

          {/* Headline */}
          <h2 style={{ fontFamily: "'Plus Jakarta Sans',sans-serif", fontSize: 'clamp(1.8rem, 2.8vw, 2.6rem)', fontWeight: 900, letterSpacing: '-0.03em', lineHeight: 1.18, marginBottom: 20, color: '#F8FAFC' }}>
            <span className="gradient-text">Autonomous AI</span><br />
            Business Intelligence<br />
            Built for Scale.
          </h2>

          <p style={{ color: 'var(--color-text-secondary)', fontSize: '0.95rem', lineHeight: 1.7, maxWidth: 440, marginBottom: 36 }}>
            Upload raw business data and watch 8 specialized AI agents analyze, forecast, and generate board-ready reports in under 30 seconds.
          </p>

          {/* Floating KPI Cards Interactive Preview */}
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14, marginBottom: 40 }}>
            <div style={{ background: '#151C32', border: '1px solid var(--color-border)', borderRadius: 12, padding: 16 }}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 8 }}>
                <span style={{ fontSize: '0.72rem', color: 'var(--color-text-muted)', fontWeight: 600 }}>CONFIDENCE SCORE</span>
                <Brain size={14} color="#6366F1" />
              </div>
              <div style={{ fontSize: '1.4rem', fontWeight: 900, color: '#F8FAFC' }}>98.4%</div>
              <div style={{ fontSize: '0.7rem', color: '#10B981', fontWeight: 600, marginTop: 2 }}>High statistical significance</div>
            </div>

            <div style={{ background: '#151C32', border: '1px solid var(--color-border)', borderRadius: 12, padding: 16 }}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 8 }}>
                <span style={{ fontSize: '0.72rem', color: 'var(--color-text-muted)', fontWeight: 600 }}>BEST ML MODEL</span>
                <Bot size={14} color="#10B981" />
              </div>
              <div style={{ fontSize: '1.4rem', fontWeight: 900, color: '#F8FAFC' }}>XGBoost</div>
              <div style={{ fontSize: '0.7rem', color: '#38BDF8', fontWeight: 600, marginTop: 2 }}>Winner across 4 algorithms</div>
            </div>
          </div>

          {/* Feature Bullets */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            {FEATURES.map(({ icon: Icon, text }) => (
              <div key={text} style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                <div style={{ width: 32, height: 32, borderRadius: 10, background: 'rgba(79,70,229,0.15)', border: '1px solid rgba(79,70,229,0.3)', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
                  <Icon size={16} style={{ color: 'var(--color-primary)' }} />
                </div>
                <span style={{ color: 'var(--color-text-secondary)', fontSize: '0.88rem', fontWeight: 500 }}>{text}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Footer stat */}
        <div style={{ display: 'flex', gap: 36, paddingTop: 32, borderTop: '1px solid var(--color-border)' }}>
          {[
            { v: '< 30s', l: 'Insight Discovery' },
            { v: '4 Models', l: 'AutoML Benchmarking' },
            { v: '8 Agents', l: 'Parallel Execution' },
          ].map(({ v, l }) => (
            <div key={l}>
              <div style={{ fontFamily: "'Plus Jakarta Sans',sans-serif", fontSize: '1.4rem', fontWeight: 900, color: '#F8FAFC' }}>{v}</div>
              <div style={{ fontSize: '0.72rem', color: 'var(--color-text-muted)', fontWeight: 600 }}>{l}</div>
            </div>
          ))}
        </div>
      </motion.div>

      {/* ── Right Form Container ── */}
      <motion.div
        initial={{ opacity: 0, x: 30 }}
        animate={{ opacity: 1, x: 0 }}
        transition={{ duration: 0.55, delay: 0.1, ease: [0.0, 0, 0.2, 1] }}
        style={{
          width: '100%', maxWidth: 520,
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          padding: '48px 40px',
          flexShrink: 0,
          margin: '0 auto',
        }}
      >
        <div style={{ width: '100%' }}>
          <Outlet />
        </div>
      </motion.div>
    </div>
  );
}
