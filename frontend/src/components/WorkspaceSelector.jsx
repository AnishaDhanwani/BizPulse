import React, { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Building2, Check, ChevronDown, Plus, Settings } from 'lucide-react';
import { useWorkspace } from '../hooks/useWorkspace.js';

export default function WorkspaceSelector() {
  const { workspaces, activeWorkspace, selectWorkspace } = useWorkspace();
  const [open, setOpen] = useState(false);
  const menuRef = useRef(null);
  const navigate = useNavigate();

  useEffect(() => {
    const handleClickOutside = (e) => {
      if (menuRef.current && !menuRef.current.contains(e.target)) {
        setOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  if (!activeWorkspace) return null;

  return (
    <div className="ws-selector" ref={menuRef}>
      <button
        type="button"
        className="ws-trigger"
        onClick={() => setOpen((prev) => !prev)}
        aria-expanded={open}
      >
        <Building2 size={15} style={{ color: '#4f46e5' }} />
        <span className="ws-trigger-name">{activeWorkspace.name}</span>
        <span className="ws-role-chip">{activeWorkspace.role}</span>
        <ChevronDown size={14} style={{ color: '#64748b' }} />
      </button>

      {open && (
        <div className="ws-dropdown">
          <div className="ws-dropdown-label">Switch Workspace</div>
          <div className="ws-dropdown-list">
            {workspaces.map((ws) => {
              const isSelected = ws.id === activeWorkspace.id;
              return (
                <button
                  key={ws.id}
                  type="button"
                  className={`ws-dropdown-item ${isSelected ? 'active' : ''}`}
                  onClick={() => {
                    selectWorkspace(ws.id);
                    setOpen(false);
                  }}
                >
                  <div style={{ textAlign: 'left' }}>
                    <div style={{ fontWeight: 600, fontSize: '0.86rem', color: '#0f172a' }}>
                      {ws.name}
                    </div>
                    <div style={{ fontSize: '0.74rem', color: '#64748b' }}>
                      {ws.industry} · {ws.currency} · {ws.role}
                    </div>
                  </div>
                  {isSelected && <Check size={15} style={{ color: '#4f46e5', flexShrink: 0 }} />}
                </button>
              );
            })}
          </div>

          <div className="ws-dropdown-divider" />

          <button
            type="button"
            className="ws-dropdown-action"
            onClick={() => {
              setOpen(false);
              navigate('/onboarding?new=1');
            }}
          >
            <Plus size={15} />
            <span>Create workspace</span>
          </button>

          <button
            type="button"
            className="ws-dropdown-action"
            onClick={() => {
              setOpen(false);
              navigate('/settings/workspace');
            }}
          >
            <Settings size={15} />
            <span>Workspace settings</span>
          </button>
        </div>
      )}
    </div>
  );
}
