import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, Mail, Send } from 'lucide-react';
import AuthLayout from '../components/AuthLayout.jsx';
import { useAuth } from '../hooks/useAuth.js';

export default function ForgotPasswordPage() {
  const { resetPassword } = useAuth();
  const [email, setEmail] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [sent, setSent] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (!email.trim()) {
      setError('Please enter your email address.');
      return;
    }
    setSubmitting(true);
    try {
      await resetPassword(email);
      setSent(true);
    } catch (err) {
      setError(err?.message || 'Unable to send reset email. Please try again.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthLayout
      title="Reset your password"
      subtitle="Enter your account email and we will send you a password reset link."
    >
      {error && <div className="error-banner">{error}</div>}
      {sent && (
        <div className="success-banner">
          Password reset instructions have been sent to <strong>{email.trim()}</strong>. Check your inbox and follow the link to set a new password.
        </div>
      )}

      <form className="auth-form" onSubmit={handleSubmit} noValidate>
        <div className="field-group">
          <label className="field-label" htmlFor="forgot-email">
            Account email
          </label>
          <div className="input-wrap has-icon-left">
            <Mail size={16} className="input-icon-left" />
            <input
              id="forgot-email"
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

        <button className="btn btn-primary auth-submit" type="submit" disabled={submitting}>
          <Send size={16} />
          {submitting ? 'Sending reset link…' : 'Send reset link'}
        </button>
      </form>

      <div className="auth-footer">
        <Link to="/login" style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
          <ArrowLeft size={15} /> Back to Sign in
        </Link>
      </div>
    </AuthLayout>
  );
}
