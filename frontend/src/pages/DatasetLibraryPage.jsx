import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import {
  FileSpreadsheet,
  GitBranch,
  History,
  Play,
  Search,
  Trash2,
  Upload,
} from 'lucide-react';
import { supabase } from '../lib/supabaseClient.js';
import { useWorkspace } from '../hooks/useWorkspace.js';
import AppHeader from '../components/AppHeader.jsx';
import ConfirmDialog from '../components/ConfirmDialog.jsx';

export default function DatasetLibraryPage() {
  const { activeWorkspace, activeRole } = useWorkspace();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const canWrite = activeRole === 'owner' || activeRole === 'admin' || activeRole === 'analyst';
  const canDelete = activeRole === 'owner' || activeRole === 'admin';

  const [datasets, setDatasets] = useState([]);
  const [runsByDataset, setRunsByDataset] = useState({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [search, setSearch] = useState(searchParams.get('search') || '');
  const [fileTypeFilter, setFileTypeFilter] = useState('all');
  const [sortOrder, setSortOrder] = useState('desc');

  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const loadDatasets = useCallback(async () => {
    if (!activeWorkspace?.id || !supabase) {
      setDatasets([]);
      setRunsByDataset({});
      setLoading(false);
      return;
    }

    setLoading(true);
    setError('');
    try {
      const [{ data: dsRows, error: dsErr }, { data: runRows, error: runErr }] = await Promise.all([
        supabase
          .from('datasets')
          .select('*')
          .eq('workspace_id', activeWorkspace.id)
          .order('created_at', { ascending: false }),
        supabase
          .from('analysis_runs')
          .select('id, dataset_id, status, created_at')
          .eq('workspace_id', activeWorkspace.id)
          .order('created_at', { ascending: false }),
      ]);

      if (dsErr) throw dsErr;
      if (runErr) throw runErr;

      const runMap = {};
      for (const r of runRows || []) {
        if (!runMap[r.dataset_id]) {
          runMap[r.dataset_id] = r;
        }
      }
      setDatasets(dsRows || []);
      setRunsByDataset(runMap);
    } catch (err) {
      setError(err?.message || 'Failed to load datasets.');
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace?.id]);

  useEffect(() => {
    loadDatasets();
  }, [loadDatasets]);

  const filteredDatasets = useMemo(() => {
    const q = search.trim().toLowerCase();
    const list = datasets.filter((ds) => {
      if (q && !ds.name.toLowerCase().includes(q)) return false;
      if (fileTypeFilter !== 'all' && ds.file_type?.toLowerCase() !== fileTypeFilter) return false;
      return true;
    });
    list.sort((a, b) => {
      const ta = new Date(a.created_at).getTime();
      const tb = new Date(b.created_at).getTime();
      return sortOrder === 'asc' ? ta - tb : tb - ta;
    });
    return list;
  }, [datasets, search, fileTypeFilter, sortOrder]);

  const handleConfirmDelete = async () => {
    if (!deleteTarget || !supabase || !activeWorkspace) return;
    setDeleting(true);
    setError('');
    try {
      if (deleteTarget.storage_path) {
        await supabase.storage.from('bizpulse-datasets').remove([deleteTarget.storage_path]);
      }
      const { error: delErr } = await supabase
        .from('datasets')
        .delete()
        .eq('id', deleteTarget.id)
        .eq('workspace_id', activeWorkspace.id);
      if (delErr) throw delErr;
      setDeleteTarget(null);
      await loadDatasets();
    } catch (err) {
      setError(err?.message || 'Failed to delete dataset.');
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="container">
      <AppHeader />

      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12, marginBottom: 20 }}>
        <div>
          <h2 style={{ margin: 0, fontSize: '1.4rem' }}>Dataset Library</h2>
          <p style={{ margin: '4px 0 0', color: '#64748b', fontSize: '0.9rem' }}>
            All uploaded datasets and versions in <strong>{activeWorkspace?.name}</strong>.
          </p>
        </div>
        {canWrite && (
          <Link to="/" className="btn btn-primary" style={{ textDecoration: 'none' }}>
            <Upload size={16} />
            Upload Dataset
          </Link>
        )}
      </div>

      {error && <div className="error-banner">{error}</div>}

      <div className="card" style={{ marginBottom: 20 }}>
        <div className="controls-row">
          <div className="input-wrap has-icon-left" style={{ flex: 1, minWidth: 220 }}>
            <Search size={16} className="input-icon-left" />
            <input
              className="input"
              type="text"
              placeholder="Search datasets by name…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>

          <select
            className="input"
            style={{ flex: 'unset', minWidth: 140 }}
            value={fileTypeFilter}
            onChange={(e) => setFileTypeFilter(e.target.value)}
          >
            <option value="all">All file types</option>
            <option value="csv">CSV</option>
            <option value="xlsx">XLSX</option>
            <option value="xls">XLS</option>
          </select>

          <select
            className="input"
            style={{ flex: 'unset', minWidth: 165 }}
            value={sortOrder}
            onChange={(e) => setSortOrder(e.target.value)}
          >
            <option value="desc">Newest first</option>
            <option value="asc">Oldest first</option>
          </select>
        </div>
      </div>

      {loading ? (
        <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div className="skeleton-line" style={{ width: '40%' }} />
          <div className="skeleton-line" style={{ width: '100%' }} />
          <div className="skeleton-line" style={{ width: '92%' }} />
          <div className="skeleton-line" style={{ width: '85%' }} />
        </div>
      ) : filteredDatasets.length === 0 ? (
        <div className="card empty-state-card">
          <div className="empty-state-icon">
            <FileSpreadsheet size={24} />
          </div>
          <h3 style={{ margin: '0 0 8px' }}>
            {datasets.length === 0 ? 'No datasets uploaded yet' : 'No datasets match your filters'}
          </h3>
          <p style={{ margin: '0 auto 18px', maxWidth: 440, color: '#64748b', fontSize: '0.9rem' }}>
            {datasets.length === 0
              ? 'Upload your first CSV or Excel file to start tracking versions and generating reports.'
              : 'Try clearing your search query or changing the file type filter.'}
          </p>
          {canWrite && datasets.length === 0 && (
            <Link to="/" className="btn btn-primary" style={{ textDecoration: 'none' }}>
              <Upload size={16} />
              Upload First Dataset
            </Link>
          )}
        </div>
      ) : (
        <div className="card" style={{ padding: 0, overflow: 'hidden' }}>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Dataset</th>
                  <th>Type</th>
                  <th>Version</th>
                  <th>Shape</th>
                  <th>Status</th>
                  <th>Uploaded</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filteredDatasets.map((ds) => {
                  const latestRun = runsByDataset[ds.id];
                  const status = ds.status || (latestRun ? 'analyzed' : 'pending');
                  return (
                    <tr key={ds.id}>
                      <td>
                        <div style={{ fontWeight: 600, color: '#0f172a' }}>{ds.name}</div>
                        {ds.file_size > 0 && (
                          <div style={{ fontSize: '0.75rem', color: '#64748b' }}>
                            {(ds.file_size / 1024).toFixed(1)} KB
                          </div>
                        )}
                      </td>
                      <td>
                        <span className="badge">{(ds.file_type || 'csv').toUpperCase()}</span>
                      </td>
                      <td>
                        <span className="badge badge-blue">v{ds.version_number || 1}</span>
                      </td>
                      <td>
                        {ds.record_count.toLocaleString()} rows × {ds.column_count} cols
                      </td>
                      <td>
                        <span className={`badge ${status === 'failed' ? 'badge-red' : 'badge-green'}`}>
                          {status}
                        </span>
                      </td>
                      <td style={{ color: '#64748b', whiteSpace: 'nowrap' }}>
                        {new Date(ds.created_at).toLocaleString()}
                      </td>
                      <td>
                        <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                          {latestRun && (
                            <button
                              type="button"
                              className="btn btn-primary"
                              style={{ padding: '5px 10px', fontSize: '0.78rem' }}
                              onClick={() => navigate(`/?run=${latestRun.id}`)}
                            >
                              <Play size={13} />
                              Open Latest Report
                            </button>
                          )}
                          <button
                            type="button"
                            className="btn btn-secondary"
                            style={{ padding: '5px 10px', fontSize: '0.78rem' }}
                            onClick={() => navigate(`/history?dataset=${ds.id}`)}
                          >
                            <History size={13} />
                            View History
                          </button>
                          {canWrite && (
                            <button
                              type="button"
                              className="btn btn-secondary"
                              style={{ padding: '5px 10px', fontSize: '0.78rem' }}
                              onClick={() => navigate(`/?uploadVersionOf=${ds.id}`)}
                            >
                              <GitBranch size={13} />
                              New Version
                            </button>
                          )}
                          {canDelete && (
                            <button
                              type="button"
                              className="btn btn-secondary"
                              style={{ padding: '5px 10px', fontSize: '0.78rem', color: '#dc2626' }}
                              onClick={() => setDeleteTarget(ds)}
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
        title="Delete dataset?"
        message={
          deleteTarget
            ? `This will permanently delete "${deleteTarget.name}" (v${deleteTarget.version_number || 1}), its stored source file, and all associated analysis runs.`
            : ''
        }
        confirmLabel="Delete dataset"
        loading={deleting}
        onConfirm={handleConfirmDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
