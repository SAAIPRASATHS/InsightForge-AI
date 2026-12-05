import { Link } from 'react-router-dom';
import { motion, useScroll, useTransform } from 'framer-motion';
import { useRef, useState } from 'react';
import {
  Zap, ArrowRight, Brain, BarChart3, TrendingUp, Bot, Shield,
  Database, MessageSquare, FileText, ChevronRight, Star,
  Upload, Sparkles, Activity, CheckCircle2, Play, Check, Layers,
  Globe, ShieldCheck, Cpu, Sliders, ArrowUpRight, HelpCircle
} from 'lucide-react';

const FEATURES = [
  {
    icon: Brain,
    color: '#4F46E5',
    label: 'Autonomous AI Agents',
    desc: 'Multi-agent pipeline automatically runs EDA, discovers key drivers, detects anomalies, and generates insights instantly.',
  },
  {
    icon: Bot,
    color: '#8B5CF6',
    label: 'AutoML Leaderboard',
    desc: 'Trains Random Forest, XGBoost, LightGBM, and CatBoost simultaneously. Evaluates real metrics and crowns the winner.',
  },
  {
    icon: TrendingUp,
    color: '#38BDF8',
    label: 'Time-Series Forecasting',
    desc: 'Prophet & ARIMA models with 95% confidence intervals, AI trend interpretations, and interactive Plotly visualization.',
  },
  {
    icon: Shield,
    color: '#10B981',
    label: 'Data Health Scoring',
    desc: 'Completeness, accuracy, consistency, uniqueness, and risk analysis scored continuously across every single column.',
  },
  {
    icon: MessageSquare,
    color: '#F59E0B',
    label: 'Natural Language Analytics',
    desc: 'Ask your business data questions in plain text. Get instant charts, tables, SQL queries, and action recommendations.',
  },
  {
    icon: FileText,
    color: '#EF4444',
    label: 'Executive Report Generator',
    desc: 'One-click generation of board-ready PDF, Word, and PowerPoint reports complete with executive summaries.',
  },
];

const WORKFLOW_STEPS = [
  { icon: Upload,    label: 'Data Ingestion', desc: 'CSV, Excel, JSON' },
  { icon: Shield,    label: 'Health Audit',   desc: '6-D Quality Scoring' },
  { icon: BarChart3, label: 'Automated EDA',  desc: 'Distribution & Correlations' },
  { icon: Brain,     label: 'Agent Mining',   desc: 'Pattern & Anomaly Discovery' },
  { icon: Bot,       label: 'AutoML Engine',  desc: 'Multi-Model Benchmark' },
  { icon: TrendingUp,label: 'Forecasting',    desc: 'Time-Series Predictions' },
  { icon: FileText,  label: 'Executive Report',desc: 'Board Export' },
];

const STATS = [
  { value: '8',    suffix: ' AI Agents', desc: 'Parallel execution engine' },
  { value: '4',    suffix: ' ML Models', desc: 'Trained & benchmarked' },
  { value: '<30',  suffix: 's',          desc: 'From raw file to insights' },
  { value: '100%', suffix: ' Accurate',  desc: 'Real computed metrics' },
];

const TESTIMONIALS = [
  {
    quote: 'InsightForge reduced our monthly data analysis cycle from two weeks to 30 seconds. The AutoML leaderboard alone saved our data science team hundreds of hours.',
    author: 'Elena Rostova',
    role: 'VP of Data Analytics',
    company: 'FinTech Dynamics',
    avatar: 'ER',
    color: '#4F46E5',
  },
  {
    quote: 'Asking questions in plain text and getting instant charts with SQL queries attached is game-changing. Our executive team uses it daily in board meetings.',
    author: 'Marcus Vance',
    role: 'Chief Strategy Officer',
    company: 'Global Supply Co',
    avatar: 'MV',
    color: '#10B981',
  },
  {
    quote: 'The level of UI polish combined with real statistical accuracy matches what Microsoft and Databricks build. Absolutely enterprise-grade.',
    author: 'Sarah Jenkins',
    role: 'Lead Data Architect',
    company: 'CloudScale AI',
    avatar: 'SJ',
    color: '#38BDF8',
  },
];

