import React, { useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { CheckCircle2, Eye, EyeOff, KeyRound, Lock } from 'lucide-react';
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

export default function ResetPasswordPage() {
  const { updatePassword, session, loading } = useAuth();
  const navigate = useNavigate();

  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState(false);

  const rules = useMemo(() => validatePassword(password), [password]);
  const passwordValid = rules.minLength && rules.hasUpper && rules.hasLower && rules.hasNumber;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');

    if (!passwordValid) {
      setError('Please choose a password that meets all requirements.');
      return;
    }
    if (password !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }

    setSubmitting(true);
    try {
      await updatePassword(password);
      setSuccess(true);
      setTimeout(() => navigate('/', { replace: true }), 1200);
    } catch (err) {
      setError(err?.message || 'Unable to update password. Your reset link may have expired.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthLayout
      title="Set a new password"
      subtitle="Choose a strong new password for your BizPulse account."
    >
      {error && <div className="error-banner">{error}</div>}
      {success && (
        <div className="success-banner">
          Password updated successfully. Redirecting you to the dashboard…
        </div>
      )}

      {!loading && !session && !success && (
        <div className="warning-banner">
          No active password recovery session was detected. Please open the link from your reset email or{' '}
          <Link to="/forgot-password">request a new reset link</Link>.
        </div>
      )}

      <form className="auth-form" onSubmit={handleSubmit} noValidate>
        <div className="field-group">
          <label className="field-label" htmlFor="reset-password">
            New password
          </label>
          <div className="input-wrap has-icon-left has-icon-right">
            <Lock size={16} className="input-icon-left" />
            <input
              id="reset-password"
              className="input"
              type={showPassword ? 'text' : 'password'}
              autoComplete="new-password"
              placeholder="Enter new password"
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
          <label className="field-label" htmlFor="reset-confirm">
            Confirm new password
          </label>
          <div className="input-wrap has-icon-left has-icon-right">
            <Lock size={16} className="input-icon-left" />
            <input
              id="reset-confirm"
              className="input"
              type={showConfirm ? 'text' : 'password'}
              autoComplete="new-password"
              placeholder="Confirm new password"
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

        <button
          className="btn btn-primary auth-submit"
          type="submit"
          disabled={submitting || !session || success}
        >
          <KeyRound size={16} />
          {submitting ? 'Updating password…' : 'Update password'}
        </button>
      </form>

      <div className="auth-footer">
        <Link to="/login">Return to Sign in</Link>
      </div>
    </AuthLayout>
  );
}
