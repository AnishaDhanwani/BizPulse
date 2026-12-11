const API_BASE = import.meta.env.VITE_API_BASE || '';

async function parseError(res, fallbackMessage) {
  const text = await res.text().catch(() => '');
  if (text) {
    try {
      const json = JSON.parse(text);
      if (json?.detail) return json.detail;
    } catch {
      if (res.status >= 500) {
        return 'Backend API is unreachable (ensure uvicorn is running on port 8000).';
      }
      return `${fallbackMessage} (HTTP ${res.status})`;
    }
  }
  return res.status >= 500
    ? 'Backend API is unreachable (ensure uvicorn is running on port 8000).'
    : `${fallbackMessage} (HTTP ${res.status})`;
}

function authHeaders(accessToken) {
  return accessToken ? { Authorization: `Bearer ${accessToken}` } : {};
}

export async function fetchHealth() {
  const res = await fetch(`${API_BASE}/api/health`);
  if (!res.ok) throw new Error('Backend health check failed');
  return res.json();
}

export async function fetchAuthMe(accessToken) {
  const res = await fetch(`${API_BASE}/api/auth/me`, {
    headers: authHeaders(accessToken),
  });
  if (!res.ok) {
    throw new Error(await parseError(res, 'Failed to verify user session with backend'));
  }
  return res.json();
}

export async function queryDatasetBi(workspaceId, datasetId, accessToken, filters = {}) {
  const res = await fetch(`${API_BASE}/api/workspaces/${workspaceId}/datasets/${datasetId}/bi`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...authHeaders(accessToken),
    },
    body: JSON.stringify({
      date_from: filters.dateFrom || null,
      date_to: filters.dateTo || null,
      dimension_filters: filters.dimensionFilters || {},
    }),
  });
  if (!res.ok) {
    throw new Error(await parseError(res, 'Failed to filter dataset analytics'));
  }
  return res.json();
}

export async function analyzeSample(businessContext = '', accessToken = '', workspaceId = '') {
  const form = new FormData();
  form.append('business_context', businessContext);
  if (workspaceId) form.append('workspace_id', workspaceId);
  const res = await fetch(`${API_BASE}/api/analyze/sample`, {
    method: 'POST',
    headers: authHeaders(accessToken),
    body: form,
  });
  if (!res.ok) {
    throw new Error(await parseError(res, 'Sample analysis failed'));
  }
  return res.json();
}

export async function analyzeUpload(
  file,
  businessContext = '',
  accessToken = '',
  workspaceId = '',
  parentDatasetId = ''
) {
  const form = new FormData();
  form.append('file', file);
  form.append('business_context', businessContext);
  if (workspaceId) form.append('workspace_id', workspaceId);
  if (parentDatasetId) form.append('parent_dataset_id', parentDatasetId);
  const res = await fetch(`${API_BASE}/api/analyze/upload`, {
    method: 'POST',
    headers: authHeaders(accessToken),
    body: form,
  });
  if (!res.ok) {
    throw new Error(await parseError(res, 'File analysis failed'));
  }
  return res.json();
}