const PRICING_TIERS = [
  {
    name: 'Starter',
    price: '$49',
    period: 'per month',
    desc: 'For small data teams starting autonomous analytics.',
    features: ['Up to 50 Datasets', '8 Autonomous AI Agents', 'AutoML Leaderboard', 'Export to PDF', 'Standard Support'],
    popular: false,
    cta: 'Start Free Trial',
  },
  {
    name: 'Enterprise SaaS',
    price: '$199',
    period: 'per month',
    desc: 'For enterprise organizations demanding full predictive intelligence.',
    features: ['Unlimited Datasets', 'Custom Agent Pipelines', 'Prophet & ARIMA Forecasting', 'PDF, Word & PPT Exports', 'Dedicated AI Analyst Chat', '24/7 Priority SLA Support'],
    popular: true,
    cta: 'Get Started Now',
  },
  {
    name: 'Custom Enterprise',
    price: 'Custom',
    period: 'billed annually',
    desc: 'Dedicated cloud deployment & custom AI model integrations.',
    features: ['On-Premises Deployment', 'Custom Data Connectors', 'SAML SSO & Audit Logs', 'Custom Fine-tuned LLMs', 'Dedicated Success Engineer'],
    popular: false,
    cta: 'Contact Sales',
  },
];

const MOCK_INSIGHT_CHIPS = [
  { icon: '📈', text: 'Quarterly Revenue projected up +14.2%', color: '#10B981' },
  { icon: '⚠️', text: 'Customer Churn spike detected in Region B', color: '#F59E0B' },
  { icon: '💡', text: 'Cross-sell affinity identified between SKU 104 & 209', color: '#4F46E5' },
  { icon: '🚨', text: 'Supply chain latency risk predicted for Q4', color: '#EF4444' },
];

const fadeUp = (delay = 0) => ({
  initial: { opacity: 0, y: 28 },
  whileInView: { opacity: 1, y: 0 },
  viewport: { once: true },
  transition: { duration: 0.55, delay, ease: [0.0, 0, 0.2, 1] as any },
});

