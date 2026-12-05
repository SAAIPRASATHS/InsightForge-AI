import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { Toaster } from 'react-hot-toast';
import { lazy, Suspense, useEffect, useState } from 'react';
import { useAuthStore } from './store';

// Layouts
import DashboardLayout from './layouts/DashboardLayout';
import AuthLayout from './layouts/AuthLayout';

// ─── Route-level Code Splitting ───────────────────────────────────────────────
// Pages are lazy-loaded so each route ships in its own chunk. This keeps the
// initial bundle small (heavy chart/plotly pages only load when visited).
const LandingPage = lazy(() => import('./pages/landing/LandingPage'));
const LoginPage = lazy(() => import('./pages/auth/LoginPage'));
const RegisterPage = lazy(() => import('./pages/auth/RegisterPage'));
const ForgotPasswordPage = lazy(() => import('./pages/auth/ForgotPasswordPage'));

const WorkspacePage = lazy(() => import('./pages/workspace/WorkspacePage'));
const ProjectsPage = lazy(() => import('./pages/projects/ProjectsPage'));
const ProjectDetailPage = lazy(() => import('./pages/projects/ProjectDetailPage'));
const DashboardPage = lazy(() => import('./pages/dashboard/DashboardPage'));

const DatasetUploadPage = lazy(() => import('./pages/datasets/DatasetUploadPage'));
const DatasetExplorerPage = lazy(() => import('./pages/datasets/DatasetExplorerPage'));
const DataHealthPage = lazy(() => import('./pages/health/DataHealthPage'));

const InsightsPage = lazy(() => import('./pages/insights/InsightsPage'));
const EDAPage = lazy(() => import('./pages/eda/EDAPage'));
const MLPage = lazy(() => import('./pages/ml/MLPage'));
const ForecastPage = lazy(() => import('./pages/forecasting/ForecastPage'));
const AnomalyPage = lazy(() => import('./pages/anomalies/AnomalyPage'));
const ChatPage = lazy(() => import('./pages/chat/ChatPage'));
const WhatIfPage = lazy(() => import('./pages/whatif/WhatIfPage'));
const RiskPage = lazy(() => import('./pages/risk/RiskPage'));
const ReportsPage = lazy(() => import('./pages/reports/ReportsPage'));
const SettingsPage = lazy(() => import('./pages/settings/SettingsPage'));

// ─── Suspense Fallback ─────────────────────────────────────────────────────────
function PageLoader() {
  return (
    <div style={{
      display: 'flex', alignItems: 'center', justifyContent: 'center',
      height: '100%', minHeight: '60vh', flexDirection: 'column', gap: 14,
    }}>
      <div style={{
        width: 42, height: 42, borderRadius: 12,
        background: 'linear-gradient(135deg,#6366F1,#4F46E5)',
        animation: 'spin 0.9s linear infinite',
      }} />
      <style>{`@keyframes spin { to { transform: rotate(360deg) } }`}</style>
      <span style={{ color: '#6366F1', fontFamily: 'Inter,sans-serif', fontSize: '0.82rem', fontWeight: 600 }}>
        Loading…
      </span>
    </div>
  );
}

// ─── Auth Guards ───────────────────────────────────────────────────────────────
function PrivateRoute({ children }: { children: React.ReactNode }) {
  const isAuthenticated = useAuthStore(s => s.isAuthenticated);
  return isAuthenticated ? <>{children}</> : <Navigate to="/login" replace />;
}

function PublicRoute({ children }: { children: React.ReactNode }) {
  const isAuthenticated = useAuthStore(s => s.isAuthenticated);
  return isAuthenticated ? <Navigate to="/workspace" replace /> : <>{children}</>;
}

