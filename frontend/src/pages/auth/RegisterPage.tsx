import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { useAuthStore } from '../../store';
import { Eye, EyeOff, UserPlus, Loader2, Check, ShieldCheck } from 'lucide-react';
import toast from 'react-hot-toast';

export default function RegisterPage() {
  const navigate = useNavigate();
  const { register, isLoading } = useAuthStore();
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPass, setShowPass] = useState(false);
  const [agreeTerms, setAgreeTerms] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});

  // Password strength logic
  const getPasswordStrength = (pass: string) => {
    let score = 0;
    if (pass.length >= 8) score++;
    if (/[A-Z]/.test(pass)) score++;
    if (/[0-9]/.test(pass)) score++;
    if (/[^A-Za-z0-9]/.test(pass)) score++;
    return score;
  };

  const strength = getPasswordStrength(password);
  const STRENGTH_LABELS = ['Too Weak', 'Weak', 'Fair', 'Strong', 'Excellent'];
  const STRENGTH_COLORS = ['#EF4444', '#EF4444', '#F59E0B', '#3B82F6', '#10B981'];

  const validate = () => {
    const e: Record<string, string> = {};
    if (!fullName.trim()) e.fullName = 'Full name is required';
    if (!email) e.email = 'Email is required';
    else if (!/\S+@\S+\.\S+/.test(email)) e.email = 'Invalid email address';
    if (!password) e.password = 'Password is required';
    else if (password.length < 8) e.password = 'Password must be at least 8 characters';
    if (password !== confirmPassword) e.confirmPassword = 'Passwords do not match';
    if (!agreeTerms) e.terms = 'You must accept the terms of service';
    return e;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const errs = validate();
    setErrors(errs);
    if (Object.keys(errs).length > 0) return;

    try {
      await register(email, fullName, password);
      toast.success('Account created successfully! 🎉');
      navigate('/workspace');
    } catch (err: any) {
      const msg = err?.response?.data?.detail || 'Registration failed. Please try again.';
      toast.error(msg);
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4 }}
      className="glass-panel"
      style={{ padding: 40 }}
    >
      <div style={{ marginBottom: 24 }}>
        <h2 style={{ fontSize: '1.8rem', fontWeight: 900, marginBottom: 6, color: 'var(--color-text-primary)' }}>
          Create Account
        </h2>
        <p style={{ color: 'var(--color-text-secondary)', fontSize: '0.88rem' }}>
          Join data leaders using autonomous AI intelligence
        </p>
      </div>

      {/* OAuth Buttons */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, marginBottom: 20 }}>
        <button
          type="button"
          onClick={() => toast.error('Google SSO requires domain configuration.')}
          className="btn btn-secondary"
          style={{ justifyContent: 'center', gap: 8, fontSize: '0.84rem' }}
        >
          <svg width="16" height="16" viewBox="0 0 24 24">
            <path fill="#EA4335" d="M12 5c1.6 0 3 .6 4.1 1.6l3.1-3.1C17.3 1.7 14.8 1 12 1 7.5 1 3.7 3.6 1.9 7.3l3.7 2.9C6.5 7.4 9 5 12 5z"/>
            <path fill="#4285F4" d="M23.5 12.3c0-.8-.1-1.6-.2-2.3H12v4.5h6.5c-.3 1.5-1.1 2.8-2.4 3.7l3.7 2.9c2.2-2 3.7-5 3.7-8.8z"/>
            <path fill="#FBBC05" d="M5.6 14.8c-.2-.7-.4-1.5-.4-2.3s.2-1.6.4-2.3L1.9 7.3C.7 9.7 0 10.8 0 12.5s.7 2.8 1.9 5.2l3.7-2.9z"/>
            <path fill="#34A853" d="M12 24c3.2 0 6-1.1 8-3l-3.7-2.9c-1.1.7-2.5 1.2-4.3 1.2-3 0-5.5-2.4-6.4-5.2L1.9 17C3.7 20.7 7.5 24 12 24z"/>
          </svg>
          Google
        </button>

        <button
          type="button"
          onClick={() => toast.error('GitHub SSO requires domain configuration.')}
          className="btn btn-secondary"
          style={{ justifyContent: 'center', gap: 8, fontSize: '0.84rem' }}
        >
          <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor">
            <path d="M12 0C5.37 0 0 5.37 0 12c0 5.31 3.435 9.795 8.205 11.385.6.105.825-.255.825-.57 0-.285-.015-1.23-.015-2.235-3.015.555-3.795-.735-4.035-1.41-.135-.345-.72-1.41-1.23-1.695-.42-.225-1.02-.78-.015-.795.945-.015 1.62.87 1.845 1.23 1.08 1.815 2.805 1.305 3.495.99.105-.78.42-1.305.765-1.605-2.67-.3-5.46-1.335-5.46-5.925 0-1.305.465-2.385 1.23-3.225-.12-.3-.54-1.53.12-3.18 0 0 1.005-.315 3.3 1.23.96-.27 1.98-.405 3-.405s2.04.135 3 .405c2.295-1.56 3.3-1.23 3.3-1.23.66 1.65.24 2.88.12 3.18.765.84 1.23 1.905 1.23 3.225 0 4.605-2.805 5.625-5.475 5.925.435.375.81 1.095.81 2.22 0 1.605-.015 2.895-.015 3.3 0 .315.225.69.825.57A12.02 12.02 0 0024 12c0-6.63-5.37-12-12-12z"/>
          </svg> GitHub
        </button>
      </div>

      <div style={{ display: 'flex', alignItems: 'center', gap: 16, marginBottom: 20 }}>
        <div style={{ flex: 1, height: 1, background: 'var(--color-border)' }} />
        <span style={{ fontSize: '0.72rem', color: 'var(--color-text-muted)', textTransform: 'uppercase', letterSpacing: '0.08em', fontWeight: 600 }}>OR REGISTER</span>
        <div style={{ flex: 1, height: 1, background: 'var(--color-border)' }} />
      </div>

      <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
        {/* Full Name */}
        <div>
          <label style={{ display: 'block', marginBottom: 6, fontSize: '0.8rem', fontWeight: 600, color: 'var(--color-text-secondary)' }}>
            Full Name *
          </label>
          <input
            className="input"
            placeholder="John Doe"
            value={fullName}
            onChange={(e) => { setFullName(e.target.value); setErrors((p) => ({ ...p, fullName: '' })); }}
          />
          {errors.fullName && <p style={{ color: '#EF4444', fontSize: '0.75rem', marginTop: 4 }}>{errors.fullName}</p>}
        </div>

        {/* Email */}
        <div>
          <label style={{ display: 'block', marginBottom: 6, fontSize: '0.8rem', fontWeight: 600, color: 'var(--color-text-secondary)' }}>
            Work Email *
          </label>
          <input
            className="input"
            type="email"
            placeholder="john@company.com"
            value={email}
            onChange={(e) => { setEmail(e.target.value); setErrors((p) => ({ ...p, email: '' })); }}
          />
          {errors.email && <p style={{ color: '#EF4444', fontSize: '0.75rem', marginTop: 4 }}>{errors.email}</p>}
        </div>

        {/* Password */}
        <div>
          <label style={{ display: 'block', marginBottom: 6, fontSize: '0.8rem', fontWeight: 600, color: 'var(--color-text-secondary)' }}>
            Password *
          </label>
          <div style={{ position: 'relative' }}>
            <input
              className="input"
              type={showPass ? 'text' : 'password'}
              placeholder="••••••••••••"
              value={password}
              onChange={(e) => { setPassword(e.target.value); setErrors((p) => ({ ...p, password: '' })); }}
              style={{ paddingRight: 44 }}
            />
            <button
              type="button"
              onClick={() => setShowPass(!showPass)}
              style={{ position: 'absolute', right: 12, top: '50%', transform: 'translateY(-50%)', background: 'none', border: 'none', cursor: 'pointer', color: 'var(--color-text-muted)' }}
            >
              {showPass ? <EyeOff size={16} /> : <Eye size={16} />}
            </button>
          </div>

          {/* Strength Indicator */}
          {password && (
            <div style={{ marginTop: 8 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 4 }}>
                <span style={{ fontSize: '0.7rem', color: 'var(--color-text-muted)' }}>Password Strength:</span>
                <span style={{ fontSize: '0.7rem', fontWeight: 700, color: STRENGTH_COLORS[strength] }}>
                  {STRENGTH_LABELS[strength]}
                </span>
              </div>
              <div style={{ height: 4, width: '100%', background: 'var(--color-surface-3)', borderRadius: 99, overflow: 'hidden' }}>
                <div style={{ height: '100%', width: `${(strength / 4) * 100}%`, background: STRENGTH_COLORS[strength], transition: 'all 0.3s' }} />
              </div>
            </div>
          )}
          {errors.password && <p style={{ color: '#EF4444', fontSize: '0.75rem', marginTop: 4 }}>{errors.password}</p>}
        </div>

        {/* Confirm Password */}
        <div>
          <label style={{ display: 'block', marginBottom: 6, fontSize: '0.8rem', fontWeight: 600, color: 'var(--color-text-secondary)' }}>
            Confirm Password *
          </label>
          <input
            className="input"
            type="password"
            placeholder="••••••••••••"
            value={confirmPassword}
            onChange={(e) => { setConfirmPassword(e.target.value); setErrors((p) => ({ ...p, confirmPassword: '' })); }}
          />
          {errors.confirmPassword && <p style={{ color: '#EF4444', fontSize: '0.75rem', marginTop: 4 }}>{errors.confirmPassword}</p>}
        </div>

        {/* Terms checkbox */}
        <div style={{ display: 'flex', alignItems: 'flex-start', gap: 10, marginTop: 4 }}>
          <input
            type="checkbox"
            id="terms"
            checked={agreeTerms}
            onChange={(e) => { setAgreeTerms(e.target.checked); setErrors((p) => ({ ...p, terms: '' })); }}
            style={{ marginTop: 3, accentColor: 'var(--color-primary)' }}
          />
          <label htmlFor="terms" style={{ fontSize: '0.78rem', color: 'var(--color-text-secondary)', lineHeight: 1.5, cursor: 'pointer' }}>
            I agree to the <a href="#" style={{ color: 'var(--color-primary)', fontWeight: 600 }}>Terms of Service</a> and <a href="#" style={{ color: 'var(--color-primary)', fontWeight: 600 }}>Privacy Policy</a>.
          </label>
        </div>
        {errors.terms && <p style={{ color: '#EF4444', fontSize: '0.75rem' }}>{errors.terms}</p>}

        <button type="submit" className="btn btn-primary btn-lg" disabled={isLoading} style={{ marginTop: 8, justifyContent: 'center' }}>
          {isLoading ? <Loader2 size={18} className="animate-spin" /> : <UserPlus size={18} />}
          {isLoading ? 'Creating Account...' : 'Create Free Account'}
        </button>

        <p style={{ textAlign: 'center', fontSize: '0.85rem', color: 'var(--color-text-secondary)' }}>
          Already have an account?{' '}
          <Link to="/login" style={{ color: 'var(--color-primary)', fontWeight: 700 }}>
            Sign in
          </Link>
        </p>
      </form>
    </motion.div>
  );
}
