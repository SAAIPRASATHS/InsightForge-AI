import { useState, useEffect } from 'react';
import { Outlet, NavLink, useNavigate, useParams, useLocation, Link } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { useAuthStore, useProjectsStore } from '../store';
import {
  LayoutDashboard, FolderKanban, Brain, BarChart3, Bot, TrendingUp,
  AlertTriangle, MessageSquare, Sliders, Shield, FileText, LogOut,
  Sparkles, Bell, Search, Zap, ChevronLeft, Database, Activity,
  Settings, HelpCircle, PanelLeftClose, PanelLeftOpen, Home,
  ChevronDown, Sun, Moon, Check, User as UserIcon, Lock,
  Command, ExternalLink, RefreshCw
} from 'lucide-react';
import toast from 'react-hot-toast';

// ─── Main Sidebar Navigation Schema ───────────────────────────────────────────
const GLOBAL_NAV = [
  { icon: Home,            label: 'Workspace',    to: '/workspace' },
  { icon: FolderKanban,    label: 'Projects',     to: '/projects' },
  { icon: LayoutDashboard, label: 'Dashboard',    to: '/dashboard' },
  { icon: Settings,        label: 'Settings',     to: '/settings' },
];

const PROJECT_NAV = [
  { icon: LayoutDashboard, label: 'Overview',          suffix: '',           section: 'main' },
  { icon: Database,        label: 'Datasets',          suffix: '/dataset',   section: 'main' },
  { icon: Shield,          label: 'Data Health',       suffix: '/health',    section: 'analysis' },
  { icon: BarChart3,       label: 'EDA',               suffix: '/eda',       section: 'analysis' },
  { icon: Brain,           label: 'AI Insights',       suffix: '/insights',  section: 'analysis' },
  { icon: Bot,             label: 'AutoML',            suffix: '/ml',        section: 'ai' },
  { icon: TrendingUp,      label: 'Forecasting',       suffix: '/forecast',  section: 'ai' },
  { icon: AlertTriangle,   label: 'Anomaly Detection', suffix: '/anomalies', section: 'ai' },
  { icon: MessageSquare,   label: 'AI Chat',           suffix: '/chat',      section: 'ai' },
  { icon: Sliders,         label: 'What-If Simulator', suffix: '/whatif',    section: 'advanced' },
  { icon: Shield,          label: 'Risk Radar',        suffix: '/risk',      section: 'advanced' },
  { icon: FileText,        label: 'Reports',           suffix: '/reports',   section: 'advanced' },
];

const SECTIONS: Record<string, string> = {
  main:     'Project Core',
  analysis: 'Data & Analytics',
  ai:       'AI Engine',
  advanced: 'Decision Support',
};

