import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Activity, Cpu, FolderOpen, LogOut, ShieldCheck, Sparkles, Upload, User as UserIcon } from 'lucide-react';
import { analyzeSample, analyzeUpload, fetchAuthMe, fetchHealth } from '../api.js';
import { supabase } from '../lib/supabaseClient.js';
import { useAuth } from '../hooks/useAuth.js';
import { useWorkspace } from '../hooks/useWorkspace.js';
import WorkspaceSelector from '../components/WorkspaceSelector.jsx';
import FileUpload from '../components/FileUpload.jsx';
import DataProfileCard from '../components/DataProfileCard.jsx';
import InsightCard from '../components/InsightCard.jsx';

export default function DashboardPage() {
  const { user, accessToken, signOut } = useAuth();
  const { activeWorkspace, activeRole } = useWorkspace();
  const uploadSectionRef = useRef(null);

  const [health, setHealth] = useState(null);
  const [verifiedUser, setVerifiedUser] = useState(null);
  const [datasets, setDatasets] = useState([]);
  const [runsByDataset, setRunsByDataset] = useState({});
  const [activeDatasetId, setActiveDatasetId] = useState(null);
  const [wsDataLoading, setWsDataLoading] = useState(false);

  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [signingOut, setSigningOut] = useState(false);
  const [error, setError] = useState('');
  const [impactFilter, setImpactFilter] = useState('all');
  const [metricFilter, setMetricFilter] = useState('all');

  const canWrite = activeRole === 'owner' || activeRole === 'admin' || activeRole === 'analyst';

  useEffect(() => {
    fetchHealth().then(setHealth).catch(() => setHealth({ status: 'offline' }));
  }, []);

  useEffect(() => {
    if (!accessToken) return;
    fetchAuthMe(accessToken)
      .then(setVerifiedUser)
      .catch(() => setVerifiedUser(null));
  }, [accessToken]);

  const loadWorkspaceData = useCallback(async (workspaceId, preferredDatasetId = null) => {
    if (!workspaceId || !supabase) {
      setDatasets([]);
      setRunsByDataset({});
      setActiveDatasetId(null);
      setResult(null);
      return;
    }

    setWsDataLoading(true);
    setError('');
    try {
      const [{ data: dsRows, error: dsErr }, { data: runRows, error: runErr }] = await Promise.all([
        supabase
          .from('datasets')
          .select('*')
          .eq('workspace_id', workspaceId)
          .order('created_at', { ascending: false }),
        supabase
          .from('analysis_runs')
          .select('*')
          .eq('workspace_id', workspaceId)
          .order('created_at', { ascending: false }),
      ]);

      if (dsErr) throw dsErr;
      if (runErr) throw runErr;

      const list = dsRows || [];
      const runMap = {};
      for (const run of runRows || []) {
        if (!runMap[run.dataset_id]) {
          runMap[run.dataset_id] = run;
        }
      }

      setDatasets(list);
      setRunsByDataset(runMap);

      const target = list.find((d) => d.id === preferredDatasetId) || list[0] || null;
      setActiveDatasetId(target?.id ?? null);
      if (target && runMap[target.id]?.findings?.profile) {
        setResult(runMap[target.id].findings);
      } else {
        setResult(null);
      }
    } catch (err) {
      setError(err?.message || 'Failed to load workspace datasets.');
    } finally {
      setWsDataLoading(false);
    }
  }, []);

  useEffect(() => {
    setResult(null);
    setImpactFilter('all');
    setMetricFilter('all');
    if (activeWorkspace?.id) {
      loadWorkspaceData(activeWorkspace.id);
    }
  }, [activeWorkspace?.id, loadWorkspaceData]);

  const persistIfNeeded = async (data) => {
    if (!activeWorkspace || !user || !supabase) return data.dataset_id || null;
    if (data.dataset_id) return data.dataset_id;

    const ext = data.dataset_name?.split('.').pop()?.toLowerCase() || 'csv';
    const { data: dsRow, error: dsErr } = await supabase
      .from('datasets')
      .insert({
        workspace_id: activeWorkspace.id,
        name: data.dataset_name,
        file_type: ext,
        record_count: data.profile.row_count,
        column_count: data.profile.column_count,
        uploaded_by: user.id,
      })
      .select()
      .single();

    if (dsErr) throw dsErr;

    const { error: runErr } = await supabase.from('analysis_runs').insert({
      dataset_id: dsRow.id,
      workspace_id: activeWorkspace.id,
      status: 'completed',
      findings: {
        dataset_name: data.dataset_name,
        llm_mode: data.llm_mode,
        profile: data.profile,
        findings: data.findings,
        insights: data.insights,
      },
    });
    if (runErr) throw runErr;
    return dsRow.id;
  };

  const handleRunSample = async (context) => {
    if (!canWrite) {
      setError('Viewers cannot run new analyses. Ask a workspace admin to upgrade your role.');
      return;
    }
    setLoading(true);
    setError('');
    try {
      const data = await analyzeSample(context, accessToken, activeWorkspace?.id || '');
      const savedDatasetId = await persistIfNeeded(data);
      setResult(data);
      setImpactFilter('all');
      setMetricFilter('all');
      if (activeWorkspace?.id) {
        await loadWorkspaceData(activeWorkspace.id, savedDatasetId);
      }
    } catch (e) {
      setError(e.message || 'Failed to analyze sample dataset');
    } finally {
      setLoading(false);
    }
  };

  const handleUpload = async (file, context) => {
    if (!canWrite) {
      setError('Viewers cannot upload datasets. Ask a workspace admin to upgrade your role.');
      return;
    }
    setLoading(true);
    setError('');
    try {
      const data = await analyzeUpload(file, context, accessToken, activeWorkspace?.id || '');
      const savedDatasetId = await persistIfNeeded(data);
      setResult(data);
      setImpactFilter('all');
      setMetricFilter('all');
      if (activeWorkspace?.id) {
        await loadWorkspaceData(activeWorkspace.id, savedDatasetId);
      }
    } catch (e) {
      setError(e.message || 'Failed to analyze uploaded file');
    } finally {
      setLoading(false);
    }
  };

  const handleSelectDataset = (ds) => {
    setActiveDatasetId(ds.id);
    setImpactFilter('all');
    setMetricFilter('all');
    const run = runsByDataset[ds.id];
    if (run?.findings?.profile) {
      setResult(run.findings);
    } else {
      setResult(null);
    }
  };

  const handleSignOut = async () => {
    setSigningOut(true);
    try {
      await signOut();
    } catch (e) {
      setError(e.message || 'Failed to sign out');
      setSigningOut(false);
    }
  };

  const filteredInsights = useMemo(() => {
    if (!result?.insights) return [];
    return result.insights.filter((ins) => {
      if (impactFilter !== 'all' && ins.impact !== impactFilter) return false;
      if (metricFilter !== 'all' && ins.finding.metric !== metricFilter) return false;
      return true;
    });
  }, [result, impactFilter, metricFilter]);

  const displayName = user?.user_metadata?.full_name || user?.email || 'Account';

  return (
    <div className="container">
      <header className="header">
        <div className="brand">
          <div className="brand-icon">
            <Activity size={22} />
          </div>
          <div>
            <h1>BizPulse</h1>
            <p>Deterministic Analytics → Validated Business Insights</p>
          </div>
        </div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
          <WorkspaceSelector />
          {health && (
            <span className={`badge ${health.status === 'ok' ? 'badge-green' : 'badge-red'}`}>
              API: {health.status === 'ok' ? 'Online' : 'Offline'}
            </span>
          )}
          {verifiedUser && (
            <span className="badge badge-green" title={`Verified ID: ${verifiedUser.id}`}>
              <ShieldCheck size={13} />
              JWT Verified
            </span>
          )}
          {result && (
            <span className="badge badge-blue">
              <Cpu size={13} />
              Narrator: {result.llm_mode === 'openai' ? 'OpenAI API' : 'Deterministic Fallback'}
            </span>
          )}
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

      {error && <div className="error-banner">{error}</div>}

      {canWrite ? (
        <div ref={uploadSectionRef}>
          <FileUpload onUpload={handleUpload} onRunSample={handleRunSample} loading={loading} />
        </div>
      ) : (
        <div className="warning-banner">
          You have <strong>viewer</strong> access in <strong>{activeWorkspace?.name}</strong>. You can inspect existing datasets and insights.
        </div>
      )}

      {datasets.length > 0 && (
        <div className="card" style={{ marginBottom: 20 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 700, fontSize: '0.95rem' }}>
              <FolderOpen size={17} style={{ color: '#4f46e5' }} />
              <span>Workspace Datasets ({datasets.length})</span>
            </div>
            <span style={{ fontSize: '0.8rem', color: '#64748b' }}>
              Scoped to {activeWorkspace?.name} ({activeWorkspace?.currency})
            </span>
          </div>
          <div className="dataset-strip">
            {datasets.map((ds) => (
              <button
                key={ds.id}
                type="button"
                className={`dataset-chip ${ds.id === activeDatasetId ? 'active' : ''}`}
                onClick={() => handleSelectDataset(ds)}
              >
                <span>{ds.name}</span>
                <span style={{ fontSize: '0.72rem', opacity: 0.75 }}>
                  {ds.record_count.toLocaleString()} rows
                </span>
              </button>
            ))}
          </div>
        </div>
      )}

      {!wsDataLoading && datasets.length === 0 && !result && (
        <div className="card empty-state-card">
          <div className="empty-state-icon">
            <Upload size={24} />
          </div>
          <h2 style={{ margin: '0 0 8px', fontSize: '1.2rem' }}>
            {activeWorkspace?.name} has no datasets yet
          </h2>
          <p style={{ margin: '0 auto 20px', maxWidth: 460, color: '#64748b', fontSize: '0.92rem' }}>
            Upload a CSV or Excel file above to generate deterministic analytics, anomaly detection, and verified insights for this workspace.
          </p>
          {canWrite && (
            <div style={{ display: 'flex', gap: 10, justifyContent: 'center', flexWrap: 'wrap' }}>
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => uploadSectionRef.current?.querySelector('input[type="file"]')?.click()}
              >
                <Upload size={16} />
                Upload Dataset
              </button>
              <button
                type="button"
                className="btn btn-secondary"
                disabled={loading}
                onClick={() => handleRunSample('')}
              >
                <Sparkles size={16} />
                {loading ? 'Analyzing…' : 'Try Sample Dataset'}
              </button>
            </div>
          )}
        </div>
      )}

      {result && (
        <>
          <DataProfileCard profile={result.profile} datasetName={result.dataset_name} />

          <div className="insights-header">
            <h2 style={{ margin: 0, fontSize: '1.2rem' }}>
              Top Insights ({filteredInsights.length})
            </h2>
            <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
              <select
                className="input"
                style={{ minWidth: 140, flex: 'unset' }}
                value={impactFilter}
                onChange={(e) => setImpactFilter(e.target.value)}
              >
                <option value="all">All Impacts</option>
                <option value="high">High Impact</option>
                <option value="medium">Medium Impact</option>
                <option value="low">Low Impact</option>
              </select>
              <select
                className="input"
                style={{ minWidth: 160, flex: 'unset' }}
                value={metricFilter}
                onChange={(e) => setMetricFilter(e.target.value)}
              >
                <option value="all">All Metrics</option>
                {result.profile.metrics.map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="insights-list">
            {filteredInsights.length === 0 ? (
              <div className="card" style={{ color: '#64748b' }}>
                No insights match the selected filters (or no significant changes were detected).
              </div>
            ) : (
              filteredInsights.map((insight) => (
                <InsightCard key={insight.finding_id} insight={insight} />
              ))
            )}
          </div>
        </>
      )}
    </div>
  );
}
