import { useState } from 'react';
import { motion } from 'framer-motion';
import { useAuthStore } from '../../store';
import {
  User, Building, Bell, Palette, Globe, CreditCard,
  Key, ShieldCheck, Trash2, Check, Copy, RefreshCw, Upload
} from 'lucide-react';
import toast from 'react-hot-toast';

const SETTINGS_TABS = [
  { id: 'profile',       label: 'Profile',       icon: User },
  { id: 'workspace',     label: 'Workspace',     icon: Building },
  { id: 'notifications', label: 'Notifications', icon: Bell },
  { id: 'appearance',    label: 'Appearance',    icon: Palette },
  { id: 'language',      label: 'Language',      icon: Globe },
  { id: 'billing',       label: 'Billing',       icon: CreditCard },
  { id: 'api',           label: 'API Keys',      icon: Key },
  { id: 'security',      label: 'Security',      icon: ShieldCheck },
];

export default function SettingsPage() {
  const { user } = useAuthStore();
  const [activeTab, setActiveTab] = useState('profile');
  const [copiedKey, setCopiedKey] = useState(false);

  // Form states
  const [fullName, setFullName] = useState(user?.full_name || 'John Doe');
  const [email, setEmail] = useState(user?.email || 'admin@enterprise.com');
  const [role, setRole] = useState('Chief Data Officer');
  const [company, setCompany] = useState('Acme Corporation');
  const [location, setLocation] = useState('San Francisco, CA');
  const [bio, setBio] = useState('Enterprise data architect leading BI analytics teams.');
  const [apiKey, setApiKey] = useState('if_live_98a7f6e5d4c3b2a109876543210abcdef');
  const [enable2FA, setEnable2FA] = useState(true);

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault();
    toast.success('Settings updated successfully! 💾');
  };

  const handleCopyKey = () => {
    navigator.clipboard.writeText(apiKey);
    setCopiedKey(true);
    toast.success('API Key copied to clipboard');
    setTimeout(() => setCopiedKey(false), 2000);
  };

  const handleRegenerateKey = () => {
    const newKey = `if_live_${Math.random().toString(36).substring(2)}${Math.random().toString(36).substring(2)}`;
    setApiKey(newKey);
    toast.success('New API Key generated!');
  };

  return (
    <div style={{ width: '100%', paddingBottom: 60 }}>
      {/* Header */}
      <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} style={{ marginBottom: 28 }}>
        <h1 className="heading-1" style={{ marginBottom: 4, color: 'var(--color-text-primary)' }}>
          Platform Settings & Profile
        </h1>
        <p style={{ color: 'var(--color-text-secondary)', fontSize: '0.88rem' }}>
          Manage your account profile, workspace security, notification preferences, and API credentials.
        </p>
      </motion.div>

      {/* Main Settings Layout (Sidebar Tabs + Panel Content) */}
      <div style={{ display: 'grid', gridTemplateColumns: '260px 1fr', gap: 24 }}>
        
        {/* Settings Tab Selector */}
        <div className="glass-card" style={{ padding: 12, height: 'fit-content' }}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
            {SETTINGS_TABS.map(({ id: tabId, label, icon: Icon }) => (
              <button
                key={tabId}
                onClick={() => setActiveTab(tabId)}
                className={`sidebar-item ${activeTab === tabId ? 'active' : ''}`}
                style={{ width: '100%', border: 'none' }}
              >
                <Icon size={17} className="item-icon" />
                <span>{label}</span>
              </button>
            ))}
          </div>
        </div>

        {/* Tab Content Panel */}
        <div className="glass-panel" style={{ padding: 36 }}>
          {/* PROFILE TAB */}
          {activeTab === 'profile' && (
            <form onSubmit={handleSave} style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
              <h2 style={{ fontSize: '1.25rem', fontWeight: 800, color: 'var(--color-text-primary)', marginBottom: 4 }}>User Profile</h2>
              
              {/* Avatar Section */}
              <div style={{ display: 'flex', alignItems: 'center', gap: 20, marginBottom: 12 }}>
                <div style={{
                  width: 64, height: 64, borderRadius: '50%', background: 'var(--gradient-aurora)',
                  display: 'flex', alignItems: 'center', justifyContent: 'center',
                  fontSize: '1.5rem', fontWeight: 800, color: 'white',
                  boxShadow: '0 0 20px rgba(79,70,229,0.4)'
                }}>
                  {fullName[0]?.toUpperCase() || 'U'}
                </div>
                <div>
                  <button type="button" className="btn btn-secondary btn-sm" onClick={() => toast.success('Avatar upload feature active')}>
                    <Upload size={14} /> Upload Avatar
                  </button>
                  <div style={{ fontSize: '0.7rem', color: 'var(--color-text-muted)', marginTop: 4 }}>JPG, PNG or GIF up to 5MB.</div>
                </div>
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
                <div>
                  <label style={{ display: 'block', marginBottom: 6, fontSize: '0.8rem', fontWeight: 600, color: 'var(--color-text-secondary)' }}>Full Name</label>
                  <input className="input" value={fullName} onChange={e => setFullName(e.target.value)} />
                </div>
                <div>
                  <label style={{ display: 'block', marginBottom: 6, fontSize: '0.8rem', fontWeight: 600, color: 'var(--color-text-secondary)' }}>Email Address</label>
                  <input className="input" value={email} onChange={e => setEmail(e.target.value)} />
                </div>
                <div>
                  <label style={{ display: 'block', marginBottom: 6, fontSize: '0.8rem', fontWeight: 600, color: 'var(--color-text-secondary)' }}>Role / Title</label>
                  <input className="input" value={role} onChange={e => setRole(e.target.value)} />
                </div>
                <div>
                  <label style={{ display: 'block', marginBottom: 6, fontSize: '0.8rem', fontWeight: 600, color: 'var(--color-text-secondary)' }}>Company</label>
                  <input className="input" value={company} onChange={e => setCompany(e.target.value)} />
                </div>
              </div>

              <div>
                <label style={{ display: 'block', marginBottom: 6, fontSize: '0.8rem', fontWeight: 600, color: 'var(--color-text-secondary)' }}>Bio / Notes</label>
                <textarea className="input" rows={3} value={bio} onChange={e => setBio(e.target.value)} />
              </div>

              <button type="submit" className="btn btn-primary" style={{ width: 'fit-content', marginTop: 10 }}>Save Profile Changes</button>
            </form>
          )}

          {/* WORKSPACE TAB */}
          {activeTab === 'workspace' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
              <h2 style={{ fontSize: '1.25rem', fontWeight: 800, color: 'var(--color-text-primary)' }}>Workspace Administration</h2>
              <p style={{ color: 'var(--color-text-secondary)', fontSize: '0.88rem' }}>Manage team members, roles, and organization policies.</p>
              
              <div style={{ background: 'var(--color-surface-2)', padding: 18, borderRadius: 12, border: '1px solid var(--color-border)' }}>
                <div style={{ fontWeight: 800, fontSize: '0.95rem', color: 'var(--color-text-primary)', marginBottom: 4 }}>Acme Enterprise Analytics</div>
                <div style={{ fontSize: '0.78rem', color: 'var(--color-text-muted)' }}>Workspace ID: ws_99812401 · 3 Members Active</div>
              </div>
            </div>
          )}

          {/* APPEARANCE TAB */}
          {activeTab === 'appearance' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
              <h2 style={{ fontSize: '1.25rem', fontWeight: 800, color: 'var(--color-text-primary)' }}>Appearance & Theme</h2>
              <div>
                <label style={{ display: 'block', marginBottom: 10, fontSize: '0.84rem', fontWeight: 600, color: 'var(--color-text-secondary)' }}>Theme Mode</label>
                <div style={{ display: 'flex', gap: 16 }}>
                  <div style={{ background: 'var(--color-card)', border: '2px solid var(--color-primary)', borderRadius: 12, padding: 16, cursor: 'pointer', textAlign: 'center', width: 140, boxShadow: 'var(--shadow-sm)' }}>
                    <div style={{ fontWeight: 800, color: 'var(--color-text-primary)', fontSize: '0.9rem' }}>Light Theme</div>
                    <span className="badge badge-primary" style={{ marginTop: 6 }}>Active</span>
                  </div>
                  <div style={{ background: '#1E293B', border: '1px solid var(--color-border)', borderRadius: 12, padding: 16, opacity: 0.5, cursor: 'not-allowed', textAlign: 'center', width: 140 }}>
                    <div style={{ fontWeight: 800, color: '#F8FAFC', fontSize: '0.9rem' }}>Dark Theme</div>
                    <span className="badge badge-muted" style={{ marginTop: 6 }}>Coming Soon</span>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* BILLING TAB */}
          {activeTab === 'billing' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
              <h2 style={{ fontSize: '1.25rem', fontWeight: 800, color: 'var(--color-text-primary)' }}>Billing & Subscriptions</h2>
              <div style={{ background: 'linear-gradient(135deg, rgba(79,70,229,0.15) 0%, rgba(224,231,255,1) 100%)', border: '1px solid rgba(79,70,229,0.3)', padding: 24, borderRadius: 14 }}>
                <div style={{ fontSize: '0.75rem', fontWeight: 800, color: 'var(--color-primary)', textTransform: 'uppercase', marginBottom: 4 }}>CURRENT SUBSCRIPTION</div>
                <div style={{ fontSize: '1.6rem', fontWeight: 900, color: 'var(--color-text-primary)', marginBottom: 4 }}>Enterprise SaaS Plan</div>
                <div style={{ fontSize: '0.84rem', color: 'var(--color-text-secondary)', marginBottom: 16 }}>$199 / month · Renews August 23, 2026</div>
                <button className="btn btn-primary btn-sm" onClick={() => toast.success('Subscription plan up to date!')}>Manage Subscription</button>
              </div>
            </div>
          )}

          {/* API KEYS TAB */}
          {activeTab === 'api' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
              <h2 style={{ fontSize: '1.25rem', fontWeight: 800, color: 'var(--color-text-primary)' }}>API Credentials & Tokens</h2>
              <p style={{ color: 'var(--color-text-secondary)', fontSize: '0.88rem' }}>Use API keys to trigger programmatic dataset ingestion and model execution.</p>
              
              <div style={{ background: 'var(--color-surface-2)', padding: 18, borderRadius: 12, border: '1px solid var(--color-border)' }}>
                <label style={{ display: 'block', marginBottom: 6, fontSize: '0.78rem', fontWeight: 600, color: 'var(--color-text-muted)' }}>LIVE SECRET KEY</label>
                <div style={{ display: 'flex', gap: 10 }}>
                  <input className="input mono" value={apiKey} readOnly style={{ fontFamily: 'JetBrains Mono' }} />
                  <button className="btn btn-secondary" onClick={handleCopyKey}>
                    {copiedKey ? <Check size={16} color="#10B981" /> : <Copy size={16} />}
                  </button>
                  <button className="btn btn-outline" onClick={handleRegenerateKey}>
                    <RefreshCw size={16} /> Regenerate
                  </button>
                </div>
              </div>
            </div>
          )}

          {/* SECURITY TAB */}
          {activeTab === 'security' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
              <h2 style={{ fontSize: '1.25rem', fontWeight: 800, color: 'var(--color-text-primary)' }}>Security & Authentication</h2>
              
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: 18, background: 'var(--color-surface-2)', borderRadius: 12, border: '1px solid var(--color-border)' }}>
                <div>
                  <div style={{ fontSize: '0.9rem', fontWeight: 800, color: 'var(--color-text-primary)' }}>Two-Factor Authentication (2FA)</div>
                  <div style={{ fontSize: '0.78rem', color: 'var(--color-text-muted)', marginTop: 2 }}>Enforce TOTP authenticator app verification on login</div>
                </div>
                <input
                  type="checkbox"
                  checked={enable2FA}
                  onChange={e => { setEnable2FA(e.target.checked); toast.success(e.target.checked ? '2FA Enabled' : '2FA Disabled'); }}
                  style={{ width: 20, height: 20, accentColor: 'var(--color-primary)' }}
                />
              </div>

              {/* Danger Zone */}
              <div style={{ borderTop: '1px solid var(--color-border)', paddingTop: 20 }}>
                <h3 style={{ fontSize: '1rem', fontWeight: 800, color: '#EF4444', marginBottom: 8 }}>Danger Zone</h3>
                <button className="btn btn-danger" onClick={() => { if (confirm('Are you sure you want to delete your account? This action is permanent.')) toast.error('Account deletion requested'); }}>
                  <Trash2 size={16} /> Delete Enterprise Account
                </button>
              </div>
            </div>
          )}

          {/* DEFAULT / OTHER TABS */}
          {['notifications', 'language'].includes(activeTab) && (
            <div>
              <h2 style={{ fontSize: '1.25rem', fontWeight: 800, color: 'var(--color-text-primary)', marginBottom: 12, textTransform: 'capitalize' }}>{activeTab} Settings</h2>
              <p style={{ color: 'var(--color-text-secondary)', fontSize: '0.88rem' }}>Default platform settings for {activeTab} are active.</p>
            </div>
          )}
        </div>

      </div>
    </div>
  );
}
