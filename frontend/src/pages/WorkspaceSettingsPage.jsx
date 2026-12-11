import React, { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowLeft, Save, Trash2, UserPlus, Users, ShieldAlert } from 'lucide-react';
import { supabase } from '../lib/supabaseClient.js';
import { useAuth } from '../hooks/useAuth.js';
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

export default function WorkspaceSettingsPage() {
  const { user } = useAuth();
  const { activeWorkspace, activeRole, updateWorkspace, deleteWorkspace } = useWorkspace();
  const navigate = useNavigate();

  const canManage = activeRole === 'owner' || activeRole === 'admin';
  const isOwner = activeRole === 'owner';

  const [name, setName] = useState('');
  const [industry, setIndustry] = useState('General');
  const [currency, setCurrency] = useState('USD');
  const [timezone, setTimezone] = useState('UTC');
  const [saving, setSaving] = useState(false);
  const [saveMessage, setSaveMessage] = useState('');
  const [error, setError] = useState('');

  const [members, setMembers] = useState([]);
  const [membersLoading, setMembersLoading] = useState(false);
  const [inviteEmail, setInviteEmail] = useState('');
  const [inviteRole, setInviteRole] = useState('analyst');
  const [inviting, setInviting] = useState(false);

  const [confirmDeleteName, setConfirmDeleteName] = useState('');
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    if (!activeWorkspace) return;
    setName(activeWorkspace.name || '');
    setIndustry(activeWorkspace.industry || 'General');
    setCurrency(activeWorkspace.currency || 'USD');
    setTimezone(activeWorkspace.timezone || 'UTC');
    setConfirmDeleteName('');
    setSaveMessage('');
    setError('');
  }, [activeWorkspace]);

  const loadMembers = useCallback(async () => {
    if (!activeWorkspace || !supabase) return;
    setMembersLoading(true);
    try {
      const { data, error: rpcErr } = await supabase.rpc('get_workspace_members_with_email', {
        ws_id: activeWorkspace.id,
      });
      if (rpcErr) throw rpcErr;
      setMembers(data || []);
    } catch (err) {
      setError(err?.message || 'Failed to load workspace members.');
    } finally {
      setMembersLoading(false);
    }
  }, [activeWorkspace]);

  useEffect(() => {
    loadMembers();
  }, [loadMembers]);

  const handleSaveDetails = async (e) => {
    e.preventDefault();
    if (!canManage || !activeWorkspace) return;
    setError('');
    setSaveMessage('');
    if (name.trim().length < 2) {
      setError('Workspace name must be at least 2 characters.');
      return;
    }
    setSaving(true);
    try {
      await updateWorkspace(activeWorkspace.id, { name, industry, currency, timezone });
      setSaveMessage('Workspace details updated.');
    } catch (err) {
      setError(err?.message || 'Failed to update workspace.');
    } finally {
      setSaving(false);
    }
  };

  const handleInviteMember = async (e) => {
    e.preventDefault();
    if (!canManage || !activeWorkspace || !supabase) return;
    setError('');
    setSaveMessage('');
    if (!inviteEmail.trim()) {
      setError('Please enter an email address.');
      return;
    }
    setInviting(true);
    try {
      const { error: rpcErr } = await supabase.rpc('invite_workspace_member', {
        ws_id: activeWorkspace.id,
        member_email: inviteEmail.trim(),
        member_role: inviteRole,
      });
      if (rpcErr) throw rpcErr;
      setInviteEmail('');
      setSaveMessage('Member added to workspace.');
      await loadMembers();
    } catch (err) {
      setError(err?.message || 'Failed to add member.');
    } finally {
      setInviting(false);
    }
  };

  const handleRoleChange = async (memberId, nextRole) => {
    if (!canManage || !supabase) return;
    setError('');
    try {
      const { error: upErr } = await supabase
        .from('workspace_members')
        .update({ role: nextRole })
        .eq('id', memberId);
      if (upErr) throw upErr;
      await loadMembers();
    } catch (err) {
      setError(err?.message || 'Unable to update member role.');
    }
  };

  const handleRemoveMember = async (memberId) => {
    if (!canManage || !supabase) return;
    setError('');
    try {
      const { error: delErr } = await supabase
        .from('workspace_members')
        .delete()
        .eq('id', memberId);
      if (delErr) throw delErr;
      await loadMembers();
    } catch (err) {
      setError(err?.message || 'Unable to remove member.');
    }
  };

  const handleDeleteWorkspace = async () => {
    if (!isOwner || !activeWorkspace) return;
    if (confirmDeleteName.trim() !== activeWorkspace.name) {
      setError(`Type "${activeWorkspace.name}" exactly to confirm deletion.`);
      return;
    }
    setDeleting(true);
    setError('');
    try {
      await deleteWorkspace(activeWorkspace.id);
      navigate('/', { replace: true });
    } catch (err) {
      setError(err?.message || 'Failed to delete workspace.');
      setDeleting(false);
    }
  };

  if (!activeWorkspace) return null;

  return (
    <div className="container" style={{ maxWidth: 880 }}>
      <div className="header">
        <div>
          <Link to="/" style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: '0.88rem', marginBottom: 6 }}>
            <ArrowLeft size={15} /> Back to Dashboard
          </Link>
          <h1 style={{ margin: 0, fontSize: '1.5rem' }}>Workspace Settings</h1>
          <p style={{ margin: '4px 0 0', color: '#64748b', fontSize: '0.9rem' }}>
            Manage <strong>{activeWorkspace.name}</strong> details, team access, and lifecycle.
          </p>
        </div>
        <span className="badge badge-blue">Your role: {activeRole}</span>
      </div>

      {error && <div className="error-banner">{error}</div>}
      {saveMessage && <div className="success-banner">{saveMessage}</div>}

      <div className="card" style={{ marginBottom: 20 }}>
        <h2 style={{ margin: '0 0 16px', fontSize: '1.1rem' }}>General Details</h2>
        {!canManage && (
          <div className="warning-banner">
            Only workspace owners and admins can edit workspace settings.
          </div>
        )}
        <form className="auth-form" onSubmit={handleSaveDetails}>
          <div className="field-group">
            <label className="field-label" htmlFor="edit-ws-name">Workspace name</label>
            <input
              id="edit-ws-name"
              className="input"
              value={name}
              onChange={(e) => setName(e.target.value)}
              disabled={!canManage}
              required
            />
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: 12 }}>
            <div className="field-group">
              <label className="field-label" htmlFor="edit-ws-industry">Industry</label>
              <select
                id="edit-ws-industry"
                className="input"
                value={industry}
                onChange={(e) => setIndustry(e.target.value)}
                disabled={!canManage}
              >
                {INDUSTRIES.map((ind) => (
                  <option key={ind} value={ind}>{ind}</option>
                ))}
              </select>
            </div>

            <div className="field-group">
              <label className="field-label" htmlFor="edit-ws-currency">Currency</label>
              <select
                id="edit-ws-currency"
                className="input"
                value={currency}
                onChange={(e) => setCurrency(e.target.value)}
                disabled={!canManage}
              >
                {CURRENCIES.map((cur) => (
                  <option key={cur} value={cur}>{cur}</option>
                ))}
              </select>
            </div>

            <div className="field-group">
              <label className="field-label" htmlFor="edit-ws-tz">Timezone</label>
              <select
                id="edit-ws-tz"
                className="input"
                value={timezone}
                onChange={(e) => setTimezone(e.target.value)}
                disabled={!canManage}
              >
                {TIMEZONES.map((tz) => (
                  <option key={tz} value={tz}>{tz}</option>
                ))}
              </select>
            </div>
          </div>

          {canManage && (
            <div>
              <button className="btn btn-primary" type="submit" disabled={saving}>
                <Save size={15} />
                {saving ? 'Saving…' : 'Save changes'}
              </button>
            </div>
          )}
        </form>
      </div>

      <div className="card" style={{ marginBottom: 20 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 14 }}>
          <Users size={18} style={{ color: '#4f46e5' }} />
          <h2 style={{ margin: 0, fontSize: '1.1rem' }}>Workspace Members ({members.length})</h2>
        </div>

        {canManage && (
          <form onSubmit={handleInviteMember} className="controls-row" style={{ marginBottom: 18 }}>
            <input
              className="input"
              type="email"
              placeholder="Add existing user by email (e.g., teammate@company.com)"
              value={inviteEmail}
              onChange={(e) => setInviteEmail(e.target.value)}
            />
            <select
              className="input"
              style={{ flex: 'unset', minWidth: 130 }}
              value={inviteRole}
              onChange={(e) => setInviteRole(e.target.value)}
            >
              <option value="admin">Admin</option>
              <option value="analyst">Analyst</option>
              <option value="viewer">Viewer</option>
            </select>
            <button className="btn btn-primary" type="submit" disabled={inviting}>
              <UserPlus size={15} />
              {inviting ? 'Adding…' : 'Add member'}
            </button>
          </form>
        )}

        {membersLoading ? (
          <div style={{ color: '#64748b', fontSize: '0.9rem' }}>Loading members…</div>
        ) : (
          <table className="drivers-table">
            <thead>
              <tr>
                <th>Member</th>
                <th>Role</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {members.map((m) => {
                const isSelf = m.user_id === user?.id;
                const isMemberOwner = m.role === 'owner';
                return (
                  <tr key={m.id}>
                    <td>
                      <div style={{ fontWeight: 600 }}>
                        {m.full_name || m.email || m.user_id}
                        {isSelf && <span style={{ color: '#64748b', fontWeight: 400 }}> (you)</span>}
                      </div>
                      {m.email && <div style={{ fontSize: '0.76rem', color: '#64748b' }}>{m.email}</div>}
                    </td>
                    <td>
                      {canManage && !isMemberOwner ? (
                        <select
                          className="input"
                          style={{ padding: '4px 8px', minWidth: 110, fontSize: '0.82rem' }}
                          value={m.role}
                          onChange={(e) => handleRoleChange(m.id, e.target.value)}
                        >
                          <option value="admin">admin</option>
                          <option value="analyst">analyst</option>
                          <option value="viewer">viewer</option>
                        </select>
                      ) : (
                        <span className="badge badge-blue">{m.role}</span>
                      )}
                    </td>
                    <td>
                      {canManage && !isMemberOwner && !isSelf ? (
                        <button
                          type="button"
                          className="btn btn-secondary"
                          style={{ padding: '5px 10px', fontSize: '0.78rem', color: '#dc2626' }}
                          onClick={() => handleRemoveMember(m.id)}
                        >
                          Remove
                        </button>
                      ) : (
                        <span style={{ color: '#94a3b8', fontSize: '0.78rem' }}>—</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>

      {isOwner && (
        <div className="card" style={{ borderColor: '#fecaca', background: '#fffbfb' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8, color: '#b91c1c' }}>
            <ShieldAlert size={18} />
            <h2 style={{ margin: 0, fontSize: '1.1rem' }}>Danger Zone</h2>
          </div>
          <p style={{ margin: '0 0 14px', fontSize: '0.88rem', color: '#7f1d1d' }}>
            Deleting this workspace permanently removes all datasets and analysis runs inside it.
          </p>
          <div className="controls-row">
            <input
              className="input"
              placeholder={`Type "${activeWorkspace.name}" to confirm`}
              value={confirmDeleteName}
              onChange={(e) => setConfirmDeleteName(e.target.value)}
            />
            <button
              type="button"
              className="btn"
              style={{ background: '#dc2626', color: '#ffffff' }}
              disabled={deleting || confirmDeleteName.trim() !== activeWorkspace.name}
              onClick={handleDeleteWorkspace}
            >
              <Trash2 size={15} />
              {deleting ? 'Deleting…' : 'Delete workspace'}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
