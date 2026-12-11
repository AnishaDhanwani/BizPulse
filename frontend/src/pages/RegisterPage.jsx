import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { CheckCircle2, Eye, EyeOff, Lock, Mail, MailCheck, User, UserPlus } from 'lucide-react';
import AuthLayout from '../components/AuthLayout.jsx';
import { useAuth } from '../hooks/useAuth.js';

function validatePassword(pw) {
  return {
    minLength: pw.length >= 8,
    hasUpper: /[A-Z]/.test(pw),
    hasLower: /[a-z]/.test(pw),
    hasNumber: /\d/.test(pw),
  };
}

export default function RegisterPage() {
  const { signUp, user, loading: authLoading } = useAuth();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [confirmationEmail, setConfirmationEmail] = useState('');

  useEffect(() => {
    if (!authLoading && user) {
      navigate('/', { replace: true });
    }
  }, [authLoading, user, navigate]);

  const rules = useMemo(() => validatePassword(password), [password]);
  const passwordValid = rules.minLength && rules.hasUpper && rules.hasLower && rules.hasNumber;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');

    if (!fullName.trim()) {
      setError('Please enter your full name.');
      return;
    }
    if (!email.trim()) {
      setError('Please enter a valid email address.');
      return;
    }
    if (!passwordValid) {
      setError('Please choose a stronger password that meets all requirements.');
      return;
    }
    if (password !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }

    setSubmitting(true);
    try {
      const data = await signUp({ fullName, email, password });
      if (data?.session) {
        navigate('/', { replace: true });
      } else {
        setConfirmationEmail(email.trim());
      }
    } catch (err) {
      setError(err?.message || 'Unable to create account. Please try again.');
    } finally {
      setSubmitting(false);
    }
  };

  if (confirmationEmail) {
    return (
      <AuthLayout
        title="Check your email"
        subtitle="We sent a verification link to confirm your BizPulse account."
      >
        <div className="success-banner" style={{ display: 'flex', gap: 12, alignItems: 'flex-start' }}>
          <MailCheck size={20} style={{ flexShrink: 0, marginTop: 2 }} />
          <div>
            <strong>Verification email sent</strong>
            <div style={{ marginTop: 4 }}>
              Open the confirmation link sent to <strong>{confirmationEmail}</strong> to activate your account, then sign in.
            </div>
          </div>
        </div>
        <Link to="/login" className="btn btn-primary auth-submit" style={{ textDecoration: 'none' }}>
          Return to Sign in
        </Link>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout
      title="Create your account"
      subtitle="Start generating verified analytics insights with BizPulse."
    >
      {error && <div className="error-banner">{error}</div>}

      <form className="auth-form" onSubmit={handleSubmit} noValidate>
        <div className="field-group">
          <label className="field-label" htmlFor="reg-name">
            Full name
          </label>
          <div className="input-wrap has-icon-left">
            <User size={16} className="input-icon-left" />
            <input
              id="reg-name"
              className="input"
              type="text"
              autoComplete="name"
              placeholder="Alex Morgan"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              required
            />
          </div>
        </div>

        <div className="field-group">
          <label className="field-label" htmlFor="reg-email">
            Work email
          </label>
          <div className="input-wrap has-icon-left">
            <Mail size={16} className="input-icon-left" />
            <input
              id="reg-email"
              className="input"
              type="email"
              autoComplete="email"
              placeholder="you@company.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </div>
        </div>

        <div className="field-group">
          <label className="field-label" htmlFor="reg-password">
            Password
          </label>
          <div className="input-wrap has-icon-left has-icon-right">
            <Lock size={16} className="input-icon-left" />
            <input
              id="reg-password"
              className="input"
              type={showPassword ? 'text' : 'password'}
              autoComplete="new-password"
              placeholder="Create a strong password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
            <button
              type="button"
              className="input-icon-btn"
              aria-label={showPassword ? 'Hide password' : 'Show password'}
              onClick={() => setShowPassword((prev) => !prev)}
            >
              {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
            </button>
          </div>
          <div className="pw-rules">
            <span className={`pw-rule ${rules.minLength ? 'valid' : ''}`}>
              <CheckCircle2 size={13} /> 8+ characters
            </span>
            <span className={`pw-rule ${rules.hasUpper ? 'valid' : ''}`}>
              <CheckCircle2 size={13} /> Uppercase letter
            </span>
            <span className={`pw-rule ${rules.hasLower ? 'valid' : ''}`}>
              <CheckCircle2 size={13} /> Lowercase letter
            </span>
            <span className={`pw-rule ${rules.hasNumber ? 'valid' : ''}`}>
              <CheckCircle2 size={13} /> Number
            </span>
          </div>
        </div>

        <div className="field-group">
          <label className="field-label" htmlFor="reg-confirm">
            Confirm password
          </label>
          <div className="input-wrap has-icon-left has-icon-right">
            <Lock size={16} className="input-icon-left" />
            <input
              id="reg-confirm"
              className="input"
              type={showConfirm ? 'text' : 'password'}
              autoComplete="new-password"
              placeholder="Re-enter your password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              required
            />
            <button
              type="button"
              className="input-icon-btn"
              aria-label={showConfirm ? 'Hide password' : 'Show password'}
              onClick={() => setShowConfirm((prev) => !prev)}
            >
              {showConfirm ? <EyeOff size={16} /> : <Eye size={16} />}
            </button>
          </div>
        </div>

        <button className="btn btn-primary auth-submit" type="submit" disabled={submitting}>
          <UserPlus size={17} />
          {submitting ? 'Creating account…' : 'Create account'}
        </button>
      </form>

      <div className="auth-footer">
        Already have an account? <Link to="/login">Sign in</Link>
      </div>
    </AuthLayout>
  );
}
