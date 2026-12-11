import React from 'react';
import { Navigate } from 'react-router-dom';
import { useWorkspace } from '../hooks/useWorkspace.js';

export default function WorkspaceGate({ children }) {
  const { workspaces, loading } = useWorkspace();

  if (loading) {
    return (
      <div className="loading-screen">
        <div className="spinner" />
        <span>Loading your business workspaces…</span>
      </div>
    );
  }

  if (workspaces.length === 0) {
    return <Navigate to="/onboarding" replace />;
  }

  return children;
}