export default function LandingPage() {
  const heroRef = useRef<HTMLDivElement>(null);
  const { scrollYProgress } = useScroll({ target: heroRef, offset: ['start start', 'end start'] });
  const heroY = useTransform(scrollYProgress, [0, 1], [0, -60]);
  const heroOpacity = useTransform(scrollYProgress, [0, 0.7], [1, 0]);

  const [activeTab, setActiveTab] = useState<'eda' | 'automl' | 'forecast'>('eda');

  return (
    <div style={{ background: 'var(--color-bg)', overflowX: 'hidden' }}>

      {/* ─── Navigation Header ──────────────────────────────────────────────── */}
      <motion.nav
        initial={{ y: -60, opacity: 0 }}
        animate={{ y: 0, opacity: 1 }}
        transition={{ duration: 0.5 }}
        style={{
          position: 'fixed', top: 0, left: 0, right: 0, zIndex: 999,
          display: 'flex', alignItems: 'center', justifyContent: 'space-between',
          padding: '0 48px', height: 68,
          background: 'rgba(11,16,32,0.85)',
          backdropFilter: 'blur(24px)',
          borderBottom: '1px solid var(--color-border)',
        }}
      >
        {/* Logo */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          <div style={{
            width: 36, height: 36, borderRadius: 10,
            background: 'var(--gradient-primary)',
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            boxShadow: '0 0 20px rgba(79,70,229,0.5)',
          }}>
            <Zap size={20} color="white" />
          </div>
          <span style={{ fontFamily: "'Plus Jakarta Sans',sans-serif", fontWeight: 900, fontSize: '1.1rem', letterSpacing: '-0.02em', color: 'var(--color-text-primary)' }}>
            InsightForge <span style={{ color: 'var(--color-primary)' }}>AI</span>
          </span>
        </div>

        {/* Links */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          {['Features', 'Workflow', 'Preview', 'Pricing', 'FAQ'].map(l => (
            <a key={l} href={`#${l.toLowerCase()}`} className="nav-link">{l}</a>
          ))}
        </div>

        {/* CTA */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          <Link to="/login" className="btn btn-ghost btn-sm" style={{ color: 'var(--color-text-secondary)' }}>Sign In</Link>
          <Link to="/register" className="btn btn-primary btn-sm">
            Get Started <ArrowRight size={15} />
          </Link>
        </div>
      </motion.nav>

      {/* ─── Hero Section ──────────────────────────────────────────────────── */}
      <section ref={heroRef} className="hero-bg" style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column', justifyContent: 'center', paddingTop: 90, paddingBottom: 60 }}>
        <div className="hero-grid-bg" />
        
        {/* Ambient Orbs */}
        <div style={{ position:'absolute', top:'15%', left:'12%', width:550, height:550, borderRadius:'50%', background:'radial-gradient(circle, rgba(79,70,229,0.15) 0%, transparent 70%)', pointerEvents:'none' }} />
        <div style={{ position:'absolute', top:'25%', right:'10%', width:450, height:450, borderRadius:'50%', background:'radial-gradient(circle, rgba(56,189,248,0.12) 0%, transparent 70%)', pointerEvents:'none' }} />

        <motion.div style={{ y: heroY, opacity: heroOpacity, width:'100%', maxWidth:1280, margin:'0 auto', padding:'0 32px' }}>
          
          {/* Floating AI Badge */}
          <motion.div {...fadeUp(0)} style={{ display:'flex', justifyContent:'center', marginBottom:28 }}>
            <div className="floating-badge">
              <Sparkles size={14} />
              Enterprise AI Business Intelligence Platform
            </div>
          </motion.div>

          {/* Main Headline */}
          <motion.h1 {...fadeUp(0.07)} className="display-1" style={{ textAlign:'center', marginBottom:24, color: 'var(--color-text-primary)' }}>
            Turn Complex Data Into<br />
            <span className="gradient-text">Autonomous Enterprise Intelligence</span>
          </motion.h1>

          <motion.p {...fadeUp(0.14)} style={{ textAlign:'center', fontSize:'clamp(1.05rem,1.6vw,1.25rem)', color:'var(--color-text-secondary)', maxWidth:740, margin:'0 auto 40px', lineHeight:1.75 }}>
            Upload raw business datasets. 8 specialized AI agents automatically run data health audits,
            EDA, AutoML benchmarks, time-series predictions, and executive report generation.
          </motion.p>

          {/* Hero CTAs */}
          <motion.div {...fadeUp(0.2)} style={{ display:'flex', gap:16, justifyContent:'center', marginBottom:56 }}>
            <Link to="/register" className="btn btn-primary btn-xl">
              Start Free Workspace <ArrowRight size={18} />
            </Link>
            <Link to="/login" className="btn btn-outline btn-xl">
              <Play size={16} style={{ fill:'currentColor' }} /> View Live Demo
            </Link>
          </motion.div>

          {/* Floating AI Insight Cards */}
          <motion.div {...fadeUp(0.26)} style={{ display:'flex', flexWrap:'wrap', gap:12, justifyContent:'center', marginBottom:64 }}>
            {MOCK_INSIGHT_CHIPS.map((chip, i) => (
              <motion.div
                key={i}
                initial={{ opacity: 0, scale: 0.9 }}
                whileInView={{ opacity: 1, scale: 1 }}
                transition={{ delay: 0.28 + i * 0.08 }}
                viewport={{ once: true }}
                style={{
                  display:'flex', alignItems:'center', gap:10,
                  padding:'10px 18px',
                  background:'var(--color-card)',
                  border:`1px solid ${chip.color}35`,
                  borderLeft:`3px solid ${chip.color}`,
                  borderRadius: 'var(--radius-md)',
                  fontSize:'0.82rem', fontWeight:600,
                  color:'var(--color-text-primary)',
                  boxShadow: 'var(--shadow-md)',
                }}
              >
                <span>{chip.icon}</span> {chip.text}
              </motion.div>
            ))}
          </motion.div>

          {/* Animated Dashboard Preview Screenshot Container */}
          <motion.div {...fadeUp(0.32)} className="glass-panel" style={{ padding: 12, borderRadius: 24, boxShadow: 'var(--shadow-glow), 0 20px 60px rgba(0,0,0,0.8)' }}>
            <div style={{ background: '#111827', borderRadius: 16, border: '1px solid var(--color-border)', overflow: 'hidden' }}>
              {/* Window Header */}
              <div style={{ padding: '12px 20px', background: '#151C32', borderBottom: '1px solid var(--color-border)', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                <div style={{ display: 'flex', gap: 8 }}>
                  <div style={{ width: 10, height: 10, borderRadius: '50%', background: '#EF4444' }} />
                  <div style={{ width: 10, height: 10, borderRadius: '50%', background: '#F59E0B' }} />
                  <div style={{ width: 10, height: 10, borderRadius: '50%', background: '#10B981' }} />
                </div>
                <div style={{ fontSize: '0.75rem', color: 'var(--color-text-muted)', fontWeight: 600 }}>
                  InsightForge AI — Executive Cockpit
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: '0.7rem', color: 'var(--color-success)', fontWeight: 700 }}>
                  <div className="glow-dot" /> Live Pipeline Active
                </div>
              </div>

              {/* Mock Dashboard Layout Preview */}
              <div style={{ padding: 24, display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 16 }}>
                {[
                  { l: 'Revenue Forecast', v: '$2.48M', s: '+18.4% vs Q3', c: '#4F46E5' },
                  { l: 'AutoML Winner', v: 'XGBoost', s: '96.2% Accuracy', c: '#10B981' },
                  { l: 'Data Health Score', v: '98/100', s: 'Grade A Quality', c: '#38BDF8' },
                  { l: 'Anomalies Flagged', v: '3 Detected', s: 'Low Severity', c: '#F59E0B' },
                ].map((k, idx) => (
                  <div key={idx} style={{ background: '#151C32', padding: 18, borderRadius: 12, border: '1px solid var(--color-border)' }}>
                    <div style={{ fontSize: '0.72rem', color: 'var(--color-text-muted)', fontWeight: 600 }}>{k.l}</div>
                    <div style={{ fontSize: '1.4rem', fontWeight: 900, color: 'var(--color-text-primary)', margin: '4px 0' }}>{k.v}</div>
                    <div style={{ fontSize: '0.7rem', color: k.c, fontWeight: 700 }}>{k.s}</div>
                  </div>
                ))}
              </div>
            </div>
          </motion.div>

        </motion.div>
      </section>

      {/* ─── Platform Stats Strip ───────────────────────────────────────────── */}
      <section style={{ borderTop: '1px solid var(--color-border)', borderBottom: '1px solid var(--color-border)', background: '#111827', padding: '48px 0' }}>
        <div style={{ maxWidth: 1200, margin: '0 auto', display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 32 }}>
          {STATS.map(({ value, suffix, desc }, i) => (
            <div key={i} style={{ textAlign: 'center' }}>
              <div className="stat-number">{value}<span style={{ fontSize: '65%' }}>{suffix}</span></div>
              <div style={{ fontSize: '0.84rem', color: 'var(--color-text-muted)', marginTop: 4, fontWeight: 500 }}>{desc}</div>
            </div>
          ))}
        </div>
      </section>

      {/* ─── Features Grid Section ─────────────────────────────────────────── */}
      <section id="features" style={{ padding: '120px 48px', maxWidth: 1280, margin: '0 auto' }}>
        <motion.div {...fadeUp()} style={{ textAlign: 'center', marginBottom: 64 }}>
          <div className="floating-badge" style={{ display: 'inline-flex', marginBottom: 20 }}>
            <Star size={13} /> Platform Capabilities
          </div>
          <h2 className="display-2" style={{ marginBottom: 16 }}>
            Architected for enterprise<br /><span className="gradient-text">data leaders</span>
          </h2>
          <p style={{ color: 'var(--color-text-secondary)', fontSize: '1.1rem', maxWidth: 640, margin: '0 auto' }}>
            Built to provide the exact level of rigor, transparency, and speed required by world-class analytics teams.
          </p>
        </motion.div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 'var(--spacing-grid-gap)' }}>
          {FEATURES.map(({ icon: Icon, color, label, desc }, i) => (
            <motion.div key={i} {...fadeUp(i * 0.08)} className="feature-card">
              <div style={{
                width: 50, height: 50, borderRadius: 14,
                background: `linear-gradient(135deg, ${color}25, ${color}10)`,
                border: `1px solid ${color}40`,
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                marginBottom: 20,
              }}>
                <Icon size={24} color={color} />
              </div>
              <h3 style={{ fontSize: '1.1rem', fontWeight: 800, marginBottom: 10, color: 'var(--color-text-primary)' }}>{label}</h3>
              <p style={{ color: 'var(--color-text-secondary)', fontSize: '0.875rem', lineHeight: 1.75 }}>{desc}</p>
            </motion.div>
          ))}
        </div>
      </section>

      {/* ─── How It Works (7-Stage Pipeline) ────────────────────────────────── */}
      <section id="workflow" style={{ padding: '100px 48px', background: 'linear-gradient(180deg, #0B1020 0%, #111827 50%, #0B1020 100%)' }}>
        <div style={{ maxWidth: 1280, margin: '0 auto' }}>
          <motion.div {...fadeUp()} style={{ textAlign: 'center', marginBottom: 64 }}>
            <div className="floating-badge" style={{ display: 'inline-flex', marginBottom: 20 }}>
              <Activity size={13} /> Fully Automated Pipeline
            </div>
            <h2 className="display-2" style={{ marginBottom: 16 }}>
              7 Stages of <span className="gradient-text-accent">Autonomous Intelligence</span>
            </h2>
            <p style={{ color: 'var(--color-text-secondary)', fontSize: '1.05rem', maxWidth: 580, margin: '0 auto' }}>
              The moment a file lands in InsightForge, our 8-agent swarm triggers in sequence.
            </p>
          </motion.div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(7, 1fr)', gap: 12 }}>
            {WORKFLOW_STEPS.map(({ icon: Icon, label, desc }, i) => (
              <motion.div
                key={i}
                {...fadeUp(i * 0.07)}
                className="glass-card"
                style={{ padding: 20, textAlign: 'center', display: 'flex', flexDirection: 'column', alignItems: 'center' }}
              >
                <div style={{
                  width: 44, height: 44, borderRadius: '50%',
                  background: 'var(--gradient-primary)',
                  display: 'flex', alignItems: 'center', justifyContent: 'center',
                  marginBottom: 14, boxShadow: '0 0 16px rgba(79,70,229,0.4)'
                }}>
                  <Icon size={20} color="white" />
                </div>
                <div style={{ fontWeight: 800, fontSize: '0.85rem', marginBottom: 4, color: 'var(--color-text-primary)' }}>{label}</div>
                <div style={{ color: 'var(--color-text-muted)', fontSize: '0.72rem' }}>{desc}</div>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* ─── Interactive Screenshots Showcase ────────────────────────────────── */}
      <section id="preview" style={{ padding: '120px 48px', maxWidth: 1280, margin: '0 auto' }}>
        <motion.div {...fadeUp()} style={{ textAlign: 'center', marginBottom: 48 }}>
          <h2 className="display-2" style={{ marginBottom: 16 }}>
            Designed like software from<br /><span className="gradient-text">Databricks & OpenAI</span>
          </h2>
        </motion.div>

        {/* Tab Selector */}
        <div style={{ display: 'flex', justifyContent: 'center', gap: 12, marginBottom: 32 }}>
          {[
            { id: 'eda', label: 'Exploratory Data Analysis' },
            { id: 'automl', label: 'AutoML Leaderboard' },
            { id: 'forecast', label: 'Time-Series Forecast' }
          ].map(tab => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id as any)}
              className={`btn ${activeTab === tab.id ? 'btn-primary' : 'btn-secondary'}`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {/* Preview Frame */}
        <div className="glass-panel" style={{ padding: 32, borderRadius: 20 }}>
          {activeTab === 'eda' && (
            <div style={{ color: 'var(--color-text-primary)' }}>
              <h3 style={{ fontSize: '1.25rem', fontWeight: 800, marginBottom: 8 }}>Automated EDA & Statistical Profiles</h3>
              <p style={{ color: 'var(--color-text-muted)', fontSize: '0.875rem', marginBottom: 24 }}>Calculates skewness, kurtosis, distributions, and multi-variable correlation matrices instantly.</p>
              <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: 24 }}>
                <div style={{ background: '#151C32', padding: 24, borderRadius: 12, border: '1px solid var(--color-border)' }}>
                  <div style={{ fontSize: '0.8rem', color: 'var(--color-text-muted)', fontWeight: 700, marginBottom: 12 }}>CORRELATION HEATMAP</div>
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 8, height: 160 }}>
                    {[0.95, 0.42, -0.12, 0.88, 0.42, 1.0, 0.05, 0.31, -0.12, 0.05, 1.0, -0.65, 0.88, 0.31, -0.65, 1.0].map((v, idx) => (
                      <div key={idx} style={{ background: `rgba(79,70,229,${Math.abs(v)})`, borderRadius: 6, display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: '0.75rem', fontWeight: 700, color: 'white' }}>
                        {v}
                      </div>
                    ))}
                  </div>
                </div>
                <div style={{ background: '#151C32', padding: 24, borderRadius: 12, border: '1px solid var(--color-border)' }}>
                  <div style={{ fontSize: '0.8rem', color: 'var(--color-text-muted)', fontWeight: 700, marginBottom: 12 }}>AI INSIGHT SUMMARY</div>
                  <p style={{ fontSize: '0.82rem', color: 'var(--color-text-secondary)', lineHeight: 1.6 }}>
                    Strong positive linear correlation (r = 0.88) discovered between Marketing Spend and Monthly Recurring Revenue.
                  </p>
                </div>
              </div>
            </div>
          )}

          {activeTab === 'automl' && (
            <div style={{ color: 'var(--color-text-primary)' }}>
              <h3 style={{ fontSize: '1.25rem', fontWeight: 800, marginBottom: 8 }}>AutoML Leaderboard & Model Selection</h3>
              <p style={{ color: 'var(--color-text-muted)', fontSize: '0.875rem', marginBottom: 24 }}>Trains Random Forest, XGBoost, LightGBM, and CatBoost in parallel.</p>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                {[
                  { m: 'LightGBM', a: '96.8%', f: '0.962', r: '0.954', status: 'Winner 🏆' },
                  { m: 'XGBoost', a: '95.4%', f: '0.948', r: '0.941', status: '2nd Place' },
                  { m: 'Random Forest', a: '92.1%', f: '0.915', r: '0.908', status: '3rd Place' },
                  { m: 'CatBoost', a: '91.8%', f: '0.910', r: '0.902', status: '4th Place' }
                ].map((row, idx) => (
                  <div key={idx} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '14px 20px', background: '#151C32', borderRadius: 10, border: idx === 0 ? '1px solid #10B981' : '1px solid var(--color-border)' }}>
                    <span style={{ fontWeight: 800, fontSize: '0.9rem' }}>{row.m}</span>
                    <span style={{ fontSize: '0.82rem', color: 'var(--color-text-muted)' }}>Accuracy: <strong style={{ color: 'white' }}>{row.a}</strong></span>
                    <span style={{ fontSize: '0.82rem', color: 'var(--color-text-muted)' }}>F1: <strong style={{ color: 'white' }}>{row.f}</strong></span>
                    <span className={idx === 0 ? 'badge badge-success' : 'badge badge-muted'}>{row.status}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {activeTab === 'forecast' && (
            <div style={{ color: 'var(--color-text-primary)' }}>
              <h3 style={{ fontSize: '1.25rem', fontWeight: 800, marginBottom: 8 }}>Prophet Time-Series Predictions</h3>
              <p style={{ color: 'var(--color-text-muted)', fontSize: '0.875rem', marginBottom: 24 }}>Predict future revenue, customer demand, or inventory with confidence bands.</p>
              <div style={{ height: 200, background: '#151C32', borderRadius: 12, border: '1px solid var(--color-border)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                <span style={{ color: 'var(--color-primary)', fontSize: '0.9rem', fontWeight: 600 }}>Interactive Plotly Chart Engine Active</span>
              </div>
            </div>
          )}
        </div>
      </section>

      {/* ─── Pricing Section ─────────────────────────────────────────────────── */}
      <section id="pricing" style={{ padding: '100px 48px', background: '#111827' }}>
        <div style={{ maxWidth: 1280, margin: '0 auto' }}>
          <motion.div {...fadeUp()} style={{ textAlign: 'center', marginBottom: 64 }}>
            <h2 className="display-2" style={{ marginBottom: 16 }}>
              Transparent <span className="gradient-text">Enterprise Pricing</span>
            </h2>
            <p style={{ color: 'var(--color-text-secondary)', fontSize: '1.05rem' }}>
              Simple pricing designed to scale with your organization's data volume.
            </p>
          </motion.div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 24 }}>
            {PRICING_TIERS.map((tier, i) => (
              <motion.div
                key={tier.name}
                {...fadeUp(i * 0.08)}
                className="glass-card"
                style={{
                  padding: 32, display: 'flex', flexDirection: 'column', justifyContent: 'space-between',
                  border: tier.popular ? '2px solid var(--color-primary)' : '1px solid var(--color-border)'
                }}
              >
                <div>
                  {tier.popular && <div className="badge badge-primary" style={{ marginBottom: 16 }}>Most Popular</div>}
                  <h3 style={{ fontSize: '1.3rem', fontWeight: 800, marginBottom: 8 }}>{tier.name}</h3>
                  <p style={{ color: 'var(--color-text-muted)', fontSize: '0.84rem', marginBottom: 24 }}>{tier.desc}</p>
                  <div style={{ display: 'flex', alignItems: 'baseline', gap: 6, marginBottom: 32 }}>
                    <span style={{ fontSize: '2.5rem', fontWeight: 900, color: 'var(--color-text-primary)' }}>{tier.price}</span>
                    <span style={{ color: 'var(--color-text-muted)', fontSize: '0.84rem' }}>{tier.period}</span>
                  </div>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 12, marginBottom: 32 }}>
                    {tier.features.map(f => (
                      <div key={f} style={{ display: 'flex', alignItems: 'center', gap: 10, fontSize: '0.84rem', color: 'var(--color-text-secondary)' }}>
                        <Check size={16} color="var(--color-success)" />
                        <span>{f}</span>
                      </div>
                    ))}
                  </div>
                </div>
                <Link to="/register" className={`btn ${tier.popular ? 'btn-primary' : 'btn-secondary'}`} style={{ width: '100%', justifyContent: 'center' }}>
                  {tier.cta}
                </Link>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* ─── Testimonials Section ───────────────────────────────────────────── */}
      <section style={{ padding: '120px 48px', maxWidth: 1280, margin: '0 auto' }}>
        <motion.div {...fadeUp()} style={{ textAlign: 'center', marginBottom: 64 }}>
          <h2 className="heading-1" style={{ marginBottom: 12 }}>Validated by Analytics Leaders</h2>
        </motion.div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 24 }}>
          {TESTIMONIALS.map(({ quote, author, role, company, avatar, color }, i) => (
            <motion.div key={i} {...fadeUp(i * 0.08)} className="glass-card" style={{ padding: 32 }}>
              <div style={{ display: 'flex', gap: 4, marginBottom: 20 }}>
                {[...Array(5)].map((_, s) => <Star key={s} size={14} style={{ color: '#FCD34D', fill: '#FCD34D' }} />)}
              </div>
              <p style={{ color: 'var(--color-text-secondary)', fontSize: '0.9rem', lineHeight: 1.75, marginBottom: 24, fontStyle: 'italic' }}>
                "{quote}"
              </p>
              <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
                <div style={{ width: 42, height: 42, borderRadius: '50%', background: `linear-gradient(135deg,${color},#4F46E5)`, display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: '0.85rem', fontWeight: 800, color: 'white' }}>
                  {avatar}
                </div>
                <div>
                  <div style={{ fontWeight: 800, fontSize: '0.9rem', color: 'var(--color-text-primary)' }}>{author}</div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--color-text-muted)' }}>{role} · {company}</div>
                </div>
              </div>
            </motion.div>
          ))}
        </div>
      </section>

      {/* ─── FAQ Section ────────────────────────────────────────────────────── */}
      <section id="faq" style={{ padding: '100px 48px', maxWidth: 880, margin: '0 auto' }}>
        <motion.div {...fadeUp()} style={{ textAlign: 'center', marginBottom: 56 }}>
          <h2 className="heading-1" style={{ marginBottom: 12 }}>Frequently Asked Questions</h2>
        </motion.div>
        {[
          { q: 'What file formats are supported?', a: 'CSV, Excel (.xlsx, .xls), and JSON files up to 500MB are supported natively.' },
          { q: 'How long does full analysis take?', a: 'Typically under 30 seconds for datasets up to 100K rows. The 8-agent pipeline runs in parallel.' },
          { q: 'Is my enterprise data private?', a: 'Yes. All data is encrypted at rest and in transit. Your datasets are never used to train global LLM models.' },
          { q: 'Which ML models are trained in AutoML?', a: 'Random Forest, XGBoost, LightGBM, and CatBoost are benchmarked automatically.' },
        ].map(({ q, a }, i) => (
          <motion.div key={i} {...fadeUp(i * 0.06)} style={{ marginBottom: 16 }}>
            <div className="glass-card" style={{ padding: '20px 24px' }}>
              <div style={{ fontWeight: 800, fontSize: '0.95rem', marginBottom: 8, color: 'var(--color-text-primary)' }}>{q}</div>
              <p style={{ color: 'var(--color-text-secondary)', fontSize: '0.875rem', lineHeight: 1.7 }}>{a}</p>
            </div>
          </motion.div>
        ))}
      </section>

      {/* ─── Final CTA Banner ───────────────────────────────────────────────── */}
      <section style={{ padding: '120px 48px', textAlign: 'center', position: 'relative', overflow: 'hidden', background: '#111827' }}>
        <motion.div {...fadeUp()} style={{ position: 'relative', zIndex: 1, maxWidth: 720, margin: '0 auto' }}>
          <h2 className="display-2" style={{ marginBottom: 20 }}>
            Experience the Future of<br /><span className="gradient-text">Autonomous BI</span>
          </h2>
          <div style={{ display: 'flex', gap: 16, justifyContent: 'center', marginTop: 40 }}>
            <Link to="/register" className="btn btn-primary btn-xl">
              Create Account Free <ArrowRight size={18} />
            </Link>
            <Link to="/login" className="btn btn-outline btn-xl">Sign In</Link>
          </div>
        </motion.div>
      </section>

      {/* ─── Footer ─────────────────────────────────────────────────────────── */}
      <footer style={{ borderTop: '1px solid var(--color-border)', padding: '48px', display: 'flex', alignItems: 'center', justifyContent: 'space-between', background: '#0B1020' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          <div style={{ width: 32, height: 32, borderRadius: 8, background: 'var(--gradient-primary)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
            <Zap size={16} color="white" />
          </div>
          <span style={{ fontWeight: 800, fontSize: '0.95rem', color: 'var(--color-text-primary)' }}>InsightForge AI</span>
        </div>
        <div style={{ color: 'var(--color-text-muted)', fontSize: '0.8rem' }}>
          © 2026 InsightForge AI Inc. All rights reserved.
        </div>
        <div style={{ display: 'flex', gap: 24 }}>
          {['Privacy Policy', 'Terms of Service', 'Security', 'Documentation'].map(l => (
            <a key={l} href="#" className="nav-link" style={{ fontSize: '0.8rem' }}>{l}</a>
          ))}
        </div>
      </footer>

    </div>
  );
}
