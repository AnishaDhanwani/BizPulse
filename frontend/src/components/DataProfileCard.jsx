import React from 'react';
import { Database } from 'lucide-react';

export default function DataProfileCard({ profile, datasetName }) {
  if (!profile) return null;

  return (
    <div className="card" style={{ marginBottom: 20 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 700 }}>
          <Database size={18} color="#4f46e5" />
          <span>Data Profile: {datasetName}</span>
        </div>
        {profile.date_range && (
          <span className="badge badge-blue">
            {profile.date_column}: {profile.date_range[0]} → {profile.date_range[1]}
          </span>
        )}
      </div>

      <div className="profile-grid">
        <div className="stat-box">
          <div className="stat-label">Rows</div>
          <div className="stat-value">{profile.row_count.toLocaleString()}</div>
        </div>
        <div className="stat-box">
          <div className="stat-label">Metrics Detected</div>
          <div className="stat-value">{profile.metrics.length}</div>
          <div style={{ fontSize: '0.75rem', color: '#94a3b8', marginTop: 2 }}>
            {profile.metrics.join(', ') || 'None'}
          </div>
        </div>
        <div className="stat-box">
          <div className="stat-label">Dimensions</div>
          <div className="stat-value">{profile.dimensions.length}</div>
          <div style={{ fontSize: '0.75rem', color: '#94a3b8', marginTop: 2 }}>
            {profile.dimensions.join(', ') || 'None'}
          </div>
        </div>
        <div className="stat-box">
          <div className="stat-label">Duplicate Rows</div>
          <div className="stat-value">{profile.duplicate_rows}</div>
        </div>
      </div>
    </div>
  );
}
