import React from 'react';
import { Activity, ShieldCheck, BarChart3, Sparkles } from 'lucide-react';
import { useAuth } from '../hooks/useAuth.js';

export default function AuthLayout({ title, subtitle, children }) {
  const { isConfigured } = useAuth();

  return (
    <div className="auth-shell">
      <aside className="auth-aside">
        <div className="auth-aside-brand">
          <div className="auth-aside-icon">
            <Activity size={22} />
          </div>
          <div>
            <div style={{ fontWeight: 700, fontSize: '1.2rem', letterSpacing: '-0.02em' }}>BizPulse</div>
            <div style={{ fontSize: '0.8rem', opacity: 0.8 }}>Business Insight Platform</div>
          </div>
        </div>

        <div className="auth-aside-content">
          <h2>Turn raw business metrics into verified decisions.</h2>
          <p>
            Deterministic Python analytics paired with number-verified executive narratives — built for fast, reliable team reporting.
          </p>
          <div className="auth-feature-list">
            <div className="auth-feature-item">
              <BarChart3 size={18} style={{ flexShrink: 0, marginTop: 2 }} />
              <span>Automatic trend, anomaly, and driver attribution across CSV &amp; Excel datasets</span>
            </div>
            <div className="auth-feature-item">
              <ShieldCheck size={18} style={{ flexShrink: 0, marginTop: 2 }} />
              <span>Every narrative number is verified against deterministic source calculations</span>
            </div>
            <div className="auth-feature-item">
              <Sparkles size={18} style={{ flexShrink: 0, marginTop: 2 }} />
              <span>Protected multi-user access powered by Supabase Auth</span>
            </div>
          </div>
        </div>

        <div className="auth-aside-footer">
          BizPulse SaaS • Secure Email &amp; Password Authentication
        </div>
      </aside>

      <main className="auth-main">
        <div className="auth-card">
          <div className="auth-header">
            <h1>{title}</h1>
            <p>{subtitle}</p>
          </div>

          {!isConfigured && (
            <div className="warning-banner">
              <strong>Supabase not configured:</strong> Set <code>VITE_SUPABASE_URL</code> and{' '}
              <code>VITE_SUPABASE_PUBLISHABLE_KEY</code> in <code>frontend/.env</code> to enable authentication.
            </div>
          )}

          {children}
        </div>
      </main>
    </div>
  );
}
