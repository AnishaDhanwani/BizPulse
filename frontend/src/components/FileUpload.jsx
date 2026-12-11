import React, { useRef, useState } from 'react';
import { Upload, Sparkles, FileSpreadsheet } from 'lucide-react';

export default function FileUpload({ onUpload, onRunSample, loading }) {
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);
  const [context, setContext] = useState('');
  const [selectedFile, setSelectedFile] = useState(null);

  const handleFile = (file) => {
    if (!file) return;
    setSelectedFile(file);
    onUpload(file, context);
  };

  return (
    <div className="card upload-grid">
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
        <Upload size={28} style={{ color: '#60a5fa', marginBottom: 8 }} />
        <div style={{ fontWeight: 600, fontSize: '1rem' }}>
          {selectedFile ? selectedFile.name : 'Drop a CSV or Excel file here, or click to browse'}
        </div>
        <div style={{ fontSize: '0.82rem', color: '#94a3b8', marginTop: 4 }}>
          Auto-profiles dates, metrics, and dimensions. Raw tables never leave deterministic Python analytics.
        </div>
      </div>

      <div className="controls-row">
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
          {loading ? 'Analyzing...' : 'Run Sample Dataset'}
        </button>
        {selectedFile && (
          <button
            className="btn btn-primary"
            type="button"
            disabled={loading}
            onClick={() => onUpload(selectedFile, context)}
          >
            <FileSpreadsheet size={16} />
            Re-analyze File
          </button>
        )}
      </div>
    </div>
  );
}