// ─── Main Application Router ──────────────────────────────────────────────────
export default function App() {
  const fetchMe = useAuthStore(s => s.fetchMe);
  const logout = useAuthStore(s => s.logout);
  const [authChecked, setAuthChecked] = useState(false);

  useEffect(() => {
    fetchMe().finally(() => setAuthChecked(true));

    const handleUnauthorized = () => {
      logout();
    };
    window.addEventListener('auth:unauthorized', handleUnauthorized);
    return () => window.removeEventListener('auth:unauthorized', handleUnauthorized);
  }, [fetchMe, logout]);

  if (!authChecked) {
    return (
      <div style={{
        display: 'flex', alignItems: 'center', justifyContent: 'center',
        height: '100vh', background: '#FFFFFF', flexDirection: 'column', gap: 16,
      }}>
        <div style={{
          width: 48, height: 48, borderRadius: 14,
          background: 'linear-gradient(135deg,#6366F1,#4F46E5)',
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          boxShadow: '0 0 35px rgba(99,102,241,0.35)',
          animation: 'pulse 1.5s ease-in-out infinite',
        }}>
          <svg width="24" height="24" viewBox="0 0 24 24" fill="white">
            <path d="M13 2L3 14h9l-1 8 10-12h-9l1-8z" />
          </svg>
        </div>
        <style>{`@keyframes pulse { 0%,100%{transform:scale(1);opacity:1} 50%{transform:scale(1.08);opacity:0.85} }`}</style>
        <span style={{ color: '#6366F1', fontFamily: 'Inter,sans-serif', fontSize: '0.88rem', fontWeight: 600 }}>
          Initializing InsightForge AI Platform…
        </span>
      </div>
    );
  }

  return (
    <BrowserRouter>
      <Toaster
        position="top-right"
        toastOptions={{
          style: {
            background: '#FFFFFF',
            color: '#0F172A',
            border: '1px solid rgba(15,23,42,0.1)',
            borderRadius: '12px',
            fontFamily: 'Inter, sans-serif',
            fontSize: '0.85rem',
            boxShadow: '0 8px 32px rgba(15,23,42,0.12)',
          },
          success: { iconTheme: { primary: '#10B981', secondary: '#fff' } },
          error:   { iconTheme: { primary: '#EF4444', secondary: '#fff' } },
        }}
      />

      <Suspense fallback={<PageLoader />}>
      <Routes>
        {/* ── Landing Page (Public) ── */}
        <Route path="/" element={<LandingPage />} />

        {/* ── Auth Layout Routes ── */}
        <Route element={<AuthLayout />}>
          <Route path="/login"           element={<PublicRoute><LoginPage /></PublicRoute>} />
          <Route path="/register"        element={<PublicRoute><RegisterPage /></PublicRoute>} />
          <Route path="/forgot-password" element={<PublicRoute><ForgotPasswordPage /></PublicRoute>} />
        </Route>

        {/* ── Protected Enterprise App Routes ── */}
        <Route element={<PrivateRoute><DashboardLayout /></PrivateRoute>}>
          {/* Workspace Hub & Global Dashboard */}
          <Route path="/workspace" element={<WorkspacePage />} />
          <Route path="/projects"  element={<ProjectsPage />} />
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/settings"  element={<SettingsPage />} />

          {/* Project-specific Sub-routes */}
          <Route path="/projects/:id"                      element={<ProjectDetailPage />} />
          <Route path="/projects/:id/upload"               element={<DatasetUploadPage />} />
          <Route path="/projects/:id/dataset"              element={<DatasetExplorerPage />} />
          <Route path="/projects/:id/health"               element={<DataHealthPage />} />
          <Route path="/projects/:id/insights"             element={<InsightsPage />} />
          <Route path="/projects/:id/eda"                  element={<EDAPage />} />
          <Route path="/projects/:id/ml"                   element={<MLPage />} />
          <Route path="/projects/:id/forecast"             element={<ForecastPage />} />
          <Route path="/projects/:id/anomalies"            element={<AnomalyPage />} />
          <Route path="/projects/:id/chat"                 element={<ChatPage />} />
          <Route path="/projects/:id/whatif"               element={<WhatIfPage />} />
          <Route path="/projects/:id/risk"                 element={<RiskPage />} />
          <Route path="/projects/:id/reports"              element={<ReportsPage />} />
          <Route path="/projects/:id/settings"             element={<SettingsPage />} />
        </Route>

        {/* Catch-all Route */}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      </Suspense>
    </BrowserRouter>
  );
}
