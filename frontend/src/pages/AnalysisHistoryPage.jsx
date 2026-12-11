import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { FolderOpen, History, Play, Trash2 } from 'lucide-react';
import { supabase } from '../lib/supabaseClient.js';
import { useWorkspace } from '../hooks/useWorkspace.js';
import AppHeader from '../components/AppHeader.jsx';
import ConfirmDialog from '../components/ConfirmDialog.jsx';

export default function AnalysisHistoryPage() {
  const { activeWorkspace, activeRole } = useWorkspace();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const canDelete = activeRole === 'owner' || activeRole === 'admin';

  const [runs, setRuns] = useState([]);
  const [datasetsMap, setDatasetsMap] = useState({});
  const [datasetList, setDatasetList] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [datasetFilter, setDatasetFilter] = useState(searchParams.get('dataset') || 'all');
  const [statusFilter, setStatusFilter] = useState('all');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');

  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const loadHistory = useCallback(async () => {
    if (!activeWorkspace?.id || !supabase) {
      setRuns([]);
      setDatasetsMap({});
      setDatasetList([]);
      setLoading(false);
      return;
    }

    setLoading(true);
    setError('');
    try {
      const [{ data: dsRows, error: dsErr }, { data: runRows, error: runErr }] = await Promise.all([
        supabase
          .from('datasets')
          .select('id, name, version_number, file_type')
          .eq('workspace_id', activeWorkspace.id)
          .order('created_at', { ascending: false }),
        supabase
          .from('analysis_runs')
          .select('*')
          .eq('workspace_id', activeWorkspace.id)
          .order('created_at', { ascending: false }),
      ]);

      if (dsErr) throw dsErr;
      if (runErr) throw runErr;

      const map = {};
      for (const ds of dsRows || []) {
        map[ds.id] = ds;
      }
      setDatasetList(dsRows || []);
      setDatasetsMap(map);
      setRuns(runRows || []);
    } catch (err) {
      setError(err?.message || 'Failed to load analysis history.');
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace?.id]);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  const filteredRuns = useMemo(() => {
    return runs.filter((run) => {
      if (datasetFilter !== 'all' && run.dataset_id !== datasetFilter) return false;
      if (statusFilter !== 'all' && run.status !== statusFilter) return false;

      const created = new Date(run.created_at);
      if (dateFrom) {
        const fromDt = new Date(`${dateFrom}T00:00:00`);
        if (created < fromDt) return false;
      }
      if (dateTo) {
        const toDt = new Date(`${dateTo}T23:59:59`);
        if (created > toDt) return false;
      }
      return true;
    });
  }, [runs, datasetFilter, statusFilter, dateFrom, dateTo]);

  const handleConfirmDelete = async () => {
    if (!deleteTarget || !supabase || !activeWorkspace) return;
    setDeleting(true);
    setError('');
    try {
      const { error: delErr } = await supabase
        .from('analysis_runs')
        .delete()
        .eq('id', deleteTarget.id)
        .eq('workspace_id', activeWorkspace.id);
      if (delErr) throw delErr;
      setDeleteTarget(null);
      await loadHistory();
    } catch (err) {
      setError(err?.message || 'Failed to delete analysis run.');
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="container">
      <AppHeader />

      <div style={{ marginBottom: 20 }}>
        <h2 style={{ margin: 0, fontSize: '1.4rem' }}>Analysis History</h2>
        <p style={{ margin: '4px 0 0', color: '#64748b', fontSize: '0.9rem' }}>
          Reopen and audit previous analysis runs in <strong>{activeWorkspace?.name}</strong>.
        </p>
      </div>

      {error && <div className="error-banner">{error}</div>}

      <div className="card" style={{ marginBottom: 20 }}>
        <div className="controls-row">
          <select
            className="input"
            style={{ minWidth: 200 }}
            value={datasetFilter}
            onChange={(e) => setDatasetFilter(e.target.value)}
            aria-label="Filter by dataset"
          >
            <option value="all">All datasets</option>
            {datasetList.map((ds) => (
              <option key={ds.id} value={ds.id}>
                {ds.name} (v{ds.version_number || 1})
              </option>
            ))}
          </select>

          <select
            className="input"
            style={{ flex: 'unset', minWidth: 150 }}
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            aria-label="Filter by status"
          >
            <option value="all">All statuses</option>
            <option value="completed">Completed</option>
            <option value="running">Running</option>
            <option value="pending">Pending</option>
            <option value="failed">Failed</option>
          </select>

          <input
            className="input"
            style={{ flex: 'unset', minWidth: 150 }}
            type="date"
            value={dateFrom}
            onChange={(e) => setDateFrom(e.target.value)}
            aria-label="From date"
          />
          <input
            className="input"
            style={{ flex: 'unset', minWidth: 150 }}
            type="date"
            value={dateTo}
            onChange={(e) => setDateTo(e.target.value)}
            aria-label="To date"
          />
        </div>
      </div>

      {loading ? (
        <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div className="skeleton-line" style={{ width: '45%' }} />
          <div className="skeleton-line" style={{ width: '100%' }} />
          <div className="skeleton-line" style={{ width: '90%' }} />
        </div>
      ) : filteredRuns.length === 0 ? (
        <div className="card empty-state-card">
          <div className="empty-state-icon">
            <History size={24} />
          </div>
          <h3 style={{ margin: '0 0 8px' }}>No analysis runs found</h3>
          <p style={{ margin: 0, color: '#64748b', fontSize: '0.9rem' }}>
            Upload a dataset on the Dashboard to generate your first persisted analysis report.
          </p>
        </div>
      ) : (
        <div className="card" style={{ padding: 0, overflow: 'hidden' }}>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Run ID</th>
                  <th>Dataset</th>
                  <th>Version</th>
                  <th>Findings</th>
                  <th>Key Summary</th>
                  <th>Status</th>
                  <th>Date</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filteredRuns.map((run) => {
                  const ds = datasetsMap[run.dataset_id];
                  const findingsList = run.findings?.findings || [];
                  const insightsList = run.findings?.insights || [];
                  const summary =
                    run.analysis_summary ||
                    insightsList[0]?.headline ||
                    findingsList[0]?.summary_fact ||
                    '—';

                  return (
                    <tr key={run.id}>
                      <td title={run.id} style={{ fontFamily: 'monospace', fontSize: '0.8rem', color: '#475569' }}>
                        {run.id.slice(0, 8)}
                      </td>
                      <td style={{ fontWeight: 600 }}>
                        {ds?.name || run.findings?.dataset_name || 'Unknown dataset'}
                      </td>
                      <td>
                        <span className="badge badge-blue">v{ds?.version_number || 1}</span>
                      </td>
                      <td>{findingsList.length}</td>
                      <td style={{ maxWidth: 320, color: '#334155' }}>{summary}</td>
                      <td>
                        <span className={`badge ${run.status === 'failed' ? 'badge-red' : 'badge-green'}`}>
                          {run.status}
                        </span>
                      </td>
                      <td style={{ color: '#64748b', whiteSpace: 'nowrap' }}>
                        {new Date(run.created_at).toLocaleString()}
                      </td>
                      <td>
                        <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                          <button
                            type="button"
                            className="btn btn-primary"
                            style={{ padding: '5px 10px', fontSize: '0.78rem' }}
                            onClick={() => navigate(`/?run=${run.id}`)}
                          >
                            <Play size={13} />
                            Open Report
                          </button>
                          {ds && (
                            <button
                              type="button"
                              className="btn btn-secondary"
                              style={{ padding: '5px 10px', fontSize: '0.78rem' }}
                              onClick={() => navigate(`/datasets?search=${encodeURIComponent(ds.name)}`)}
                            >
                              <FolderOpen size={13} />
                              View Dataset
                            </button>
                          )}
                          {canDelete && (
                            <button
                              type="button"
                              className="btn btn-secondary"
                              style={{ padding: '5px 10px', fontSize: '0.78rem', color: '#dc2626' }}
                              onClick={() => setDeleteTarget(run)}
                            >
                              <Trash2 size={13} />
                              Delete
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete analysis run?"
        message="This will permanently remove this saved analysis run and its findings from history. The dataset itself will remain in your Dataset Library."
        confirmLabel="Delete run"
        loading={deleting}
        onConfirm={handleConfirmDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