export default function DashboardLayout() {
  const { user, logout } = useAuthStore();
  const { projects, fetchProjects, currentProject } = useProjectsStore();
  const navigate = useNavigate();
  const location = useLocation();

  // Extract project ID from URL
  const projectMatch = location.pathname.match(/^\/projects\/(\d+)/);
  const projectId = projectMatch ? projectMatch[1] : undefined;

  const [collapsed, setCollapsed] = useState(false);
  const [showWorkspaceMenu, setShowWorkspaceMenu] = useState(false);
  const [showProfileMenu, setShowProfileMenu] = useState(false);
  const [showNotifications, setShowNotifications] = useState(false);
  const [showCmdPalette, setShowCmdPalette] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');

  useEffect(() => {
    fetchProjects();
  }, [fetchProjects]);

  // Command palette shortcut (Ctrl+K or Cmd+K)
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
        e.preventDefault();
        setShowCmdPalette(prev => !prev);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

  const handleLogout = () => {
    logout();
    navigate('/login');
    toast.success('Signed out successfully');
  };

  const activeProject = projects.find(p => String(p.id) === projectId) || currentProject;
  const inProject = Boolean(projectId);
  const projectBase = projectId ? `/projects/${projectId}` : '';
  const sections = Object.entries(SECTIONS);

  return (
    <div style={{ display: 'flex', minHeight: '100vh', background: 'var(--color-bg)' }}>

      {/* ══════════════════════════════════════════════════════════════════════
          SIDEBAR
          ══════════════════════════════════════════════════════════════════════ */}
      <motion.aside
        className={`app-sidebar ${collapsed ? 'mini' : ''}`}
        animate={{ width: collapsed ? 'var(--sidebar-w-mini)' : 'var(--sidebar-w)' }}
        transition={{ duration: 0.22, ease: [0.4, 0, 0.2, 1] }}
      >
        {/* Logo & Header */}
        <div className="sidebar-logo">
          <motion.div
            whileHover={{ rotate: 12, scale: 1.06 }}
            style={{
              width: 36, height: 36, borderRadius: 10,
              background: 'var(--gradient-primary)',
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              boxShadow: '0 4px 14px rgba(79,70,229,0.35)',
              flexShrink: 0,
            }}
          >
            <Zap size={18} color="white" />
          </motion.div>
          
          <AnimatePresence>
            {!collapsed && (
              <motion.div
                initial={{ opacity: 0, width: 0 }}
                animate={{ opacity: 1, width: 'auto' }}
                exit={{ opacity: 0, width: 0 }}
                transition={{ duration: 0.18 }}
                style={{ overflow: 'hidden', whiteSpace: 'nowrap' }}
              >
                <div style={{ fontFamily: "'Plus Jakarta Sans',sans-serif", fontWeight: 800, fontSize: '0.95rem', letterSpacing: '-0.02em', color: 'var(--color-text-primary)' }}>
                  InsightForge <span style={{ color: 'var(--color-primary)' }}>AI</span>
                </div>
                <div style={{ fontSize: '0.6rem', color: 'var(--color-text-muted)', fontWeight: 700, letterSpacing: '0.12em', textTransform: 'uppercase' }}>
                  Enterprise BI
                </div>
              </motion.div>
            )}
          </AnimatePresence>

          <button
            onClick={() => setCollapsed(c => !c)}
            style={{
              marginLeft: 'auto', background: 'none', border: 'none',
              cursor: 'pointer', color: 'var(--color-text-muted)',
              padding: 6, borderRadius: 6, flexShrink: 0,
              display: 'flex', alignItems: 'center', justifyContent: 'center',
            }}
            title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {collapsed ? <PanelLeftOpen size={16} /> : <PanelLeftClose size={16} />}
          </button>
        </div>

        {/* Sidebar Nav Content */}
        <nav style={{ flex: 1, overflowY: 'auto', overflowX: 'hidden', padding: '12px 0' }}>

          {/* Global Platform Nav */}
          <div style={{ paddingBottom: 8 }}>
            {!collapsed && <div className="sidebar-section-label">Platform Hub</div>}
            {GLOBAL_NAV.map(({ icon: Icon, label, to }) => (
              <NavLink
                key={to}
                to={to}
                className={({ isActive }) => `sidebar-item${isActive ? ' active' : ''}`}
                title={collapsed ? label : undefined}
              >
                <Icon size={17} className="item-icon" />
                {!collapsed && <span>{label}</span>}
              </NavLink>
            ))}
          </div>

          {/* Project Specific Sub-Nav */}
          {inProject && (
            <div style={{ borderTop: '1px solid var(--color-border)', paddingTop: 10 }}>
              {/* Context Selector Header */}
              {!collapsed && (
                <div style={{ padding: '8px 16px 4px', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                  <span className="sidebar-section-label" style={{ padding: 0 }}>Active Project</span>
                  <button 
                    onClick={() => navigate('/projects')}
                    style={{ background: 'none', border: 'none', color: 'var(--color-primary)', fontSize: '0.7rem', fontWeight: 600, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 2 }}
                  >
                    Switch <ChevronLeft size={12} style={{ transform: 'rotate(180deg)' }} />
                  </button>
                </div>
              )}

              {/* Project Title Badge in Sidebar */}
              {!collapsed && activeProject && (
                <div style={{ margin: '4px 12px 12px', padding: '8px 12px', background: 'var(--color-surface-2)', border: '1px solid var(--color-border-2)', borderRadius: 10, display: 'flex', alignItems: 'center', gap: 8 }}>
                  <div style={{ width: 8, height: 8, borderRadius: '50%', background: 'var(--color-success)', boxShadow: '0 0 8px var(--color-success)' }} />
                  <span style={{ fontSize: '0.78rem', fontWeight: 700, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', color: 'var(--color-text-primary)' }}>
                    {activeProject.name}
                  </span>
                </div>
              )}

              {sections.map(([sectionKey, sectionLabel]) => {
                const items = PROJECT_NAV.filter(n => n.section === sectionKey);
                return (
                  <div key={sectionKey}>
                    {!collapsed && <div className="sidebar-section-label">{sectionLabel}</div>}
                    {items.map(({ icon: Icon, label, suffix }) => {
                      const to = `${projectBase}${suffix}`;
                      const isActive = suffix === ''
                        ? location.pathname === to || location.pathname === `${projectBase}/`
                        : location.pathname.startsWith(to);
                      return (
                        <NavLink
                          key={to}
                          to={to}
                          className={`sidebar-item${isActive ? ' active' : ''}`}
                          title={collapsed ? label : undefined}
                        >
                          <Icon size={16} className="item-icon" />
                          {!collapsed && <span>{label}</span>}
                        </NavLink>
                      );
                    })}
                  </div>
                );
              })}
            </div>
          )}
        </nav>

        {/* Bottom User Controls */}
        <div style={{ borderTop: '1px solid var(--color-border)', padding: '12px 8px' }}>
          {/* Docs button */}
          <button
            className="sidebar-item"
            onClick={() => window.open('https://github.com', '_blank')}
            title={collapsed ? 'Documentation' : undefined}
          >
            <HelpCircle size={16} className="item-icon" style={{ color: 'var(--color-text-muted)' }} />
            {!collapsed && <span style={{ color: 'var(--color-text-muted)', fontSize: '0.82rem' }}>Documentation</span>}
          </button>

          {/* User Profile Card */}
          <div style={{
            display: 'flex', alignItems: 'center', gap: 10,
            padding: '10px 12px', marginTop: 6,
            borderRadius: 'var(--radius-md)',
            background: 'var(--color-card)',
            border: '1px solid var(--color-border)',
            overflow: 'hidden',
          }}>
            <div style={{
              width: 32, height: 32, borderRadius: '50%', flexShrink: 0,
              background: 'var(--gradient-primary)',
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              fontSize: '0.78rem', fontWeight: 800, color: 'white',
              boxShadow: '0 2px 10px rgba(79,70,229,0.30)',
            }}>
              {user?.full_name?.[0]?.toUpperCase() || 'U'}
            </div>
            
            {!collapsed && (
              <div style={{ flex: 1, minWidth: 0, overflow: 'hidden' }}>
                <div style={{ fontSize: '0.8rem', fontWeight: 700, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', color: 'var(--color-text-primary)' }}>
                  {user?.full_name || 'Enterprise User'}
                </div>
                <div style={{ fontSize: '0.65rem', color: 'var(--color-text-muted)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                  {user?.email || 'admin@enterprise.com'}
                </div>
              </div>
            )}
          </div>

          <button
            className="sidebar-item"
            onClick={handleLogout}
            style={{ color: '#EF4444', marginTop: 6 }}
            title={collapsed ? 'Sign Out' : undefined}
          >
            <LogOut size={16} className="item-icon" />
            {!collapsed && <span>Sign Out</span>}
          </button>
        </div>
      </motion.aside>

      {/* ══════════════════════════════════════════════════════════════════════
          MAIN CONTENT AREA
          ══════════════════════════════════════════════════════════════════════ */}
      <motion.main
        className="main-content"
        animate={{
          marginLeft: collapsed ? 'var(--sidebar-w-mini)' : 'var(--sidebar-w)',
          width: collapsed ? 'calc(100vw - var(--sidebar-w-mini))' : 'calc(100vw - var(--sidebar-w))',
        }}
        transition={{ duration: 0.22, ease: [0.4, 0, 0.2, 1] }}
      >
        {/* ── Topbar ── */}
        <header className="app-topbar">
          
          {/* Workspace Switcher & Context */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
            <div style={{ position: 'relative' }}>
              <button
                onClick={() => setShowWorkspaceMenu(!showWorkspaceMenu)}
                style={{
                  display: 'flex', alignItems: 'center', gap: 10,
                  padding: '6px 14px',
                  background: 'var(--color-surface-2)',
                  border: '1px solid var(--color-border-2)',
                  borderRadius: 'var(--radius-md)',
                  color: 'var(--color-text-primary)',
                  fontSize: '0.84rem', fontWeight: 600,
                  cursor: 'pointer',
                }}
              >
                <div style={{ width: 8, height: 8, borderRadius: '50%', background: 'var(--color-primary)' }} />
                <span>{activeProject ? activeProject.name : 'All Workspaces'}</span>
                <ChevronDown size={14} style={{ color: 'var(--color-text-muted)' }} />
              </button>

              {/* Workspace Dropdown */}
              <AnimatePresence>
                {showWorkspaceMenu && (
                  <motion.div
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: 8 }}
                    className="glass-panel"
                    style={{
                      position: 'absolute', top: '110%', left: 0, width: 240,
                      padding: 8, zIndex: 300,
                    }}
                  >
                    <div style={{ padding: '6px 10px', fontSize: '0.65rem', fontWeight: 700, color: 'var(--color-text-muted)', textTransform: 'uppercase' }}>
                      Select Workspace / Project
                    </div>
                    <button
                      onClick={() => { navigate('/workspace'); setShowWorkspaceMenu(false); }}
                      style={{
                        display: 'flex', alignItems: 'center', gap: 10, width: '100%',
                        padding: '8px 10px', borderRadius: 8, border: 'none', background: 'none',
                        color: 'var(--color-text-primary)', fontSize: '0.82rem', cursor: 'pointer',
                        textAlign: 'left',
                      }}
                      onMouseEnter={e => e.currentTarget.style.background = 'var(--color-surface-3)'}
                      onMouseLeave={e => e.currentTarget.style.background = 'none'}
                    >
                      <Home size={15} color="var(--color-primary)" />
                      <span>Workspace Overview</span>
                    </button>
                    <div style={{ height: 1, background: 'var(--color-border)', margin: '4px 0' }} />
                    {projects.map(p => (
                      <button
                        key={p.id}
                        onClick={() => { navigate(`/projects/${p.id}`); setShowWorkspaceMenu(false); }}
                        style={{
                          display: 'flex', alignItems: 'center', justifyContent: 'space-between', width: '100%',
                          padding: '8px 10px', borderRadius: 8, border: 'none', background: 'none',
                          color: String(p.id) === projectId ? 'var(--color-primary)' : 'var(--color-text-secondary)',
                          fontSize: '0.82rem', fontWeight: String(p.id) === projectId ? 700 : 400,
                          cursor: 'pointer', textAlign: 'left',
                        }}
                        onMouseEnter={e => e.currentTarget.style.background = 'var(--color-surface-3)'}
                        onMouseLeave={e => e.currentTarget.style.background = 'none'}
                      >
                        <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{p.name}</span>
                        {String(p.id) === projectId && <Check size={14} color="var(--color-primary)" />}
                      </button>
                    ))}
                  </motion.div>
                )}
              </AnimatePresence>
            </div>

            {/* Quick Breadcrumbs */}
            <div style={{ display: 'flex', alignItems: 'center', gap: 6, color: 'var(--color-text-muted)', fontSize: '0.82rem' }}>
              <span style={{ color: 'var(--color-text-muted)' }}>/</span>
              <span style={{ color: 'var(--color-text-primary)', fontWeight: 600 }}>
                {location.pathname.includes('/eda') ? 'EDA' :
                 location.pathname.includes('/health') ? 'Data Health' :
                 location.pathname.includes('/insights') ? 'AI Insights' :
                 location.pathname.includes('/ml') ? 'AutoML Engine' :
                 location.pathname.includes('/forecast') ? 'Forecasting' :
                 location.pathname.includes('/anomalies') ? 'Anomaly Detection' :
                 location.pathname.includes('/chat') ? 'AI Chat' :
                 location.pathname.includes('/whatif') ? 'What-If Simulator' :
                 location.pathname.includes('/risk') ? 'Risk Radar' :
                 location.pathname.includes('/reports') ? 'Reports Engine' :
                 location.pathname.includes('/dataset') ? 'Datasets' :
                 location.pathname.includes('/workspace') ? 'Workspace' : 'Project Overview'}
              </span>
            </div>
          </div>

          {/* Center Search Input (Ctrl + K) */}
          <div className="input-group" style={{ width: 340 }}>
            <Search size={15} className="input-icon" />
            <input
              className="input"
              placeholder="Search datasets, insights, models..."
              value={searchQuery}
              onChange={e => setSearchQuery(e.target.value)}
              onClick={() => setShowCmdPalette(true)}
              style={{ fontSize: '0.82rem', height: 38, cursor: 'pointer' }}
              readOnly
            />
            <div style={{
              position: 'absolute', right: 10, top: '50%', transform: 'translateY(-50%)',
              padding: '2px 6px', background: 'var(--color-surface-3)',
              border: '1px solid var(--color-border)', borderRadius: 4,
              fontSize: '0.62rem', color: 'var(--color-text-muted)', fontWeight: 700,
              pointerEvents: 'none', display: 'flex', alignItems: 'center', gap: 3,
            }}>
              <Command size={10} /> K
            </div>
          </div>

          {/* Right Header Status & Controls */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>

            {/* AI Engine Status Indicator */}
            <div style={{
              display: 'flex', alignItems: 'center', gap: 8,
              padding: '6px 14px',
              background: 'rgba(79,70,229,0.08)',
              border: '1px solid rgba(79,70,229,0.20)',
              borderRadius: 'var(--radius-full)',
              fontSize: '0.75rem', fontWeight: 700,
              color: 'var(--color-primary)',
            }}>
              <div className="glow-dot" />
              <span>AI Active</span>
            </div>

            {/* Notifications */}
            <div style={{ position: 'relative' }}>
              <motion.button
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                onClick={() => setShowNotifications(!showNotifications)}
                style={{
                  background: 'var(--color-surface-2)', border: '1px solid var(--color-border)',
                  cursor: 'pointer', color: 'var(--color-text-secondary)', padding: '8px',
                  borderRadius: 'var(--radius-md)', position: 'relative',
                  display: 'flex', alignItems: 'center', justifyContent: 'center',
                }}
              >
                <Bell size={17} />
                <span style={{
                  position: 'absolute', top: 4, right: 4, width: 8, height: 8,
                  borderRadius: '50%', background: 'var(--color-primary)', boxShadow: '0 0 6px rgba(79,70,229,0.4)'
                }} />
              </motion.button>

              {/* Notification Popover */}
              <AnimatePresence>
                {showNotifications && (
                  <motion.div
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: 8 }}
                    className="glass-panel"
                    style={{ position: 'absolute', top: '120%', right: 0, width: 320, padding: 16, zIndex: 300 }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 12 }}>
                      <span style={{ fontSize: '0.85rem', fontWeight: 800 }}>Notifications</span>
                      <span className="badge badge-primary" style={{ fontSize: '0.68rem' }}>3 New</span>
                    </div>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                      {[
                        { title: 'AutoML Winner Crowned', desc: 'LightGBM achieved 94.2% accuracy.', time: '2m ago' },
                        { title: 'New Insights Discovered', desc: '14 correlations found in sales dataset.', time: '15m ago' },
                        { title: 'Data Health Audit', desc: 'Dataset scored 92% (Grade A).', time: '1h ago' }
                      ].map((item, idx) => (
                        <div key={idx} style={{ padding: '8px 10px', background: 'var(--color-surface-2)', borderRadius: 8, border: '1px solid var(--color-border)' }}>
                          <div style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--color-text-primary)' }}>{item.title}</div>
                          <div style={{ fontSize: '0.72rem', color: 'var(--color-text-muted)', marginTop: 2 }}>{item.desc}</div>
                          <div style={{ fontSize: '0.65rem', color: 'var(--color-primary)', marginTop: 4 }}>{item.time}</div>
                        </div>
                      ))}
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>

            {/* User Profile Dropdown */}
            <div style={{ position: 'relative' }}>
              <motion.div
                whileHover={{ scale: 1.05 }}
                onClick={() => setShowProfileMenu(!showProfileMenu)}
                style={{
                  width: 36, height: 36, borderRadius: '50%',
                  background: 'var(--gradient-primary)',
                  display: 'flex', alignItems: 'center', justifyContent: 'center',
                  fontSize: '0.85rem', fontWeight: 800, color: 'white', cursor: 'pointer',
                  boxShadow: '0 2px 10px rgba(79,70,229,0.30)',
                  border: '2px solid rgba(255,255,255,0.3)',
                }}
              >
                {user?.full_name?.[0]?.toUpperCase() || 'U'}
              </motion.div>

              {/* Profile Dropdown */}
              <AnimatePresence>
                {showProfileMenu && (
                  <motion.div
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: 8 }}
                    className="glass-panel"
                    style={{ position: 'absolute', top: '120%', right: 0, width: 220, padding: 8, zIndex: 300 }}
                  >
                    <div style={{ padding: '8px 10px', borderBottom: '1px solid var(--color-border)', marginBottom: 4 }}>
                      <div style={{ fontSize: '0.84rem', fontWeight: 800, color: 'var(--color-text-primary)' }}>{user?.full_name}</div>
                      <div style={{ fontSize: '0.7rem', color: 'var(--color-text-muted)' }}>{user?.email}</div>
                    </div>
                    <button
                      onClick={() => { navigate('/settings'); setShowProfileMenu(false); }}
                      style={{ display: 'flex', alignItems: 'center', gap: 10, width: '100%', padding: '8px 10px', borderRadius: 8, border: 'none', background: 'none', color: 'var(--color-text-primary)', fontSize: '0.82rem', cursor: 'pointer', textAlign: 'left' }}
                      onMouseEnter={e => e.currentTarget.style.background = 'var(--color-surface-3)'}
                      onMouseLeave={e => e.currentTarget.style.background = 'none'}
                    >
                      <UserIcon size={15} /> Account Profile
                    </button>
                    <button
                      onClick={() => { navigate('/settings'); setShowProfileMenu(false); }}
                      style={{ display: 'flex', alignItems: 'center', gap: 10, width: '100%', padding: '8px 10px', borderRadius: 8, border: 'none', background: 'none', color: 'var(--color-text-primary)', fontSize: '0.82rem', cursor: 'pointer', textAlign: 'left' }}
                      onMouseEnter={e => e.currentTarget.style.background = 'var(--color-surface-3)'}
                      onMouseLeave={e => e.currentTarget.style.background = 'none'}
                    >
                      <Settings size={15} /> Platform Settings
                    </button>
                    <div style={{ height: 1, background: 'var(--color-border)', margin: '4px 0' }} />
                    <button
                      onClick={handleLogout}
                      style={{ display: 'flex', alignItems: 'center', gap: 10, width: '100%', padding: '8px 10px', borderRadius: 8, border: 'none', background: 'none', color: '#EF4444', fontSize: '0.82rem', cursor: 'pointer', textAlign: 'left' }}
                      onMouseEnter={e => e.currentTarget.style.background = 'rgba(239,68,68,0.1)'}
                      onMouseLeave={e => e.currentTarget.style.background = 'none'}
                    >
                      <LogOut size={15} /> Sign Out
                    </button>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          </div>
        </header>

        {/* ── Main Page Content View ── */}
        <div className="page-content">
          <motion.div
            key={location.pathname}
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.25, ease: [0.0, 0, 0.2, 1] }}
          >
            <Outlet />
          </motion.div>
        </div>

        {/* Floating AI Chat Command Button */}
        {projectId && (
          <motion.button
            initial={{ scale: 0 }}
            animate={{ scale: 1 }}
            whileHover={{ scale: 1.1, boxShadow: '0 0 30px rgba(79,70,229,0.45)' }}
            whileTap={{ scale: 0.92 }}
            onClick={() => navigate(`/projects/${projectId}/chat`)}
            title="Open AI Analyst Chat"
            style={{
              position: 'fixed', bottom: 28, right: 28,
              width: 56, height: 56, borderRadius: '50%',
              background: 'var(--gradient-primary)',
              color: 'white',
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              boxShadow: '0 6px 24px rgba(79,70,229,0.40)',
              border: '2px solid rgba(255,255,255,0.3)', cursor: 'pointer', zIndex: 300,
            }}
          >
            <Sparkles size={24} />
          </motion.button>
        )}
      </motion.main>

      {/* ══════════════════════════════════════════════════════════════════════
          COMMAND PALETTE MODAL (Ctrl + K)
          ══════════════════════════════════════════════════════════════════════ */}
      <AnimatePresence>
        {showCmdPalette && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            style={{
              position: 'fixed', inset: 0, zIndex: 999,
              background: 'rgba(15,23,42,0.5)', backdropFilter: 'blur(8px)',
              display: 'flex', alignItems: 'flex-start', justifyContent: 'center',
              paddingTop: 120,
            }}
            onClick={e => { if (e.target === e.currentTarget) setShowCmdPalette(false); }}
          >
            <motion.div
              initial={{ scale: 0.95, y: -20 }}
              animate={{ scale: 1, y: 0 }}
              exit={{ scale: 0.95, y: -20 }}
              className="glass-panel"
              style={{ width: '100%', maxWidth: 640, overflow: 'hidden' }}
            >
              <div style={{ display: 'flex', alignItems: 'center', padding: '16px 20px', borderBottom: '1px solid var(--color-border)' }}>
                <Search size={18} style={{ color: 'var(--color-text-muted)', marginRight: 12 }} />
                <input
                  className="input"
                  placeholder="Type a command or search platform resources..."
                  autoFocus
                  style={{ border: 'none', background: 'transparent', fontSize: '1rem', padding: 0 }}
                />
                <span className="badge badge-muted">ESC to close</span>
              </div>
              <div style={{ padding: 12, maxHeight: 360, overflowY: 'auto' }}>
                <div style={{ padding: '8px 12px', fontSize: '0.65rem', fontWeight: 700, color: 'var(--color-text-muted)', textTransform: 'uppercase' }}>
                  Quick Navigation
                </div>
                {[
                  { label: 'Go to Workspace Overview', icon: Home, action: () => navigate('/workspace') },
                  { label: 'View All Projects', icon: FolderKanban, action: () => navigate('/projects') },
                  { label: 'Open Platform Settings', icon: Settings, action: () => navigate('/settings') },
                ].map((cmd, i) => (
                  <button
                    key={i}
                    onClick={() => { cmd.action(); setShowCmdPalette(false); }}
                    style={{
                      display: 'flex', alignItems: 'center', gap: 12, width: '100%',
                      padding: '12px 16px', borderRadius: 8, border: 'none', background: 'none',
                      color: 'var(--color-text-primary)', fontSize: '0.875rem', cursor: 'pointer',
                      textAlign: 'left',
                    }}
                    onMouseEnter={e => e.currentTarget.style.background = 'var(--color-surface-3)'}
                    onMouseLeave={e => e.currentTarget.style.background = 'none'}
                  >
                    <cmd.icon size={16} color="var(--color-primary)" />
                    <span>{cmd.label}</span>
                  </button>
                ))}
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
