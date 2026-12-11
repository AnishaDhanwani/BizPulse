import React, { useState } from 'react';
import { NavLink } from 'react-router-dom';
import { Activity, BarChart3, FolderOpen, History, LogOut, User as UserIcon } from 'lucide-react';
import { useAuth } from '../hooks/useAuth.js';
import WorkspaceSelector from './WorkspaceSelector.jsx';

export default function AppHeader({ extraBadges = null }) {
  const { user, signOut } = useAuth();
  const [signingOut, setSigningOut] = useState(false);

  const displayName = user?.user_metadata?.full_name || user?.email || 'Account';

  const handleSignOut = async () => {
    setSigningOut(true);
    try {
      await signOut();
    } catch {
      setSigningOut(false);
    }
  };

  return (
    <header className="header">
      <div style={{ display: 'flex', alignItems: 'center', gap: 24, flexWrap: 'wrap' }}>
        <NavLink to="/" className="brand" style={{ textDecoration: 'none' }}>
          <div className="brand-icon">
            <Activity size={22} />
          </div>
          <div>
            <h1>BizPulse</h1>
            <p>Deterministic Analytics → Validated Insights</p>
          </div>
        </NavLink>

        <nav className="nav-links" aria-label="Main navigation">
          <NavLink
            to="/"
            end
            className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}
          >
            <BarChart3 size={15} />
            <span>Dashboard</span>
          </NavLink>
          <NavLink
            to="/datasets"
            className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}
          >
            <FolderOpen size={15} />
            <span>Datasets</span>
          </NavLink>
          <NavLink
            to="/history"
            className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}
          >
            <History size={15} />
            <span>History</span>
          </NavLink>
        </nav>
      </div>

      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
        <WorkspaceSelector />
        {extraBadges}
        <span className="user-pill" title={user?.email || ''}>
          <UserIcon size={14} />
          <span>{displayName}</span>
        </span>
        <button
          type="button"
          className="btn btn-secondary"
          style={{ padding: '6px 12px', fontSize: '0.82rem' }}
          onClick={handleSignOut}
          disabled={signingOut}
        >
          <LogOut size={14} />
          {signingOut ? 'Signing out…' : 'Sign out'}
        </button>
      </div>
    </header>
  );
}
