import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { ArrowLeft, Building2, Globe, Coins, Briefcase, Rocket } from 'lucide-react';
import AuthLayout from '../components/AuthLayout.jsx';
import { useWorkspace } from '../hooks/useWorkspace.js';

const INDUSTRIES = [
  'SaaS & Technology',
  'E-Commerce & Retail',
  'Financial Services',
  'Healthcare',
  'Manufacturing & Logistics',
  'Marketing & Agency',
  'General',
];

const CURRENCIES = ['USD', 'EUR', 'GBP', 'INR', 'CAD', 'AUD', 'SGD', 'JPY'];

const TIMEZONES = [
  'UTC',
  'America/New_York',
  'America/Chicago',
  'America/Los_Angeles',
  'Europe/London',
  'Europe/Berlin',
  'Asia/Kolkata',
  'Asia/Singapore',
  'Asia/Tokyo',
  'Australia/Sydney',
];

export default function OnboardingPage() {
  const { workspaces, loading: wsLoading, createWorkspace } = useWorkspace();
  const [searchParams] = useSearchParams();
  const isCreatingAdditional = searchParams.get('new') === '1';
  const navigate = useNavigate();

  const detectedTz = Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC';
  const [name, setName] = useState('');
  const [industry, setIndustry] = useState('SaaS & Technology');
  const [currency, setCurrency] = useState('USD');
  const [timezone, setTimezone] = useState(
    TIMEZONES.includes(detectedTz) ? detectedTz : 'UTC'
  );
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  // Prevent duplicate workspace creation on browser refresh when user already has a workspace
  useEffect(() => {
    if (!wsLoading && workspaces.length > 0 && !isCreatingAdditional) {
      navigate('/', { replace: true });
    }
  }, [wsLoading, workspaces.length, isCreatingAdditional, navigate]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (name.trim().length < 2) {
      setError('Business name must be at least 2 characters.');
      return;
    }

    setSubmitting(true);
    try {
      await createWorkspace({ name, industry, currency, timezone });
      navigate('/', { replace: true });
    } catch (err) {
      setError(err?.message || 'Unable to create workspace. Please try again.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthLayout
      title={isCreatingAdditional ? 'Create a new workspace' : 'Set up your business workspace'}
      subtitle="Organize your datasets, analytics runs, and team members in a dedicated workspace."
    >
      {error && <div className="error-banner">{error}</div>}

      <form className="auth-form" onSubmit={handleSubmit} noValidate>
        <div className="field-group">
          <label className="field-label" htmlFor="ws-name">
            Business name
          </label>
          <div className="input-wrap has-icon-left">
            <Building2 size={16} className="input-icon-left" />
            <input
              id="ws-name"
              className="input"
              type="text"
              placeholder="Acme Analytics Inc."
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
            />
          </div>
        </div>

        <div className="field-group">
          <label className="field-label" htmlFor="ws-industry">
            Industry
          </label>
          <div className="input-wrap has-icon-left">
            <Briefcase size={16} className="input-icon-left" />
            <select
              id="ws-industry"
              className="input"
              value={industry}
              onChange={(e) => setIndustry(e.target.value)}
            >
              {INDUSTRIES.map((ind) => (
                <option key={ind} value={ind}>
                  {ind}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
          <div className="field-group">
            <label className="field-label" htmlFor="ws-currency">
              Currency
            </label>
            <div className="input-wrap has-icon-left">
              <Coins size={16} className="input-icon-left" />
              <select
                id="ws-currency"
                className="input"
                value={currency}
                onChange={(e) => setCurrency(e.target.value)}
              >
                {CURRENCIES.map((cur) => (
                  <option key={cur} value={cur}>
                    {cur}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="field-group">
            <label className="field-label" htmlFor="ws-timezone">
              Timezone
            </label>
            <div className="input-wrap has-icon-left">
              <Globe size={16} className="input-icon-left" />
              <select
                id="ws-timezone"
                className="input"
                value={timezone}
                onChange={(e) => setTimezone(e.target.value)}
              >
                {TIMEZONES.map((tz) => (
                  <option key={tz} value={tz}>
                    {tz}
                  </option>
                ))}
              </select>
            </div>
          </div>
        </div>

        <button className="btn btn-primary auth-submit" type="submit" disabled={submitting}>
          <Rocket size={16} />
          {submitting ? 'Creating workspace…' : 'Create workspace & continue'}
        </button>
      </form>

      {isCreatingAdditional && workspaces.length > 0 && (
        <div className="auth-footer">
          <Link to="/" style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
            <ArrowLeft size={15} /> Back to Dashboard
          </Link>
        </div>
      )}
    </AuthLayout>
  );
}
