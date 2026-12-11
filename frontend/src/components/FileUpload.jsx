import React, { useEffect, useRef, useState } from 'react';
import { Upload, Sparkles, FileSpreadsheet, GitBranch } from 'lucide-react';

const ALLOWED_EXT = ['.csv', '.xlsx', '.xls'];
const MAX_BYTES = 50 * 1024 * 1024;

export default function FileUpload({
  onUpload,
  onRunSample,
  loading,
  existingDatasets = [],
  initialParentDatasetId = '',
}) {
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);
  const [context, setContext] = useState('');
  const [selectedFile, setSelectedFile] = useState(null);
  const [parentDatasetId, setParentDatasetId] = useState(initialParentDatasetId);
  const [validationError, setValidationError] = useState('');

  useEffect(() => {
    setParentDatasetId(initialParentDatasetId || '');
  }, [initialParentDatasetId]);

  const handleFile = (file) => {
    if (!file) return;
    setValidationError('');

    const lower = file.name.toLowerCase();
    if (!ALLOWED_EXT.some((ext) => lower.endsWith(ext))) {
      setValidationError('Unsupported file type. Please upload a .csv, .xlsx, or .xls file.');
      return;
    }
    if (file.size === 0) {
      setValidationError('Selected file is empty (0 bytes).');
      return;
    }
    if (file.size > MAX_BYTES) {
      setValidationError('File exceeds the 50 MB size limit.');
      return;
    }

    setSelectedFile(file);
    onUpload(file, context, parentDatasetId);
  };

  return (
    <div className="card upload-grid">
      {validationError && <div className="error-banner" style={{ marginBottom: 0 }}>{validationError}</div>}

      <div
        className={`dropzone ${dragging ? 'dragging' : ''}`}
        onClick={() => inputRef.current?.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          const file = e.dataTransfer.files?.[0];
          handleFile(file);
        }}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".csv,.xlsx,.xls"
          style={{ display: 'none' }}
          onChange={(e) => {
            handleFile(e.target.files?.[0]);
            e.target.value = '';
          }}
        />
        <Upload size={28} style={{ color: '#4f46e5', marginBottom: 8 }} />
        <div style={{ fontWeight: 600, fontSize: '1rem' }}>
          {loading
            ? 'Uploading to private storage & running analytics…'
            : selectedFile
            ? selectedFile.name
            : 'Drop a CSV or Excel file here, or click to browse'}
        </div>
        <div style={{ fontSize: '0.82rem', color: '#64748b', marginTop: 4 }}>
          {parentDatasetId
            ? 'Uploading as a new version — previous versions and reports remain preserved.'
            : 'Auto-profiles dates, metrics, and dimensions. Source files are stored privately per workspace.'}
        </div>
      </div>

      <div className="controls-row">
        {existingDatasets.length > 0 && (
          <div style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
            <GitBranch size={15} style={{ color: '#4f46e5' }} />
            <select
              className="input"
              style={{ minWidth: 210, flex: 'unset' }}
              value={parentDatasetId}
              onChange={(e) => setParentDatasetId(e.target.value)}
              aria-label="Upload mode"
            >
              <option value="">Upload as new dataset (v1)</option>
              {existingDatasets.map((ds) => (
                <option key={ds.id} value={ds.id}>
                  New version of: {ds.name} (v{ds.version_number || 1})
                </option>
              ))}
            </select>
          </div>
        )}

        <input
          className="input"
          type="text"
          placeholder="Optional business context (e.g., B2B SaaS focusing on Pro plan retention)"
          value={context}
          onChange={(e) => setContext(e.target.value)}
        />
        <button
          className="btn btn-secondary"
          type="button"
          disabled={loading}
          onClick={() => onRunSample(context)}
        >
          <Sparkles size={16} />
          {loading ? 'Analyzing…' : 'Run Sample Dataset'}
        </button>
        {selectedFile && (
          <button
            className="btn btn-primary"
            type="button"
            disabled={loading}
            onClick={() => onUpload(selectedFile, context, parentDatasetId)}
          >
            <FileSpreadsheet size={16} />
            Re-analyze File
          </button>
        )}
      </div>
    </div>
  );
}
